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
MAX_ITEMS = 30
MAX_DURATION = 120
DISK_BUDGET = 3 * 1024**3

def now():
    return int(time.time())

def manifest(rows, settings, clock, manual=0, manual_id=None):
    """One complete video per interval, deterministic across all players."""
    ready = [r for r in rows if r["status"] == "ready" and r["enabled"]]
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
        chosen = next((r for r in rows if r["id"] == manual_id and r["status"] == "ready"), None)
        if chosen:
            candidate = item(chosen, manual)
            if clock < manual:
                upcoming = candidate
            elif clock < candidate["ends_at"]:
                active = candidate
    return {"active": active, "next": upcoming}

def register_commercials(app, db, folder, authorized, csrf):
    root = Path(folder) / "commercials"
    root.mkdir(exist_ok=True)
    gate = threading.Lock()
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

    def process_queue():
        try:
            while True:
                with closing(db()) as con, con:
                    con.execute("BEGIN IMMEDIATE")
                    r = con.execute("SELECT id,kind FROM commercials WHERE status='queued' ORDER BY position LIMIT 1").fetchone()
                    if not r:
                        return
                    ident = r["id"]
                    con.execute("UPDATE commercials SET status='processing' WHERE id=?", (ident,))
                source = root / (ident + ".upload")
                temp = root / (ident + ".tmp.mp4")
                output = root / (ident + ".mp4")
                try:
                    probe = subprocess.run(["ffprobe","-v","error","-protocol_whitelist","file,pipe",
                        "-show_entries","format=duration:stream=codec_type,codec_name,width,height","-of","json",str(source)],
                        capture_output=True,check=True,timeout=30)
                    data = json.loads(probe.stdout)
                    image = r["kind"] == "image"
                    duration = 10.0 if image else float(data["format"]["duration"])
                    streams = [v for v in data["streams"] if v["codec_type"] == "video"]
                    if not math.isfinite(duration) or not 1 <= duration <= MAX_DURATION or not streams:
                        raise ValueError("Envie um vídeo com duração de 1 a 120 segundos.")
                    if streams[0]["width"] * streams[0]["height"] > 7680*4320:
                        raise ValueError("Resolução de origem acima de 8K.")
                    if image and streams[0].get("codec_name") not in ("png","mjpeg"): raise ValueError("Imagem inválida.")
                    subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-threads","2",
                        "-protocol_whitelist","file,pipe",*(["-f","image2","-c:v",streams[0]["codec_name"],"-loop","1"] if image else []),"-i",str(source),"-map","0:v:0","-an","-sn","-dn",
                        "-map_metadata","-1","-vf","scale=w='min(if(gte(iw,ih),1920,1080),iw)':h='min(if(gte(iw,ih),1080,1920),ih)':force_original_aspect_ratio=decrease:force_divisible_by=2,fps=24,setsar=1",
                        "-filter_threads","1","-c:v","libx264","-threads","2","-preset","veryfast","-crf","22",
                        "-maxrate","5M","-bufsize","5M","-pix_fmt","yuv420p","-profile:v","main",
                        "-g","48","-movflags","+faststart","-t",str(10 if image else MAX_DURATION),"-fs",str(MAX_MEDIA),str(temp)],
                        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=900)
                    if not 0 < temp.stat().st_size < MAX_MEDIA:
                        raise ValueError("O vídeo convertido excede o limite.")
                    p = subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","json",str(temp)],
                        capture_output=True,check=True,timeout=20)
                    length = float(json.loads(p.stdout)["format"]["duration"])
                    if not math.isfinite(length) or length < duration - 1 or length > MAX_DURATION + 0.1:
                        raise ValueError("Conversão incompleta.")
                    with temp.open("rb") as f:
                        digest = hashlib.file_digest(f, "sha256").hexdigest()
                    size = temp.stat().st_size
                    os.replace(temp, output)
                    with closing(db()) as con, con:
                        con.execute("UPDATE commercials SET status='ready',sha256=?,size=?,duration=?,error=NULL WHERE id=?",
                            (digest,size,max(1,math.ceil(length)),ident))
                except Exception as exc:
                    app.logger.warning("Commercial %s conversion failed: %s",ident,type(exc).__name__)
                    error = str(exc) if isinstance(exc,ValueError) else "Não foi possível converter o arquivo. Verifique o formato e tente novamente."
                    with closing(db()) as con, con:
                        con.execute("UPDATE commercials SET status='error',error=? WHERE id=?", (error[:240],ident))
                    output.unlink(missing_ok=True)
                finally:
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
        authorized()
        with closing(db()) as con:
            return jsonify(items=rows(con),settings=settings(con),playback=public())

    @app.post("/api/commercials")
    def upload():
        authorized()
        csrf()
        request.max_content_length = MAX_UPLOAD + 1024*1024
        f = request.files.get("video")
        if not f or not f.filename:
            return jsonify(error="Selecione um vídeo."),400
        title = Path(f.filename.replace("\\","/")).stem[:100].strip() or "Comercial"
        kind = "image" if Path(f.filename).suffix.lower() in (".png",".jpg",".jpeg") else "video"
        ident = uuid.uuid4().hex
        source = root / (ident + ".upload")
        try:
            with closing(db()) as con, con:
                con.execute("BEGIN IMMEDIATE")
                count = con.execute("SELECT COUNT(*) FROM commercials").fetchone()[0]
                occupied = sum(p.stat().st_size for p in root.iterdir() if p.is_file())
                if count >= MAX_ITEMS or occupied + MAX_UPLOAD > DISK_BUDGET or shutil.disk_usage(root).free < MAX_UPLOAD + MAX_MEDIA:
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
                con.execute("INSERT INTO commercials(id,title,status,position,kind) VALUES(?,?,'queued',?,?)",(ident,title,position,kind))
        except (ValueError,OSError) as exc:
            source.unlink(missing_ok=True)
            return jsonify(error=str(exc) if isinstance(exc,ValueError) else "Falha ao gravar arquivo."),400
        kick()
        return jsonify(id=ident,status="queued"),202

    @app.put("/api/commercials/settings")
    def update_settings():
        authorized()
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
        authorized()
        csrf()
        data = request.get_json(silent=True) or {}
        with closing(db()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            r = con.execute("SELECT * FROM commercials WHERE id=?", (ident,)).fetchone()
            if not r: abort(404)
            title, enabled, move = data.get("title",r["title"]),data.get("enabled",bool(r["enabled"])),data.get("move",0)
            if not isinstance(title,str) or not 1 <= len(title.strip()) <= 100 or type(enabled) is not bool or type(move) is not int or move not in (-1,0,1):
                return jsonify(error="Dados inválidos."),400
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
        authorized()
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
        return jsonify(ok=True)

    @app.post("/api/commercials/play")
    def play():
        authorized()
        csrf()
        data = request.get_json(silent=True) or {}
        ident = data.get("id")
        with closing(db()) as con, con:
            if not isinstance(ident,str) or not con.execute("SELECT 1 FROM commercials WHERE id=? AND status='ready'",(ident,)).fetchone():
                return jsonify(error="Vídeo indisponível."),400
            con.execute("UPDATE commercial_settings SET manual_at=?,manual_id=? WHERE id=1",(now()+15,ident))
        return jsonify(ok=True)

    @app.post("/api/commercials/stop")
    def stop():
        authorized()
        csrf()
        with closing(db()) as con, con:
            con.execute("UPDATE commercial_settings SET enabled=0,manual_at=0,manual_id=NULL WHERE id=1")
        return jsonify(ok=True)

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
