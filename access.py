"""Administrative identity and group-based authorization (players remain independent)."""
import json
import re
import secrets
import threading
import time
from contextlib import closing
from datetime import datetime, timezone
from flask import abort, g, jsonify, request, session
from werkzeug.security import generate_password_hash, check_password_hash

AREAS = [
    ("Telas", [("screens.read", "Consultar telas"), ("screens.write", "Configurar, aprovar e bloquear telas")]),
    ("Programação", [("schedule.read", "Consultar programação (inclui telas, mídias e prévia necessárias)"), ("schedule.write", "Publicar e remover programações")]),
    ("Biblioteca", [("media.read", "Consultar e visualizar mídias"), ("media.write", "Enviar e renomear mídias"), ("media.delete", "Excluir mídias, inclusive das programações")]),
    ("Indicadores", [("indicators.read", "Consultar resultados e consolidado"), ("indicators.write", "Editar, publicar e ocultar indicadores")]),
    ("Prévia", [("preview.read", "Ver prévias das telas")]),
    ("Integração IXC", [("integration.read", "Consultar configurações"), ("integration.write", "Alterar fonte, testar e sincronizar indicadores")]),
    ("Diagnóstico", [("diagnostics.read", "Consultar e exportar logs e versões")]),
    ("Backup", [("backup.read", "Exportar indicadores"), ("backup.write", "Importar e restaurar indicadores e fonte IXC")]),
    ("Acessos", [("access.manage", "Administrar usuários e grupos (pode conceder qualquer permissão)")]),
]
ALL = frozenset(p for _, entries in AREAS for p, _ in entries)
CATALOG = [{"area": area, "permissions": [{"id": p, "label": label} for p, label in entries]} for area, entries in AREAS]


def normalized_permissions(values):
    if not isinstance(values, list) or any(not isinstance(v, str) or v not in ALL for v in values):
        raise ValueError("Permissões inválidas.")
    result = set(values)
    for p in tuple(result):
        if p.endswith((".write", ".delete")):
            result.add(p.split(".")[0] + ".read")
    return sorted(result)


def name(value, label):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 100 or not value.isprintable():
        raise ValueError(label + " inválido.")
    return value.strip()


