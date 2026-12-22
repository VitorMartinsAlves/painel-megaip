"""Optional, read-only IXC contract counter and single-process sync worker."""
import base64
import calendar
import json
import os
import threading
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler

from flask import jsonify, request

BRAZIL = timezone(timedelta(hours=-3))
MAX_RESPONSE = 1024 * 1024


class IXCError(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def config():
    url = os.environ.get("IXC_URL", "").strip().rstrip("/")
    token = os.environ.get("IXC_TOKEN", "").strip()
    try:
        parsed = urlsplit(url)
        valid = (parsed.scheme == "https" and parsed.hostname and not parsed.username
                 and not parsed.password and not parsed.query and not parsed.fragment
                 and parsed.path in ("", "/webservice/v1"))
        _ = parsed.port
    except ValueError:
        valid = False
    if not valid or not token or ":" not in token or any(ch.isspace() for ch in token):
        raise IXCError("Configure IXC_URL (HTTPS) e IXC_TOKEN (id:hash) no servidor.")
    if not url.endswith("/webservice/v1"):
        url += "/webservice/v1"
    return url, token


def today():
    return datetime.now(BRAZIL).date()


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def count_month(url, token, field, first, last):
    if field not in ("data_ativacao", "data_cancelamento"):
        raise IXCError("Campo de contagem inválido.")
    # IXC accepts a JSON body with GET + ixcsoft: listar. rp=1 avoids bulk PII.
    body = {"qtype": "cliente_contrato.id", "query": "0", "oper": ">",
            "page": "1", "rp": "1", "sortname": "cliente_contrato.id", "sortorder": "asc",
            "grid_param": json.dumps([{"TB": "cliente_contrato." + field, "OP": "BE",
                                       "P": first.isoformat(), "P2": last.isoformat()}])}
    auth = base64.b64encode(token.encode("utf-8")).decode("ascii")
    req = Request(url + "/cliente_contrato", data=json.dumps(body).encode("utf-8"),
                  headers={"Authorization": "Basic " + auth, "ixcsoft": "listar",
                           "Content-Type": "application/json", "Accept": "application/json",
                           "Connection": "close"}, method="GET")
    try:
        # No redirects or proxy inheritance: never forward IXC credentials elsewhere.
        with build_opener(ProxyHandler({}), NoRedirect()).open(req, timeout=8) as response:
            raw = response.read(MAX_RESPONSE + 1)
        if len(raw) > MAX_RESPONSE:
            raise IXCError("Resposta IXC excedeu o limite.")
        data = json.loads(raw)
    except HTTPError as exc:
        code = exc.code
        exc.close()
        raise IXCError(f"IXC retornou HTTP {code}.") from None
    except (URLError, TimeoutError, OSError):
        raise IXCError("Falha de conexão ou timeout do IXC.") from None
    except (ValueError, UnicodeError):
        raise IXCError("IXC retornou JSON inválido.") from None
    if not isinstance(data, dict) or data.get("type") == "error":
        raise IXCError("IXC retornou uma resposta incompatível.")
    raw_total = data.get("total")
    if type(raw_total) is int:
        total = raw_total
    elif isinstance(raw_total, str) and raw_total.isascii() and raw_total.isdigit() and len(raw_total) <= 9:
        total = int(raw_total)
    else:
        raise IXCError("IXC não retornou um total válido.")
    rows = data.get("registros", [])
    if not 0 <= total <= 100000000 or not isinstance(rows, list) or len(rows) != min(total, 1):
        raise IXCError("Paginação IXC incompatível com rp=1.")
    if total:
        try:
            record_date = date.fromisoformat(rows[0][field][:10])
            if not first <= record_date <= last:
                raise ValueError()
        except (ValueError, TypeError, KeyError, IndexError):
            raise IXCError("IXC não confirmou o filtro de datas.") from None
    return total


def fetch_months(url, token, year, now=None):
    now = now or today()
    if year > now.year:
        raise IXCError("Selecione um ano não futuro no modo manual.")
    months = []
    for month in range(1, 13):
        first = date(year, month, 1)
        if first > now:
            months.append(dict(installed=None, cancelled=None, additional=None))
            continue
        last = min(date(year, month, calendar.monthrange(year, month)[1]), now)
        months.append(dict(installed=count_month(url, token, "data_ativacao", first, last),
                           cancelled=count_month(url, token, "data_cancelamento", first, last),
                           additional=None))
    return months


def register_ixc(app, db, authorized, csrf, snapshot, start_worker=False):
    with closing(db()) as con, con:
        con.execute("""CREATE TABLE IF NOT EXISTS ixc_settings (
            id INTEGER PRIMARY KEY CHECK(id=1), mode TEXT NOT NULL DEFAULT 'manual',
            generation INTEGER NOT NULL DEFAULT 0, manual_months TEXT,
            last_attempt TEXT, last_success TEXT, last_error TEXT)""")
        con.execute("INSERT OR IGNORE INTO ixc_settings (id) VALUES (1)")
    try:
        minutes = max(5, min(1440, int(os.environ.get("IXC_SYNC_MINUTES", "15"))))
    except ValueError:
        minutes = 15
    work = threading.Lock()
    wake = threading.Event()

    def settings(con):
        return con.execute("SELECT * FROM ixc_settings WHERE id=1").fetchone()

    def status():
        with closing(db()) as con:
            row = settings(con)
        try:
            config()
            configured = True
        except IXCError:
            configured = False
        return {key: row[key] for key in ("mode", "last_attempt", "last_success", "last_error")} | {
            "configured": configured, "interval_minutes": minutes, "running": work.locked()}

    def sync_once():
        if not work.acquire(blocking=False):
            return False
        try:
            with closing(db()) as con, con:
                con.execute("BEGIN IMMEDIATE")
                opts = settings(con)
                if opts["mode"] != "ixc":
                    return False
                current = snapshot(con.execute("SELECT * FROM state WHERE id=1").fetchone())
                generation = opts["generation"]
                con.execute("UPDATE ixc_settings SET last_attempt=?,last_error=NULL WHERE id=1", (timestamp(),))
            try:
                url, token = config()
                months = fetch_months(url, token, current["data"]["year"])
            except Exception as exc:
                message = str(exc) if isinstance(exc, IXCError) else "Erro inesperado na sincronização IXC."
                with closing(db()) as con, con:
                    con.execute("UPDATE ixc_settings SET last_error=? WHERE id=1 AND generation=? AND mode='ixc'",
                                (message, generation))
                return False
            with closing(db()) as con, con:
                con.execute("BEGIN IMMEDIATE")
                opts = settings(con)
                latest = snapshot(con.execute("SELECT * FROM state WHERE id=1").fetchone())
                if opts["mode"] != "ixc" or opts["generation"] != generation:
                    return False
                if latest["revision"] != current["revision"]:
                    con.execute("UPDATE ixc_settings SET last_error=? WHERE id=1",
                                ("Publicação alterada durante a coleta; tente novamente.",))
                    return False
                if latest["data"]["months"] != months:
                    latest["data"]["months"] = months
                    con.execute("UPDATE state SET version=version+1,payload=?,updated=? WHERE id=1",
                                (json.dumps(latest["data"], ensure_ascii=False), timestamp()))
                con.execute("UPDATE ixc_settings SET last_success=?,last_error=NULL WHERE id=1", (timestamp(),))
            return True
        finally:
            work.release()

    @app.get("/api/ixc/settings")
    def ixc_settings():
        authorized("integration.read", "indicators.read")
        return jsonify(status() if app.config["ACCESS_HAS"]("integration.read") else {"mode": status()["mode"]})

    @app.put("/api/ixc/settings")
    def ixc_mode():
        authorized("integration.write")
        csrf()
        body = request.get_json(silent=True)
        mode = body.get("mode") if isinstance(body, dict) else None
        if mode not in ("manual", "ixc"):
            return jsonify(error="Modo inválido."), 400
        if mode == "ixc":
            try:
                config()
            except IXCError as exc:
                return jsonify(error=str(exc)), 400
        with closing(db()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            opts = settings(con)
            if opts["mode"] != mode:
                current = snapshot(con.execute("SELECT * FROM state WHERE id=1").fetchone())
                data = current["data"]
                if mode == "ixc":
                    if data["year"] > today().year:
                        return jsonify(error="Selecione um ano não futuro no modo manual."), 400
                    manual = json.dumps(data["months"])
                else:
                    manual = None
                    if opts["manual_months"] is not None:
                        data["months"] = json.loads(opts["manual_months"])
                con.execute("""UPDATE ixc_settings SET mode=?,generation=generation+1,manual_months=?,
                            last_attempt=NULL,last_success=NULL,last_error=NULL WHERE id=1""", (mode, manual))
                # Invalidates old editors even if the displayed values remain the same.
                con.execute("UPDATE state SET version=version+1,payload=?,updated=? WHERE id=1",
                            (json.dumps(data, ensure_ascii=False), timestamp()))
        wake.set()
        return jsonify(status())

    @app.post("/api/ixc/test")
    def ixc_test():
        authorized("integration.write")
        csrf()
        if not work.acquire(blocking=False):
            return jsonify(error="Já existe uma consulta em andamento."), 409
        try:
            url, token = config()
            now = today()
            count_month(url, token, "data_ativacao", now.replace(day=1), now)
            return jsonify(ok=True)
        except IXCError as exc:
            return jsonify(error=str(exc)), 502
        finally:
            work.release()

    @app.post("/api/ixc/sync")
    def ixc_sync():
        authorized("integration.write")
        csrf()
        if status()["mode"] != "ixc":
            return jsonify(error="Ative a integração IXC primeiro."), 409
        if not start_worker:
            return jsonify(error="Worker IXC não está disponível."), 503
        if work.locked():
            return jsonify(error="Já existe uma consulta em andamento."), 409
        wake.set()
        return jsonify(ok=True), 202

    def run():
        while True:
            wake.clear()
            try:
                sync_once()
            except Exception:
                # No upstream payloads, URLs, tokens or PII in logs.
                app.logger.error("Falha interna no worker IXC.")
            wake.wait(minutes * 60)

    app.extensions["ixc_sync_once"] = sync_once
    app.extensions["ixc_wake"] = wake.set
    if start_worker:
        threading.Thread(target=run, name="ixc-sync", daemon=True).start()
