import os
import json
import hmac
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
        out[key] = val.strip()
    return out

def create_app(data_dir=None, password=None):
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
    def read():
        with closing(db()) as con:
            row = con.execute("SELECT * FROM state WHERE id=1").fetchone()
        return {"version": row["version"], "updated": row["updated"], "data": json.loads(row["payload"])}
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
    @app.get("/healthz")
    def health():
        read()
        return jsonify(ok=True)
    @app.get("/api/state")
    def state():
        return jsonify({**read(), 'mapping': PANEL_MONTHS})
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
        if not isinstance(supplied, str) or not hmac.compare_digest(supplied.encode(), password.encode()):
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
            version = number(body.get("version"), 0, 2**63-2, False)
            data = clean_state(body.get("data"))
        except ValueError as exc:
            return jsonify(error=str(exc)), 400
        updated = datetime.now(timezone.utc).isoformat()
        with closing(db()) as con, con:
            result = con.execute("UPDATE state SET version=version+1,payload=?,updated=? WHERE id=1 AND version=?",
                                 (json.dumps(data, ensure_ascii=False), updated, version))
            if result.rowcount != 1:
                return jsonify(error="Outra publicação ocorreu. Recarregue antes de salvar."), 409
        return jsonify(version=version+1, data=data, updated=updated)
    return app

if __name__ == "__main__":
    from waitress import serve
    load_dotenv(ROOT / ".env")
    serve(create_app(), host="0.0.0.0", port=int(os.environ.get("PORT", 8080)), threads=8)