def username(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{2,49}", value.strip()):
        raise ValueError("Usuário: use de 3 a 50 letras, números, pontos, hífens ou sublinhados.")
    return value.strip().lower()


def valid_password(value):
    if not isinstance(value, str) or not 12 <= len(value) <= 128:
        raise ValueError("A senha precisa ter de 12 a 128 caracteres.")
    try:
        value.encode("utf-8")
    except UnicodeError:
        raise ValueError("Senha inválida.") from None
    return value


def register_access(app, db, root_password, csrf):
    with closing(db()) as con, con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS access_users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL, password_hash TEXT NOT NULL,
            enabled INTEGER NOT NULL DEFAULT 1, auth_version INTEGER NOT NULL DEFAULT 1,
            last_login TEXT
        );
        CREATE TABLE IF NOT EXISTS access_groups (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL COLLATE NOCASE UNIQUE,
            permissions TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS access_members (
            user_id INTEGER NOT NULL REFERENCES access_users(id) ON DELETE CASCADE,
            group_id INTEGER NOT NULL REFERENCES access_groups(id) ON DELETE CASCADE,
            PRIMARY KEY(user_id, group_id)
        );
        """)
    root_hash = generate_password_hash(root_password)
    attempts = {}
    lock = threading.Lock()
    hashes = threading.BoundedSemaphore(2)

    def identity():
        if "access_identity" in g:
            return g.access_identity
        uid = session.get("uid")
        user = None
        if uid == 0:
            user = {"id": 0, "username": "admin", "name": "Administrador", "permissions": sorted(ALL), "root": True}
        elif type(uid) is int:
            with closing(db()) as con:
                row = con.execute("SELECT * FROM access_users WHERE id=? AND enabled=1", (uid,)).fetchone()
                if row and row["auth_version"] == session.get("auth_version"):
                    permissions = set()
                    for r in con.execute("SELECT permissions FROM access_groups JOIN access_members ON id=group_id WHERE user_id=?", (uid,)):
                        permissions.update(json.loads(r["permissions"]))
                    user = {"id": uid, "username": row["username"], "name": row["name"], "root": False,
                            "permissions": sorted(permissions & ALL)}
        g.access_identity = user
        return user

    def has(*permissions):
        user = identity()
        return bool(user and (user["root"] or set(permissions).intersection(user["permissions"])))

    def authorize(*permissions):
        if not identity():
            abort(401)
        if not has(*permissions):
            abort(403)

    def info():
        user = identity()
        return {"authenticated": user is not None, "admin": bool(user and user["root"]),
                "user": user, "permissions": user["permissions"] if user else [],
                "csrf": session.setdefault("csrf", secrets.token_hex(32))}

    @app.get("/api/session")
    def session_info():
        return jsonify(info())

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
        try:
            login_name = username(body.get("username")) if isinstance(body, dict) else ""
            supplied = body.get("password")
            if not isinstance(supplied, str) or not 1 <= len(supplied) <= 4096:
                raise ValueError()
            supplied.encode("utf-8")
        except (ValueError, UnicodeError):
            return jsonify(error="Usuário ou senha incorretos."), 401
        row = None
        if login_name != "admin":
            with closing(db()) as con:
                row = con.execute("SELECT * FROM access_users WHERE username=?", (login_name,)).fetchone()
        if not hashes.acquire(blocking=False):
            return jsonify(error="Servidor ocupado. Tente novamente."), 429
        try:
            matches = check_password_hash(row["password_hash"] if row else root_hash, supplied)
        finally:
            hashes.release()
        if not matches or (login_name != "admin" and (not row or not row["enabled"])):
            return jsonify(error="Usuário ou senha incorretos."), 401
        with lock:
            attempts.pop(ip, None)
        session.clear()
        session.update(uid=row["id"] if row else 0, auth_version=row["auth_version"] if row else 1,
                       csrf=secrets.token_hex(32), admin=row is None)
        session.permanent = True
        if row:
            with closing(db()) as con, con:
                con.execute("UPDATE access_users SET last_login=? WHERE id=?", (datetime.now(timezone.utc).isoformat(), row["id"]))
        g.pop("access_identity", None)
        return jsonify(info())

    @app.post("/api/logout")
    def logout():
        csrf()
        session.clear()
        return jsonify(ok=True)

    def manage(write=False):
        authorize("access.manage")
        if write:
            csrf()

    def body():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise ValueError("Dados inválidos.")
        return data

    def failure(exc):
        return jsonify(error=str(exc)), 400

    @app.get("/api/access")
    def access_list():
        manage()
        with closing(db()) as con:
            memberships = {}
            for r in con.execute("SELECT user_id, group_id FROM access_members"):
                memberships.setdefault(r["user_id"], []).append(r["group_id"])
            users = [{"id": 0, "username": "admin", "name": "Administrador", "enabled": True, "groups": [], "root": True, "last_login": None}]
            users += [{**dict(r), "enabled": bool(r["enabled"]), "groups": memberships.get(r["id"], []), "root": False}
                      for r in con.execute("SELECT id,username,name,enabled,last_login FROM access_users ORDER BY name")]
            groups = [{"id": r["id"], "name": r["name"], "permissions": json.loads(r["permissions"])}
                      for r in con.execute("SELECT * FROM access_groups ORDER BY name")]
        return jsonify(users=users, groups=groups, catalog=CATALOG)

    @app.post("/api/access/groups")
    @app.put("/api/access/groups/<int:ident>")
    def save_group(ident=None):
        manage(True)
        if ident == 0:
            abort(403)
        try:
            data = body()
            group_name = name(data.get("name"), "Nome do grupo")
            permissions = normalized_permissions(data.get("permissions"))
        except ValueError as exc:
            return failure(exc)
        with closing(db()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            if con.execute("SELECT 1 FROM access_groups WHERE name=? AND id!=?", (group_name, ident or 0)).fetchone():
                return jsonify(error="Já existe um grupo com esse nome."), 409
            if ident is None:
                ident = con.execute("INSERT INTO access_groups(name,permissions) VALUES(?,?)", (group_name, json.dumps(permissions))).lastrowid
            elif not con.execute("UPDATE access_groups SET name=?,permissions=? WHERE id=?", (group_name, json.dumps(permissions), ident)).rowcount:
                abort(404)
        return jsonify(id=ident)

    @app.delete("/api/access/groups/<int:ident>")
    def delete_group(ident):
        manage(True)
        if ident == 0:
            abort(403)
        with closing(db()) as con, con:
            if not con.execute("DELETE FROM access_groups WHERE id=?", (ident,)).rowcount:
                abort(404)
        return jsonify(ok=True)

    @app.post("/api/access/users")
    @app.put("/api/access/users/<int:ident>")
    def save_user(ident=None):
        manage(True)
        if ident == 0:
            abort(403)
        try:
            data = body()
            user_name = username(data.get("username"))
            if user_name == "admin":
                raise ValueError("Usuário reservado.")
            display_name = name(data.get("name"), "Nome")
            enabled = data.get("enabled")
            groups = data.get("groups")
            if type(enabled) is not bool or not isinstance(groups, list) or len(groups) > 200 or any(type(v) is not int or v <= 0 for v in groups):
                raise ValueError("Grupos ou situação inválidos.")
            groups = set(groups)
            supplied = data.get("password", "")
            if ident is None or supplied != "":
                valid_password(supplied)
                if not hashes.acquire(blocking=False):
                    return jsonify(error="Servidor ocupado. Tente novamente."), 429
                try:
                    password_hash = generate_password_hash(supplied)
                finally:
                    hashes.release()
            else:
                password_hash = None
        except ValueError as exc:
            return failure(exc)
        with closing(db()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            if not groups <= {r["id"] for r in con.execute("SELECT id FROM access_groups")}:
                return jsonify(error="Grupo inexistente."), 400
            if con.execute("SELECT 1 FROM access_users WHERE username=? AND id!=?", (user_name, ident or 0)).fetchone():
                return jsonify(error="Nome de usuário já cadastrado."), 409
            if ident is None:
                ident = con.execute("INSERT INTO access_users(username,name,password_hash,enabled) VALUES(?,?,?,?)",
                                    (user_name, display_name, password_hash, int(enabled))).lastrowid
            else:
                if not con.execute("""UPDATE access_users SET username=?,name=?,enabled=?,password_hash=COALESCE(?,password_hash),
                    auth_version=auth_version+CASE WHEN ? IS NOT NULL OR enabled!=? OR username!=? THEN 1 ELSE 0 END WHERE id=?""",
                    (user_name, display_name, int(enabled), password_hash, password_hash, int(enabled), user_name, ident)).rowcount:
                    abort(404)
            con.execute("DELETE FROM access_members WHERE user_id=?", (ident,))
            con.executemany("INSERT INTO access_members(user_id,group_id) VALUES(?,?)", [(ident, v) for v in groups])
        return jsonify(id=ident)

    @app.delete("/api/access/users/<int:ident>")
    def delete_user(ident):
        manage(True)
        if ident == 0:
            abort(403)
        with closing(db()) as con, con:
            if not con.execute("DELETE FROM access_users WHERE id=?", (ident,)).rowcount:
                abort(404)
        return jsonify(ok=True)

    @app.put("/api/access/password")
    def password_change():
        user = identity()
        if not user:
            abort(401)
        csrf()
        if user["root"]:
            return jsonify(error="Altere ADMIN_PASSWORD no servidor."), 403
        try:
            data = body()
            new = valid_password(data.get("password"))
            old = valid_password(data.get("current_password"))
        except ValueError as exc:
            return failure(exc)
        if not hashes.acquire(blocking=False):
            return jsonify(error="Servidor ocupado. Tente novamente."), 429
        try:
            with closing(db()) as con:
                row = con.execute("SELECT password_hash,auth_version FROM access_users WHERE id=? AND enabled=1", (user["id"],)).fetchone()
            if not row or not check_password_hash(row["password_hash"], old):
                return jsonify(error="Senha atual incorreta."), 403
            new_hash = generate_password_hash(new)
        finally:
            hashes.release()
        with closing(db()) as con, con:
            if not con.execute("UPDATE access_users SET password_hash=?,auth_version=auth_version+1 WHERE id=? AND auth_version=? AND enabled=1",
                               (new_hash, user["id"], row["auth_version"])).rowcount:
                abort(409)
        session["auth_version"] = row["auth_version"] + 1
        return jsonify(ok=True)

    return authorize, has
