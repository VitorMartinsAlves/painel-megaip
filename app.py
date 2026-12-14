import os
import json
import hmac
import hashlib
import secrets
import sqlite3
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from flask import Flask, request, jsonify, session, abort, send_from_directory, redirect
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
PANEL_MONTHS = {4: 1, 8: 2, 9: 3, 6: 4, 5: 5, 10: 6, 7: 7, 12: 8, 3: 9, 2: 10, 11: 11, 13: 12}
FIELDS = ("installed", "cancelled", "additional")
DEFAULT_SLOGAN = "EU SOU MEGA, SOU MEGA IP, NÓS CHEGAMOS PRA VENCER !!!"

def initial_state():
    now = datetime.now()
    return {"year": now.year, "goal": None, "slogan": DEFAULT_SLOGAN, "footer": "12 -10, 12 -10, 12 -10",
            "compare": [max(1, now.month - 1), max(2, now.month)],
            "months": [{key: None for key in FIELDS} for _ in range(12)]}

def number(value, low=0, high=100000000, nullable=True):
    if nullable and value is None:
        return None
    if type(value) is not int or not low <= value <= high:
        raise ValueError("Número inválido.")
    return value

def clean_state(data):
    if not isinstance(data, dict):
        raise ValueError("Dados inválidos.")
    months = data.get("months")
    compare = data.get("compare")
    if not isinstance(months, list) or len(months) != 12 or not all(isinstance(m, dict) for m in months):
        raise ValueError("Informe os 12 meses.")
    if not isinstance(compare, list) or len(compare) != 2:
        raise ValueError("Selecione dois meses.")
    compare = [number(m, 1, 12, False) for m in compare]
    if compare[0] == compare[1]:
        raise ValueError("Selecione meses diferentes.")
    out = {"year": number(data.get("year"), 2000, 2100, False), "goal": number(data.get("goal")), "compare": compare,
           "months": [{key: number(m.get(key)) for key in FIELDS} for m in months]}
    for key, limit in (("slogan", 180), ("footer", 100)):
        val = data.get(key)
        if not isinstance(val, str) or len(val) > limit:
            raise ValueError("Texto inválido.")
        try:
            val.encode("utf-8")
        except UnicodeEncodeError:
            raise ValueError("Texto contém caracteres inválidos.") from None
        if any(ord(ch) < 32 or ord(ch) == 127 or ch in "\u2028\u2029" for ch in val):
            raise ValueError("Use texto em uma única linha.")
        out[key] = val.strip()
    return out

