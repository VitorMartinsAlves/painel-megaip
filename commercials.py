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

def now():
    return int(time.time())

def ad_eligible(row):
    return row.get("purpose","commercial") == "commercial" and 1 <= (row.get("duration") or 0) <= MAX_DURATION and 0 < (row.get("size") or 0) < MAX_MEDIA

def manifest(rows, settings, clock, manual=0, manual_id=None):
    """One complete video per interval, deterministic across all players."""
    ready = [r for r in rows if r["status"] == "ready" and r["enabled"] and ad_eligible(r)]
    def item(r, start):
        return {"id": r["id"], "title": r["title"], "sha256": r["sha256"],
                "size": r["size"], "duration": r["duration"],
                "started_at": start, "ends_at": start + r["duration"]}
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
    def report(ident, sample):
        with progress_lock:
            progress[ident] = {**sample, 'updated_at': now()}
    def library_rows(con):
        items = rows(con)
        for item in items:
            item['thumbnail'] = (root / (item['id'] + '.jpg')).is_file()
        with progress_lock:
            for item in items:
                if item['status'] == 'processing':
                    item['conversion'] = progress.get(item['id'], {'phase':'preparing','percent':None,'eta_seconds':None})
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

    def process_queue():
        try:
            while True:
                with closing(db()) as con, con:
                    con.execute("BEGIN IMMEDIATE")
                    r = con.execute("SELECT id,kind,purpose FROM commercials WHERE status='queued' ORDER BY position LIMIT 1").fetchone()
                    if not r:
                        return
                    ident = r["id"]
                    con.execute("UPDATE commercials SET status='processing' WHERE id=?", (ident,))
                source = root / (ident + ".upload")
                temp = root / (ident + ".tmp.mp4")
                output = root / (ident + ".mp4")
                try:
                    report(ident, {'phase':'preparing','percent':None,'eta_seconds':None})
                    probe = subprocess.run(["ffprobe","-v","error","-protocol_whitelist","file,pipe",
                        "-show_entries","format=duration:stream=codec_type,codec_name,width,height","-of","json",str(source)],
                        capture_output=True,check=True,timeout=30)
                    data = json.loads(probe.stdout)
                    image = r["kind"] == "image"
                    duration = 10.0 if image else float(data["format"]["duration"])
                    streams = [v for v in data["streams"] if v["codec_type"] == "video"]
                    normal = r["purpose"] == "normal"
                    max_duration = MAX_NORMAL_DURATION if normal else MAX_DURATION
                    max_media = MAX_NORMAL_MEDIA if normal else MAX_MEDIA
                    if not math.isfinite(duration) or not 1 <= duration <= max_duration or not streams:
                        raise ValueError("Programação normal: vídeo de 1 segundo a 30 minutos." if normal else "Comercial: vídeo de 1 a 120 segundos. Para vídeos mais longos, envie como Programação normal.")
                    # Reserve space for container overhead without changing playback speed.
                    rate = min(5000, int(max_media * 8 * .90 / max(duration,1) / 1000))
                    bitrate = str(rate)+"k"
                    if shutil.disk_usage(root).free < max_media:
                        raise ValueError("Espaço insuficiente para conversão.")
                    if streams[0]["width"] * streams[0]["height"] > 7680*4320:
                        raise ValueError("Resolução de origem acima de 8K.")
                    if image and streams[0].get("codec_name") not in ("png","mjpeg"): raise ValueError("Imagem inválida.")
                    run_encoder(["ffmpeg","-nostdin","-v","error","-y","-threads","2",
                        "-protocol_whitelist","file,pipe",*(["-f","image2","-c:v",streams[0]["codec_name"],"-loop","1"] if image else []),"-i",str(source),"-map","0:v:0","-an","-sn","-dn",
                        "-map_metadata","-1","-vf","scale=w='min(if(gte(iw,ih),1920,1080),iw)':h='min(if(gte(iw,ih),1080,1920),ih)':force_original_aspect_ratio=decrease:force_divisible_by=2,fps=24,setsar=1",
                        "-filter_threads","1","-c:v","libx264","-threads","2","-preset","veryfast","-crf","22",
                        "-maxrate",bitrate,"-bufsize",bitrate,"-pix_fmt","yuv420p","-profile:v","main",
                        "-g","48","-movflags","+faststart","-t",str(10 if image else max_duration),"-fs",str(max_media),str(temp)],
                        duration, 7200 if normal else 900, lambda sample: report(ident, sample))
                    report(ident, {"phase":"finalizing","percent":99,"eta_seconds":None})
                    if not 0 < temp.stat().st_size < max_media:
                        raise ValueError("O vídeo convertido excede o limite.")
                    p = subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","json",str(temp)],
                        capture_output=True,check=True,timeout=20)
                    length = float(json.loads(p.stdout)["format"]["duration"])
                    if not math.isfinite(length) or length < duration - 1 or length > max_duration + 0.1:
                        raise ValueError("Conversão incompleta.")
                    with temp.open("rb") as f:
                        digest = hashlib.file_digest(f, "sha256").hexdigest()
                    size = temp.stat().st_size
                    os.replace(temp, output)
                    make_thumbnail(ident)
                    with closing(db()) as con, con:
                        con.execute("UPDATE commercials SET status='ready',sha256=?,size=?,duration=?,error=NULL WHERE id=?",
                            (digest,size,max(1,min(max_duration,math.ceil(length))),ident))
                except Exception as exc:
                    app.logger.warning("Commercial %s conversion failed: %s",ident,type(exc).__name__)
                    error = str(exc) if isinstance(exc,ValueError) else "Não foi possível converter o arquivo. Verifique o formato e tente novamente."
                    with closing(db()) as con, con:
                        con.execute("UPDATE commercials SET status='error',error=? WHERE id=?", (error[:240],ident))
                    output.unlink(missing_ok=True)
                finally:
                    with progress_lock:
                        progress.pop(ident, None)
                    source.unlink(missing_ok=True)
                    temp.unlink(missing_ok=True)
        finally:
            gate.release()
            # Avoid missing an upload arriving between the final query and unlock.
            with closing(db()) as con:
                pending = con.execute("SELECT 1 FROM commercials WHERE status='queued' LIMIT 1").fetchone()
            if pending:
                kick()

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
                occupied = sum(p.stat().st_size for p in root.iterdir() if p.is_file())
                if count >= MAX_ITEMS or occupied + MAX_UPLOAD + max_media > DISK_BUDGET or shutil.disk_usage(root).free < MAX_UPLOAD + max_media:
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
            if r["status"] in ("queued","processing"):
                return jsonify(error="Aguarde o processamento terminar."),409
            con.execute("DELETE FROM commercials WHERE id=?",(ident,))
            con.execute("UPDATE commercial_settings SET manual_id=NULL,manual_at=0 WHERE manual_id=?",(ident,))
        (root / (ident + ".mp4")).unlink(missing_ok=True)
        (root / (ident + ".jpg")).unlink(missing_ok=True)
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
        if not r or r["sha256"] != digest: abort(404)
        path = root / (ident + ".mp4")
        if not path.is_file(): abort(404)
        return send_file(path,mimetype="video/mp4",conditional=True,max_age=31536000,etag=digest)

    with closing(db()) as con:
        if con.execute("SELECT 1 FROM commercials WHERE status='queued' LIMIT 1").fetchone():
            kick()
    return public
