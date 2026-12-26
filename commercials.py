"""Persistent, bounded commercial library and server-clock rotation."""
import hashlib
import json
import math
import os
import shutil
import sqlite3
import subprocess
import threading
import time
import uuid
from contextlib import closing
from pathlib import Path
from flask import abort, jsonify, request, send_file

MAX_UPLOAD = 512 * 1024 * 1024
MAX_MEDIA = 100 * 1024 * 1024
MAX_ITEMS = 200
MAX_DURATION = 120
MAX_NORMAL_DURATION = 1800
MAX_NORMAL_MEDIA = 480 * 1024 * 1024
DISK_BUDGET = 3 * 1024**3
PROFILES = {"1080p": (1920,1080), "900p": (1600,900), "720p": (1280,720)}
LOWER_PROFILES = ("900p","720p")

def now():
    return int(time.time())

def ad_eligible(row):
    return row.get("purpose","commercial") == "commercial" and 1 <= (row.get("duration") or 0) <= MAX_DURATION and 0 < (row.get("size") or 0) < MAX_MEDIA

def variant_rows(con):
    result = {}
    for r in con.execute("SELECT * FROM commercial_variants"):
        result.setdefault(r["media_id"], {})[r["profile"]] = dict(r)
    return result

def select_profile(row, variants, profile=None):
    if profile is None:
        return row
    if profile == "1080p" and row.get("standard_1080"):
        return {**row, "profile": profile}
    v = variants.get(row["id"], {}).get(profile)
    if not v or v["status"] != "ready":
        return None
    return {**row, **{k:v[k] for k in ("sha256","size","duration","width","height")}, "profile":profile}

def clip_metadata(row):
    # Old clients ignore these optional fields; the ID, hash and size protocol is unchanged.
    result = {}
    if row.get("profile"):
        result["profile"] = row["profile"]
    elif row.get("standard_1080"):
        result["profile"] = "1080p"
    for k in ("width","height"):
        if row.get(k):
            result[k] = row[k]
    return result