def create_app(data_dir=None, password=None, start_worker=False):
    app = Flask(__name__, static_folder=str(ROOT / "static"))
    password = password if password is not None else os.environ.get("ADMIN_PASSWORD", "")
    if len(password) < 12 or password == "troque-por-uma-senha-forte":
        raise RuntimeError("Defina ADMIN_PASSWORD com pelo menos 12 caracteres, diferente do exemplo.")
    app.config.update(SECRET_KEY=secrets.token_hex(32), SESSION_COOKIE_HTTPONLY=True,
                      SESSION_COOKIE_SAMESITE="Strict", SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE") == "1",
                      MAX_CONTENT_LENGTH=65536)
    folder = Path(data_dir or os.environ.get("DATA_DIR", ROOT / "data"))
    folder.mkdir(parents=True, exist_ok=True)
    dbpath = folder / "state.sqlite3"
    def db():
        con = sqlite3.connect(dbpath, timeout=10)
        con.row_factory = sqlite3.Row
        return con
    from contextlib import closing
    with closing(db()) as con, con:
        con.execute("CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY CHECK(id=1), version INTEGER NOT NULL, payload TEXT NOT NULL, updated TEXT)")
        con.execute("INSERT OR IGNORE INTO state VALUES (1, 0, ?, NULL)", (json.dumps(initial_state()),))
        con.execute("CREATE TABLE IF NOT EXISTS campaign (id INTEGER PRIMARY KEY CHECK(id=1), kind TEXT NOT NULL, started_at INTEGER NOT NULL, ends_at INTEGER NOT NULL)")
        con.execute("INSERT OR IGNORE INTO campaign VALUES (1, 'indicators', 0, 0)")
    def revision(version, updated, data):
        encoded = json.dumps([version, updated, data], sort_keys=True, ensure_ascii=True, separators=(",", ":"))
        return hashlib.sha256(encoded.encode("ascii")).hexdigest()
    def snapshot(row):
        data = json.loads(row["payload"])
        return {"version": row["version"], "updated": row["updated"], "data": data,
                "revision": revision(row["version"], row["updated"], data)}
    def read():
        with closing(db()) as con:
            row = con.execute("SELECT * FROM state WHERE id=1").fetchone()
        return snapshot(row)
    def authorized():
        if not session.get("admin"):
            abort(401)
    def csrf():
        expected = session.get("csrf")
        supplied = request.headers.get("X-CSRF-Token", "")
        if not expected or not hmac.compare_digest(supplied.encode("utf-8"), expected.encode("utf-8")):
            abort(403)
    attempts = {}
    lock = threading.Lock()
    @app.after_request
    def headers(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'self'; object-src 'none'; base-uri 'none'; form-action 'self'"
        return response
    @app.get("/")
    def home():
        return redirect("/admin")
    @app.get("/admin")
    def admin():
        return send_from_directory(app.static_folder, "admin.html")
    @app.get("/display/<int:panel>")
    def display(panel):
        if panel != 1 and panel not in PANEL_MONTHS:
            abort(404)
        return send_from_directory(app.static_folder, "display.html")
    @app.get("/campaign-preview")
    def campaign_preview():
        return send_from_directory(app.static_folder, "display.html")
    def campaign_state():
        with closing(db()) as con:
            row = con.execute("SELECT kind,started_at,ends_at FROM campaign WHERE id=1").fetchone()
        return dict(row)
    @app.get("/api/campaign")
    def get_campaign():
        authorized()
        return jsonify(campaign_state())
    @app.put("/api/campaign")
    def set_campaign():
        authorized()
        csrf()
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or body.get("kind") not in ("christmas", "indicators"):
            return jsonify(error="Campanha inválida."), 400
        kind = body["kind"]
        duration = body.get("duration_minutes")
        if kind == "christmas" and (type(duration) is not int or duration not in (1, 5, 15, 30, 60)):
            return jsonify(error="Duração inválida."), 400
        start = int(time.time()) if kind == "christmas" else 0
        end = start + duration * 60 if kind == "christmas" else 0
        with closing(db()) as con, con:
            con.execute("UPDATE campaign SET kind=?,started_at=?,ends_at=? WHERE id=1", (kind, start, end))
        return jsonify(kind=kind, started_at=start, ends_at=end)
    @app.get("/healthz")
    def health():
        read()
        return jsonify(ok=True)
    @app.get("/api/state")
    def state():
        return jsonify({**read(), 'mapping': PANEL_MONTHS, 'campaign': campaign_state()})
    @app.get("/api/session")
    def session_info():
        session.setdefault("csrf", secrets.token_hex(32))
        return jsonify(admin=bool(session.get("admin")), csrf=session["csrf"])
    @app.post("/api/login")
    def login():
        csrf()
        ip = request.remote_addr or "unknown"
        now = time.monotonic()
        with lock:
            for key in list(attempts):
                if now - attempts[key][0] >= 60:
                    del attempts[key]
            start, count = attempts.get(ip, (now, 0))
            if count >= 8:
                return jsonify(error="Muitas tentativas. Aguarde um minuto."), 429
            attempts[ip] = (start, count + 1)
        body = request.get_json(silent=True)
        supplied = body.get("password", "") if isinstance(body, dict) else ""
        if not isinstance(supplied, str) or not hmac.compare_digest(supplied.encode("utf-8", errors="surrogatepass"), password.encode("utf-8")):
            return jsonify(error="Senha incorreta."), 401
        with lock:
            attempts.pop(ip, None)
        session.clear()
        session.update(admin=True, csrf=secrets.token_hex(32))
        return jsonify(admin=True, csrf=session["csrf"])
    @app.post("/api/logout")
    def logout():
        csrf()
        session.clear()
        return jsonify(ok=True)
    @app.put("/api/state")
    def update():
        authorized()
        csrf()
        body = request.get_json(silent=True)
        try:
            if not isinstance(body, dict):
                raise ValueError("Dados inválidos.")
            version = number(body.get("version"), 0, 2**53-2, False)
            base_revision = body.get("revision")
            if base_revision is not None and (not isinstance(base_revision, str) or len(base_revision) != 64 or any(c not in "0123456789abcdef" for c in base_revision)):
                raise ValueError("Revisão inválida.")
            data = clean_state(body.get("data"))
        except ValueError as exc:
            return jsonify(error=str(exc)), 400
        updated = datetime.now(timezone.utc).isoformat()
        with closing(db()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            current = snapshot(con.execute("SELECT * FROM state WHERE id=1").fetchone())
            if con.execute("SELECT mode FROM ixc_settings WHERE id=1").fetchone()["mode"] == "ixc" and (
                    data["months"] != current["data"]["months"] or data["year"] != current["data"]["year"]):
                return jsonify(error="Ano e resultados mensais são controlados pelo IXC. Use o modo manual para editá-los."), 409
            if base_revision is not None and not hmac.compare_digest(base_revision, current["revision"]):
                return jsonify(error="Os dados do servidor mudaram. Recarregue antes de salvar."), 409
            if "published" in current["data"]:
                data["published"] = current["data"]["published"]
            result = con.execute("UPDATE state SET version=version+1,payload=?,updated=? WHERE id=1 AND version=?",
                                 (json.dumps(data, ensure_ascii=False), updated, version))
            if result.rowcount != 1:
                return jsonify(error="Outra publicação ocorreu. Recarregue antes de salvar."), 409
        return jsonify(version=version+1, data=data, updated=updated, revision=revision(version+1, updated, data))
    @app.put("/api/panels/<int:panel>")
    def publish_panel(panel):
        authorized()
        csrf()
        if not 1 <= panel <= 13:
            abort(404)
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or type(body.get("published")) is not bool or not isinstance(body.get("revision"), str):
            return jsonify(error="Publicação inválida."), 400
        published = body["published"]
        updated = datetime.now(timezone.utc).isoformat()
        with closing(db()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            current = snapshot(con.execute("SELECT * FROM state WHERE id=1").fetchone())
            if body["revision"] != current["revision"]:
                return jsonify(error="Os dados do servidor mudaram. Recarregue antes de publicar."), 409
            data = current["data"]
            automatic = con.execute("SELECT mode FROM ixc_settings WHERE id=1").fetchone()["mode"] == "ixc"
            try:
                if published and panel == 1:
                    settings = body.get("settings")
                    if not isinstance(settings, dict) or set(settings) != {"year", "goal", "slogan", "footer", "compare"}:
                        raise ValueError("Configuração do painel 01 inválida.")
                    if automatic and settings["year"] != data["year"]:
                        return jsonify(error="Ano controlado pelo IXC."), 409
                    data = clean_state({**data, **settings}) | {k: data[k] for k in ("published",) if k in data}
                elif published and not automatic:
                    month = body.get("month")
                    if not isinstance(month, dict) or set(month) != set(FIELDS):
                        raise ValueError("Informe os valores do mês.")
                    data["months"][PANEL_MONTHS[panel]-1] = {k: number(month[k]) for k in FIELDS}
                elif published and "month" in body:
                    return jsonify(error="Resultados controlados pelo IXC."), 409
            except ValueError as exc:
                return jsonify(error=str(exc)), 400
            # Existing databases and older clients retain their original visibility.
            visibility = dict(data.get("published", {}))
            visibility[str(panel)] = published
            data["published"] = visibility
            version = current["version"] + 1
            con.execute("UPDATE state SET version=?,payload=?,updated=? WHERE id=1",
                        (version, json.dumps(data, ensure_ascii=False), updated))
        return jsonify(version=version, data=data, updated=updated, revision=revision(version, updated, data))
    from ixc import register_ixc
    register_ixc(app, db, authorized, csrf, snapshot, start_worker)
    from backups import register_backups
    register_backups(app, db, authorized, csrf, snapshot, clean_state, number)
    from player_updates import register_player_updates
    register_player_updates(app, folder)
    return app

if __name__ == "__main__":
    from waitress import serve
    load_dotenv(ROOT / ".env")
    serve(create_app(start_worker=True), host="0.0.0.0", port=int(os.environ.get("PORT", 8080)), threads=8)