def manifest(rows, settings, clock, manual=0, manual_id=None):
    """One complete video per interval, deterministic across all players."""
    ready = [r for r in rows if r["status"] == "ready" and r["enabled"] and ad_eligible(r)]
    def item(r, start):
        return {"id": r["id"], "title": r["title"], "sha256": r["sha256"],
                "size": r["size"], "duration": r["duration"],
                "started_at": start, "ends_at": start + r["duration"], **clip_metadata(r)}
    active = None
    upcoming = None
    if settings["enabled"] and ready:
        interval = settings["interval_seconds"]
        anchor = settings["anchor"]
        cycle = max(0, (clock - anchor) // interval)
        start = anchor + cycle * interval
        if clock >= anchor:
            candidate = item(ready[cycle % len(ready)], start)
            if clock < candidate["ends_at"]:
                active = candidate
            cycle += 1
        upcoming = item(ready[cycle % len(ready)], anchor + cycle * interval)
    if manual_id:
        chosen = next((r for r in rows if r["id"] == manual_id and r["status"] == "ready" and ad_eligible(r)), None)
        if chosen:
            candidate = item(chosen, manual)
            if clock < manual:
                upcoming = candidate
            elif clock < candidate["ends_at"]:
                active = candidate
    return {"active": active, "next": upcoming}

def encoding_progress(fields, duration):
    """Use encoded media time, not wall-clock guesses; 100% means validated."""
    try:
        seconds = max(0, min(duration, int(fields["out_time_us"]) / 1_000_000))
    except (KeyError, ValueError, TypeError):
        return None
    percent = min(99, int(100 * seconds / duration))
    eta = None
    try:
        speed = float(fields.get("speed", "").strip().removesuffix("x"))
        if seconds > 0 and percent < 99 and math.isfinite(speed) and speed > 0:
            estimate = (duration - seconds) / speed
            if math.isfinite(estimate) and estimate <= 86400:
                eta = math.ceil(estimate)
    except (ValueError, TypeError):
        pass
    return {"phase":"encoding","percent":percent,"eta_seconds":eta}

def run_encoder(args, duration, timeout, report):
    # Drain the progress pipe concurrently. A timeout still kills and reaps
    # FFmpeg even when it produces no output. No accumulating logs or frames.
    with subprocess.Popen([args[0], "-progress", "pipe:1", "-stats_period", "1", "-nostats", *args[1:]],
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          text=True, encoding="utf-8", errors="replace") as proc:
        def read():
            fields = {}
            for line in proc.stdout:
                key, sep, value = line.strip().partition("=")
                if not sep:
                    continue
                if key in ("out_time_us","speed"):
                    fields[key] = value
                elif key == "progress":
                    sample = encoding_progress(fields, duration)
                    if sample is not None:
                        report(sample)
                    fields.clear()
        reader = threading.Thread(target=read, name="ffmpeg-progress", daemon=True)
        reader.start()
        try:
            result = proc.wait(timeout=timeout)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            reader.join()
        if result:
            raise subprocess.CalledProcessError(result, args)

def register_commercials(app, db, folder, authorized, csrf):
    root = Path(folder) / "commercials"
    root.mkdir(exist_ok=True)
    gate = threading.Lock()
    progress_lock = threading.Lock()
    progress = {}
    def report(ident, profile, sample):
        with progress_lock:
            progress[(ident,profile)] = {**sample, 'updated_at': now()}
    def library_rows(con):
        items = rows(con)
        variants = variant_rows(con)
        with progress_lock:
            for item in items:
                ident=item["id"]
                item["thumbnail"] = (root / (ident + ".jpg")).is_file()
                item["variants"] = {}
                if item["standard_1080"] and item["status"]=="ready":
                    item["variants"]["1080p"]={k:item[k] for k in ("sha256","size","duration","width","height","status")}
                for profile,v in variants.get(ident,{}).items():
                    if profile in item["variants"]:continue
                    item["variants"][profile]={k:v[k] for k in ("status","sha256","size","duration","width","height","error")}
                    if v["status"]=="processing":
                        item["variants"][profile]["conversion"]=progress.get((ident,profile),{"phase":"preparing","percent":None,"eta_seconds":None})
                if item["status"]=="processing":
                    item["conversion"] = progress.get((ident,"1080-base"), {"phase":"preparing","percent":None,"eta_seconds":None})
        return items
    with closing(db()) as con, con:
        con.execute("""CREATE TABLE IF NOT EXISTS commercials (
          id TEXT PRIMARY KEY,title TEXT NOT NULL,status TEXT NOT NULL,
          enabled INTEGER NOT NULL DEFAULT 0,position INTEGER NOT NULL,
          sha256 TEXT,size INTEGER,duration INTEGER,error TEXT)""")
        con.execute("""CREATE TABLE IF NOT EXISTS commercial_settings (
          id INTEGER PRIMARY KEY CHECK(id=1),enabled INTEGER NOT NULL,
          interval_seconds INTEGER NOT NULL,anchor INTEGER NOT NULL,
          manual_at INTEGER NOT NULL,manual_id TEXT)""")
        con.execute("INSERT OR IGNORE INTO commercial_settings VALUES(1,0,900,0,0,NULL)")
        if "kind" not in {r["name"] for r in con.execute("PRAGMA table_info(commercials)")}:
            con.execute("ALTER TABLE commercials ADD COLUMN kind TEXT NOT NULL DEFAULT 'video'")
        if "purpose" not in {r["name"] for r in con.execute("PRAGMA table_info(commercials)")}:
            con.execute("ALTER TABLE commercials ADD COLUMN purpose TEXT NOT NULL DEFAULT 'commercial'")
        cols={r["name"] for r in con.execute("PRAGMA table_info(commercials)")}
        for column,typ in (("width","INTEGER"),("height","INTEGER"),("standard_checked","INTEGER NOT NULL DEFAULT 0"),("standard_1080","INTEGER NOT NULL DEFAULT 0")):
            if column not in cols:con.execute("ALTER TABLE commercials ADD COLUMN "+column+" "+typ)
        con.execute("""CREATE TABLE IF NOT EXISTS commercial_variants (
            media_id TEXT NOT NULL REFERENCES commercials(id) ON DELETE CASCADE,
            profile TEXT NOT NULL, status TEXT NOT NULL,
            sha256 TEXT, size INTEGER, duration INTEGER, width INTEGER, height INTEGER, error TEXT,
            PRIMARY KEY(media_id,profile))""")
        con.execute("UPDATE commercial_variants SET status='queued' WHERE status='processing'")
        con.execute("UPDATE commercials SET status='queued' WHERE status='processing'")
        # Permanently retire the old automatically scheduled Christmas animation.
        con.execute("UPDATE campaign SET kind='indicators',started_at=0,ends_at=0")
        if con.execute("SELECT 1 FROM sqlite_master WHERE name='campaign_schedule'").fetchone():
            con.execute("UPDATE campaign_schedule SET enabled=0")

    def rows(con):
        return [dict(r) for r in con.execute("SELECT * FROM commercials ORDER BY position,id")]
    def settings(con):
        s = dict(con.execute("SELECT * FROM commercial_settings WHERE id=1").fetchone())
        s["enabled"] = bool(s["enabled"])
        return s
    def public():
        with closing(db()) as con:
            con.execute("BEGIN")
            s = settings(con)
            return manifest(rows(con), s, now(), s["manual_at"], s["manual_id"])

    def make_thumbnail(ident):
        # Generated on the server, never by the screen PC. One bounded frame.
        source = root / (ident + ".mp4")
        target = root / (ident + ".jpg")
        temp = root / (ident + ".thumb.jpg")
        try:
            subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-threads","1",
                "-protocol_whitelist","file,pipe","-i",str(source),"-frames:v","1",
                "-vf","scale=320:320:force_original_aspect_ratio=decrease","-filter_threads","1",
                "-threads","1","-q:v","4",str(temp)],check=True,timeout=15,
                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            if 0 < temp.stat().st_size <= 512*1024:
                os.replace(temp,target)
        except (OSError,subprocess.SubprocessError):
            pass
        finally:
            temp.unlink(missing_ok=True)

    def media_limits(purpose):
        return (MAX_NORMAL_DURATION,MAX_NORMAL_MEDIA) if purpose=="normal" else (MAX_DURATION,MAX_MEDIA)

    def reserved(con):
        # Reserve the worst-case space for each outstanding conversion; all
        # encoders run sequentially, including automatic migration.
        total=sum(media_limits(r["purpose"])[1] for r in con.execute("SELECT purpose FROM commercials WHERE status IN ('queued','processing')"))
        total+=sum(media_limits(r["purpose"])[1] for r in con.execute("SELECT c.purpose FROM commercial_variants v JOIN commercials c ON c.id=v.media_id WHERE v.status IN ('queued','processing')"))
        return total

    def room(con, extra):
        occupied=0
        for path in root.iterdir():
            try:
                if path.is_file():occupied+=path.stat().st_size
            except FileNotFoundError:pass
        need=reserved(con)+extra
        return occupied+need<=DISK_BUDGET and shutil.disk_usage(root).free>=need

    def queue_variants(con, row, profiles, automatic=False):
        existing={r["profile"]:r["status"] for r in con.execute("SELECT profile,status FROM commercial_variants WHERE media_id=?",(row["id"],))}
        wanted=[p for p in profiles if existing.get(p) not in ("queued","processing","ready") and not (p=="1080p" and row["standard_1080"])]
        if not wanted:return True
        if not room(con,len(wanted)*media_limits(row["purpose"])[1]):
            if automatic:
                for profile in wanted:
                    con.execute("INSERT INTO commercial_variants(media_id,profile,status,error) VALUES(?,?,'error',?) ON CONFLICT(media_id,profile) DO UPDATE SET status='error',error=excluded.error",
                                (row["id"],profile,"Espaço insuficiente. Libere espaço e tente gerar novamente."))
            return False
        for profile in wanted:
            con.execute("INSERT INTO commercial_variants(media_id,profile,status) VALUES(?,?,'queued') ON CONFLICT(media_id,profile) DO UPDATE SET status='queued',error=NULL",
                        (row["id"],profile))
        return True

    def probe_media(path):
        p=subprocess.run(["ffprobe","-v","error","-protocol_whitelist","file,pipe",
            "-show_entries","format=duration,format_name:stream=codec_type,codec_name,width,height,pix_fmt,avg_frame_rate,r_frame_rate,profile,sample_aspect_ratio,duration","-of","json",str(path)],
            capture_output=True,check=True,timeout=30)
        return json.loads(p.stdout)

    def video_duration(data):
        """Prefer video stream duration; container duration can include a longer audio tail."""
        videos=[stream for stream in data.get("streams",[]) if stream.get("codec_type")=="video"]
        for value in ([videos[0].get("duration")] if videos else [])+[data.get("format",{}).get("duration")]:
            try:
                seconds=float(value)
                if math.isfinite(seconds) and seconds>0:
                    return seconds
            except (TypeError, ValueError):
                continue
        raise ValueError("Não foi possível determinar a duração do vídeo.")

    def standard(data, profile):
        streams=[v for v in data["streams"] if v["codec_type"]=="video"]
        if len(streams)!=1 or len(data["streams"])!=1:return False
        v=streams[0];w,h=v.get("width",0),v.get("height",0);long,short=PROFILES[profile]
        return (v.get("codec_name")=="h264" and v.get("pix_fmt")=="yuv420p" and v.get("profile")=="Main" and v.get("sample_aspect_ratio")=="1:1" and w%2==0 and h%2==0 and 0<w<= (long if w>=h else short)
                and 0<h<=(short if w>=h else long) and v.get("avg_frame_rate")=="24/1" and v.get("r_frame_rate")=="24/1")

    def encode(row, source, target, profile, progress_profile, original=False):
        ident=row["id"]; temp=target.with_suffix(".tmp.mp4")
        try:
            report(ident,progress_profile,{"phase":"preparing","percent":None,"eta_seconds":None})
            data=probe_media(source)
            image=original and data.get("format",{}).get("format_name") in ("jpeg_pipe","png_pipe","image2")
            if original and progress_profile=="1080-base":
                with closing(db()) as con,con:
                    con.execute("UPDATE commercials SET kind=? WHERE id=?",("image" if image else "video",ident))
            duration=10.0 if image else video_duration(data)
            streams=[v for v in data["streams"] if v["codec_type"]=="video"]
            max_duration,max_media=media_limits(row["purpose"])
            if not math.isfinite(duration) or not 1<=duration<=max_duration or not streams:
                raise ValueError("Programação normal: vídeo de 1 segundo a 30 minutos. Comercial: vídeo de 1 a 120 segundos.")
            if streams[0]["width"]*streams[0]["height"]>7680*4320:raise ValueError("Resolução de origem acima de 8K.")
            if image and streams[0].get("codec_name") not in ("png","mjpeg"):raise ValueError("Imagem inválida.")
            if shutil.disk_usage(root).free<max_media:raise ValueError("Espaço insuficiente para conversão.")
            rate=min(5000,int(max_media*8*.90/max(duration,1)/1000))
            # Keep the already proven 1080p codec, fps and settings unchanged.
            if profile=="900p":rate=min(rate,3600)
            if profile=="720p":rate=min(rate,2500)
            bitrate=str(rate)+"k"
            long,short=PROFILES[profile]
            # Convert full-range JPEG/video samples to limited range, not just their tag.
            vf=f"scale=w='min(if(gte(iw,ih),{long},{short}),iw)':h='min(if(gte(iw,ih),{short},{long}),ih)':force_original_aspect_ratio=decrease:force_divisible_by=2:out_range=tv,format=yuv420p,fps=24,setsar=1"
            run_encoder(["ffmpeg","-nostdin","-v","error","-y","-threads","2",
                "-protocol_whitelist","file,pipe",*(["-f","image2","-c:v",streams[0]["codec_name"],"-loop","1"] if image else []),
                "-i",str(source),"-map","0:v:0","-an","-sn","-dn","-map_metadata","-1","-vf",vf,
                "-filter_threads","1","-c:v","libx264","-threads","2","-preset","veryfast","-crf","22",
                "-maxrate",bitrate,"-bufsize",bitrate,"-pix_fmt","yuv420p","-color_range","tv","-profile:v","main",
                "-g","48","-movflags","+faststart","-t",str(10 if image else max_duration),"-fs",str(max_media),str(temp)],
                duration,7200 if row["purpose"]=="normal" else 900,lambda sample:report(ident,progress_profile,sample))
            report(ident,progress_profile,{"phase":"finalizing","percent":99,"eta_seconds":None})
            size=temp.stat().st_size
            if not 0<size<max_media:raise ValueError("O vídeo convertido excede o limite.")
            result=probe_media(temp)
            length=video_duration(result)
            if length<duration-1 or length>max_duration+.1:
                raise ValueError(f"Duração incorreta após conversão: origem {duration:.2f}s, saída {length:.2f}s.")
            if not standard(result,profile):
                details=", ".join(f"{v.get('codec_name','?')} {v.get('profile','?')} {v.get('width','?')}x{v.get('height','?')} {v.get('pix_fmt','?')} {v.get('avg_frame_rate','?')} FPS SAR={v.get('sample_aspect_ratio','?')}" for v in result.get("streams",[]) if v.get("codec_type")=="video")
                raise ValueError(f"Formato de saída inválido ({profile}): {details[:150] or 'sem vídeo'}.")
            v=next(v for v in result["streams"] if v["codec_type"]=="video")
            with temp.open("rb") as f:digest=hashlib.file_digest(f,"sha256").hexdigest()
            os.replace(temp,target)
            return (digest,size,max(1,min(max_duration,math.ceil(length))),v["width"],v["height"])
        finally:
            with progress_lock:progress.pop((ident,progress_profile),None)
            temp.unlink(missing_ok=True)

    def cleanup_source(ident):
        with closing(db()) as con:
            pending=con.execute("SELECT 1 FROM commercial_variants WHERE media_id=? AND status IN ('queued','processing')",(ident,)).fetchone()
        if not pending:(root/(ident+".upload")).unlink(missing_ok=True)

    def scan_existing(row):
        ident=row["id"]
        output=root/(ident+".mp4")
        width=height=None
        good=False
        try:
            data=probe_media(output)
            v=next(v for v in data["streams"] if v["codec_type"]=="video")
            width,height=v.get("width"),v.get("height")
            good=standard(data,"1080p")
        except (OSError,ValueError,KeyError,StopIteration,subprocess.SubprocessError):
            # Do not delete or overwrite existing media, even if corrupt.
            pass
        with closing(db()) as con,con:
            con.execute("BEGIN IMMEDIATE")
            con.execute("UPDATE commercials SET standard_checked=1,standard_1080=?,width=?,height=? WHERE id=?",(int(good),width,height,ident))
            current=con.execute("SELECT * FROM commercials WHERE id=? AND status='ready'",(ident,)).fetchone()
            if current and output.is_file():
                queue_variants(con,current,LOWER_PROFILES if good else tuple(PROFILES),automatic=True)
        cleanup_source(ident)

    def work_pending(con):
        return con.execute("SELECT 1 FROM commercials WHERE status='queued' OR (status='ready' AND standard_checked=0) UNION ALL SELECT 1 FROM commercial_variants v JOIN commercials c ON c.id=v.media_id WHERE v.status='queued' AND c.status='ready' LIMIT 1").fetchone()

    def process_queue():
        try:
            while True:
                with closing(db()) as con,con:
                    con.execute("BEGIN IMMEDIATE")
                    r=con.execute("SELECT * FROM commercials WHERE status='queued' ORDER BY position LIMIT 1").fetchone()
                    profile=None
                    scan=False
                    if r:
                        con.execute("UPDATE commercials SET status='processing' WHERE id=?",(r["id"],))
                    else:
                        r=con.execute("SELECT c.*,v.profile FROM commercial_variants v JOIN commercials c ON c.id=v.media_id WHERE v.status='queued' AND c.status='ready' ORDER BY c.position, CASE v.profile WHEN '1080p' THEN 0 WHEN '900p' THEN 1 ELSE 2 END LIMIT 1").fetchone()
                        if r:
                            profile=r["profile"]
                            con.execute("UPDATE commercial_variants SET status='processing' WHERE media_id=? AND profile=?",(r["id"],profile))
                        else:
                            r=con.execute("SELECT * FROM commercials WHERE status='ready' AND standard_checked=0 ORDER BY position LIMIT 1").fetchone()
                            if not r:return
                            scan=True
                ident=r["id"]
                source=root/(ident+".upload")
                if scan:
                    scan_existing(r)
                    continue
                output=root/(ident+("."+profile if profile else "")+".mp4")
                try:
                    # New uploads: all three encodes from the original.
                    # Older uploads: only the preserved existing MP4 is available.
                    original=source.is_file()
                    input_path=source if original else root/(ident+".mp4")
                    if profile is None and not original:raise ValueError("Arquivo original indisponível.")
                    values=encode(r,input_path,output,profile or "1080p",profile or "1080-base",original)
                    if profile:
                        with closing(db()) as con,con:
                            con.execute("UPDATE commercial_variants SET status='ready',sha256=?,size=?,duration=?,width=?,height=?,error=NULL WHERE media_id=? AND profile=?",(*values,ident,profile))
                    else:
                        make_thumbnail(ident)
                        with closing(db()) as con,con:
                            con.execute("UPDATE commercials SET status='ready',sha256=?,size=?,duration=?,width=?,height=?,standard_checked=1,standard_1080=1,error=NULL WHERE id=?",(*values,ident))
                            # Reserve the optional versions only once the base is ready.
                            # A burst of uploads must not reserve three worst-case
                            # output files for every unprocessed source.
                            current=con.execute("SELECT * FROM commercials WHERE id=?",(ident,)).fetchone()
                            queue_variants(con,current,LOWER_PROFILES,automatic=True)
                except Exception as exc:
                    app.logger.error("Commercial %s profile %s conversion failed: %s: %s",ident,profile,type(exc).__name__,exc,exc_info=True)
                    error=str(exc) if isinstance(exc,ValueError) else "Não foi possível converter o arquivo."
                    with closing(db()) as con,con:
                        if profile:
                            con.execute("UPDATE commercial_variants SET status='error',error=? WHERE media_id=? AND profile=?",(error[:240],ident,profile))
                        else:
                            con.execute("UPDATE commercials SET status='error',error=? WHERE id=?",(error[:240],ident))
                            con.execute("UPDATE commercial_variants SET status='error',error=? WHERE media_id=?",(error[:240],ident))
                    output.unlink(missing_ok=True)
                finally:
                    cleanup_source(ident)
        finally:
            gate.release()
            with closing(db()) as con:
                pending=work_pending(con)
            if pending:kick()

    def kick():
        if gate.acquire(blocking=False):
            threading.Thread(target=process_queue, name="commercial-transcode", daemon=True).start()

    @app.get("/api/commercials")
    def library():
        authorized("media.read", "schedule.read")
        with closing(db()) as con:
            return jsonify(items=library_rows(con),settings=settings(con),playback=public())

    @app.post("/api/commercials")
    def upload():
        authorized("media.write")
        csrf()
        request.max_content_length = MAX_UPLOAD + 1024*1024
        f = request.files.get("video")
        if not f or not f.filename:
            return jsonify(error="Selecione um vídeo."),400
        title = Path(f.filename.replace("\\","/")).stem[:100].strip() or "Comercial"
        kind = "image" if Path(f.filename).suffix.lower() in (".png",".jpg",".jpeg") else "video"
        purpose = request.form.get("purpose","commercial")
        if purpose not in ("normal","commercial"):
            return jsonify(error="Tipo de programação inválido."),400
        max_media = MAX_NORMAL_MEDIA if purpose == "normal" else MAX_MEDIA
        ident = uuid.uuid4().hex
        source = root / (ident + ".upload")
        try:
            with closing(db()) as con, con:
                con.execute("BEGIN IMMEDIATE")
                count = con.execute("SELECT COUNT(*) FROM commercials").fetchone()[0]
                if count >= MAX_ITEMS or not room(con,MAX_UPLOAD+max_media):
                    return jsonify(error="Biblioteca cheia ou espaço insuficiente."),409
                with source.open("xb") as target:
                    total = 0
                    while True:
                        chunk = f.stream.read(1024*1024)
                        if not chunk: break
                        total += len(chunk)
                        if total > MAX_UPLOAD: raise ValueError("Limite de 512 MB por arquivo.")
                        target.write(chunk)
                if total == 0: raise ValueError("Arquivo vazio.")
                position = con.execute("SELECT COALESCE(MAX(position),0)+1 FROM commercials").fetchone()[0]
                con.execute("INSERT INTO commercials(id,title,status,position,kind,purpose) VALUES(?,?,'queued',?,?,?)",(ident,title,position,kind,purpose))
        except (ValueError,OSError) as exc:
            source.unlink(missing_ok=True)
            return jsonify(error=str(exc) if isinstance(exc,ValueError) else "Falha ao gravar arquivo."),400
        kick()
        return jsonify(id=ident,status="queued"),202

    @app.post("/api/commercials/<ident>/variants")
    def retry_variants(ident):
        authorized("media.write")
        csrf()
        with closing(db()) as con,con:
            con.execute("BEGIN IMMEDIATE")
            r=con.execute("SELECT * FROM commercials WHERE id=? AND status='ready'",(ident,)).fetchone()
            if not r or not (root/(ident+".mp4")).is_file():abort(404)
            if not r["standard_checked"]:
                return jsonify(error="A verificação automática ainda está em andamento."),409
            if not queue_variants(con,r,tuple(PROFILES)):
                return jsonify(error="Espaço insuficiente para gerar versões."),409
        kick()
        return jsonify(ok=True),202

    @app.put("/api/commercials/settings")
    def update_settings():
        authorized("schedule.write")
        csrf()
        data = request.get_json(silent=True) or {}
        enabled, interval = data.get("enabled"), data.get("interval_seconds")
        if type(enabled) is not bool or type(interval) is not int or not 180 <= interval <= 14400:
            return jsonify(error="Intervalo inválido (3 a 240 minutos)."),400
        with closing(db()) as con, con:
            old = settings(con)
            anchor = old["anchor"] if old["enabled"] and old["interval_seconds"] == interval else now()+interval
            con.execute("UPDATE commercial_settings SET enabled=?,interval_seconds=?,anchor=?,manual_at=0,manual_id=NULL WHERE id=1",
                        (int(enabled),interval,anchor))
        return jsonify(ok=True)

    @app.put("/api/commercials/<ident>")
    def edit(ident):
        authorized("media.write", "schedule.write")
        csrf()
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or not data or set(data) - {"title", "enabled", "move"}:
            return jsonify(error="Dados inválidos."), 400
        if "title" in data:
            authorized("media.write")
        if "enabled" in data or "move" in data:
            authorized("schedule.write")
        with closing(db()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            r = con.execute("SELECT * FROM commercials WHERE id=?", (ident,)).fetchone()
            if not r: abort(404)
            title, enabled, move = data.get("title",r["title"]),data.get("enabled",bool(r["enabled"])),data.get("move",0)
            if not isinstance(title,str) or not 1 <= len(title.strip()) <= 100 or type(enabled) is not bool or type(move) is not int or move not in (-1,0,1):
                return jsonify(error="Dados inválidos."),400
            if enabled and r["purpose"] != "commercial":
                return jsonify(error="Mídia normal deve ser atribuída em Dispositivos e telas."),400
            if enabled and r["status"] != "ready":
                return jsonify(error="Aguarde o processamento."),409
            if move:
                op, order = ("<","DESC") if move < 0 else (">","ASC")
                other = con.execute(f"SELECT id,position FROM commercials WHERE position {op} ? ORDER BY position {order} LIMIT 1",(r["position"],)).fetchone()
                if other:
                    con.execute("UPDATE commercials SET position=? WHERE id=?",(r["position"],other["id"]))
                    con.execute("UPDATE commercials SET position=? WHERE id=?",(other["position"],ident))
            con.execute("UPDATE commercials SET title=?,enabled=? WHERE id=?",(title.strip(),int(enabled),ident))
        return jsonify(ok=True)

    @app.delete("/api/commercials/<ident>")
    def delete(ident):
        authorized("media.delete")
        csrf()
        with closing(db()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            r = con.execute("SELECT status FROM commercials WHERE id=?",(ident,)).fetchone()
            if not r: abort(404)
            if r["status"] in ("queued","processing") or con.execute("SELECT 1 FROM commercial_variants WHERE media_id=? AND status IN ('queued','processing')",(ident,)).fetchone():
                return jsonify(error="Aguarde o processamento terminar."),409
            con.execute("DELETE FROM commercials WHERE id=?",(ident,))
            con.execute("UPDATE commercial_settings SET manual_id=NULL,manual_at=0 WHERE manual_id=?",(ident,))
        (root / (ident + ".mp4")).unlink(missing_ok=True)
        (root / (ident + ".jpg")).unlink(missing_ok=True)
        for profile in PROFILES:(root/(ident+"."+profile+".mp4")).unlink(missing_ok=True)
        (root/(ident+".upload")).unlink(missing_ok=True)
        return jsonify(ok=True)

    @app.post("/api/commercials/play")
    def play():
        authorized("schedule.write")
        csrf()
        data = request.get_json(silent=True) or {}
        ident = data.get("id")
        with closing(db()) as con, con:
            if not isinstance(ident,str) or not con.execute("SELECT 1 FROM commercials WHERE id=? AND status='ready' AND purpose='commercial' AND duration<=? AND size<?",(ident,MAX_DURATION,MAX_MEDIA)).fetchone():
                return jsonify(error="Vídeo indisponível."),400
            con.execute("UPDATE commercial_settings SET manual_at=?,manual_id=? WHERE id=1",(now()+15,ident))
        return jsonify(ok=True)

    @app.post("/api/commercials/stop")
    def stop():
        authorized("schedule.write")
        csrf()
        with closing(db()) as con, con:
            con.execute("UPDATE commercial_settings SET enabled=0,manual_at=0,manual_id=NULL WHERE id=1")
        return jsonify(ok=True)

    @app.get("/api/commercials/thumbnail/<ident>/<digest>")
    def thumbnail(ident,digest):
        authorized("media.read", "schedule.read")
        with closing(db()) as con:
            r = con.execute("SELECT sha256 FROM commercials WHERE id=? AND status='ready'",(ident,)).fetchone()
        if not r or r["sha256"] != digest: abort(404)
        path = root / (ident + ".jpg")
        if not path.is_file(): abort(404)
        return send_file(path,mimetype="image/jpeg",conditional=True)

    @app.get("/api/commercials/media/<ident>/<digest>")
    def media(ident,digest):
        with closing(db()) as con:
            r = con.execute("SELECT sha256 FROM commercials WHERE id=? AND status='ready'",(ident,)).fetchone()
            if not r:abort(404)
            v=con.execute("SELECT profile FROM commercial_variants WHERE media_id=? AND sha256=? AND status='ready'",(ident,digest)).fetchone() if r["sha256"]!=digest else None
        if r["sha256"]!=digest and not v:abort(404)
        path = root / (ident + ("."+v["profile"] if v else "") + ".mp4")
        if not path.is_file(): abort(404)
        return send_file(path,mimetype="video/mp4",conditional=True,max_age=31536000,etag=digest)

    with closing(db()) as con,con:
        # An absent original cannot be reconstructed in the background.
        # Keep its database row and existing scheduling metadata untouched.
        con.execute("BEGIN IMMEDIATE")
        for row in con.execute("SELECT id FROM commercials WHERE status='ready' AND standard_checked=0").fetchall():
            if not (root/(row["id"]+".mp4")).is_file():
                con.execute("UPDATE commercials SET standard_checked=1 WHERE id=?",(row["id"],))
        for row in con.execute("SELECT id FROM commercials WHERE status IN ('ready','error') AND NOT EXISTS (SELECT 1 FROM commercial_variants WHERE media_id=commercials.id AND status IN ('queued','processing'))").fetchall():
            (root/(row["id"]+".upload")).unlink(missing_ok=True)
        pending=work_pending(con)
    if pending:kick()
    return public
