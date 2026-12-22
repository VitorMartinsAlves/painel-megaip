"""Portable backups and strictly validated monthly CSV import/export."""
import csv
import hashlib
import io
import json
from contextlib import closing
from datetime import datetime, timezone

from flask import abort, jsonify, request, send_file

FORMAT = "megaip-backup"
MAX_FILE = 16384
MONTH_FIELDS = ("installed", "cancelled", "additional")
DATA_FIELDS = {"year", "goal", "compare", "slogan", "footer", "months"}
CSV_HEADER = ["ano", "mes", "instalacoes", "cancelamentos", "cancelamentos_adicionais"]


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def download(content, filename, mime):
    return send_file(io.BytesIO(content), mimetype=mime, as_attachment=True, download_name=filename)


def pack_backup(data, options):
    return {"format": FORMAT, "schema_version": 1, "exported_at": timestamp(),
            "data": data, "source": {"mode": options["mode"],
            "manual_months": json.loads(options["manual_months"]) if options["manual_months"] is not None else None}}


def json_download(backup, prefix="megaip-backup"):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return download(json.dumps(backup, ensure_ascii=False, indent=2).encode("utf-8"),
                    f"{prefix}-{stamp}.json", "application/json")


def month_values(months, number):
    if not isinstance(months, list) or len(months) != 12:
        raise ValueError("Informe exatamente os 12 meses.")
    if any(not isinstance(m, dict) or set(m) != set(MONTH_FIELDS) for m in months):
        raise ValueError("Todos os campos mensais são obrigatórios; use null para indisponível.")
    return [{k: number(m[k]) for k in MONTH_FIELDS} for m in months]


def parse_backup(raw, clean_state, number):
    obj = json.loads(raw)
    if not isinstance(obj, dict) or obj.get("format") != FORMAT or type(obj.get("schema_version")) is not int or obj["schema_version"] != 1:
        raise ValueError("Formato ou versão de backup incompatível.")
    data = obj.get("data")
    if not isinstance(data, dict) or not DATA_FIELDS <= set(data) or set(data) - DATA_FIELDS - {"published"}:
        raise ValueError("Backup incompleto ou inválido.")
    month_values(data["months"], number)
    normalized = clean_state(data)
    visibility = data.get("published", {})
    if not isinstance(visibility, dict) or any(k not in {str(i) for i in range(1, 14)} or type(v) is not bool for k, v in visibility.items()):
        raise ValueError("Visibilidade dos painéis inválida.")
    if "published" in data:
        normalized["published"] = visibility
    source = obj.get("source")
    if not isinstance(source, dict) or source.get("mode") not in ("manual", "ixc"):
        raise ValueError("Fonte de dados inválida.")
    manual = source.get("manual_months")
    if source["mode"] == "ixc":
        manual = month_values(manual, number)
    elif manual is not None:
        raise ValueError("Backup manual incompatível.")
    return normalized, source["mode"], manual


def parse_csv(raw, number):
    delimiter = ";" if ";" in raw.splitlines()[0] else ","
    reader = csv.reader(io.StringIO(raw, newline=""), delimiter=delimiter, strict=True)
    if next(reader, None) != CSV_HEADER:
        raise ValueError("Cabeçalho CSV inválido. Use o modelo exportado pelo sistema.")
    months = {}
    year = None
    def integer(value, low=0, high=100000000, nullable=True):
        value = value.strip()
        if not value and nullable:
            return None
        if not value.isascii() or not value.isdigit() or len(value) > 9:
            raise ValueError("CSV: informe números inteiros sem separadores ou deixe em branco.")
        return number(int(value), low, high, nullable)
    for row in reader:
        if not row:
            continue
        if len(row) != len(CSV_HEADER):
            raise ValueError("CSV: quantidade de colunas inválida.")
        y = integer(row[0], 2000, 2100, False)
        m = integer(row[1], 1, 12, False)
        if year is not None and year != y or m in months:
            raise ValueError("CSV: ano deve ser único e os meses não podem se repetir.")
        year = y
        months[m] = {k: integer(v) for k, v in zip(MONTH_FIELDS, row[2:])}
    if set(months) != set(range(1, 13)):
        raise ValueError("CSV: informe os 12 meses (1 a 12), inclusive os vazios.")
    return year, [months[i] for i in range(1, 13)]


def register_backups(app, db, authorized, csrf, snapshot, clean_state, number):
    with closing(db()) as con, con:
        con.execute("CREATE TABLE IF NOT EXISTS import_recovery (id INTEGER PRIMARY KEY CHECK(id=1), backup TEXT NOT NULL)")

    def current(con):
        return snapshot(con.execute("SELECT * FROM state WHERE id=1").fetchone())

    def options(con):
        return con.execute("SELECT mode,manual_months FROM ixc_settings WHERE id=1").fetchone()

    @app.get("/api/backup/export")
    def export_backup():
        authorized("backup.read")
        with closing(db()) as con, con:
            con.execute("BEGIN")
            backup = pack_backup(current(con)["data"], options(con))
        return json_download(backup)

    @app.get("/api/backup/recovery")
    def recovery():
        authorized("backup.read")
        with closing(db()) as con:
            row = con.execute("SELECT backup FROM import_recovery WHERE id=1").fetchone()
        if row is None:
            abort(404)
        return json_download(json.loads(row["backup"]), "megaip-antes-importacao")

    @app.get("/api/backup/csv")
    def export_csv():
        authorized("backup.read")
        with closing(db()) as con:
            data = current(con)["data"]
        output = io.StringIO(newline="")
        writer = csv.writer(output, delimiter=";", lineterminator="\r\n")
        writer.writerow(CSV_HEADER)
        for i, month in enumerate(data["months"], 1):
            writer.writerow([data["year"], i, *(month[k] for k in MONTH_FIELDS)])
        return download(output.getvalue().encode("utf-8-sig"), f"megaip-indicadores-{data['year']}.csv", "text/csv")

    @app.get("/api/backup/status")
    def backup_status():
        authorized("backup.read")
        with closing(db()) as con:
            row = con.execute("SELECT backup FROM import_recovery WHERE id=1").fetchone()
        return jsonify(recovery_available=row is not None,
                       recovery_at=json.loads(row["backup"])["exported_at"] if row else None)

    def prepare(body, state, opts):
        if not isinstance(body, dict) or body.get("format") not in ("json", "csv"):
            raise ValueError("Selecione JSON ou CSV.")
        raw = body.get("content")
        if not isinstance(raw, str) or not raw.strip() or len(raw.encode("utf-8")) > MAX_FILE:
            raise ValueError("Arquivo vazio ou acima de 16 KB.")
        raw = raw.lstrip("\ufeff")
        if body["format"] == "csv":
            if opts["mode"] != "manual":
                raise ValueError("CSV disponível para importação no modo manual. Altere a fonte antes de importar.")
            year, months = parse_csv(raw, number)
            data = {**state["data"], "year": year, "months": months}
            mode, manual, source_mode = "manual", None, "manual"
        else:
            data, source_mode, original_manual = parse_backup(raw, clean_state, number)
            mode, manual = "manual", None
            if body.get("restore_ixc") is True and source_mode == "ixc":
                from ixc import config, today, IXCError
                try:
                    config()
                except IXCError:
                    raise ValueError("Configure o IXC neste servidor antes de restaurar o modo automático.") from None
                if data["year"] > today().year:
                    raise ValueError("Ano futuro incompatível com o IXC.")
                mode, manual = "ixc", original_manual
            elif body.get("use_manual_snapshot") is True and source_mode == "ixc":
                data["months"] = original_manual
        return data, mode, manual, source_mode

    def fingerprint(data, mode, manual, revision):
        payload = json.dumps([data, mode, manual, revision], ensure_ascii=True, sort_keys=True)
        return hashlib.sha256(payload.encode("ascii")).hexdigest()

    @app.post("/api/backup/preview")
    def preview():
        authorized("backup.write")
        csrf()
        body = request.get_json(silent=True)
        try:
            with closing(db()) as con, con:
                con.execute("BEGIN")
                state, opts = current(con), options(con)
                data, mode, manual, source_mode = prepare(body, state, opts)
            return jsonify(data=data, mode=mode, source_mode=source_mode, current_mode=opts["mode"],
                           revision=state["revision"], fingerprint=fingerprint(data, mode, manual, state["revision"]))
        except (ValueError, csv.Error, UnicodeError, RecursionError, IndexError) as exc:
            return jsonify(error=str(exc) if isinstance(exc, ValueError) and not isinstance(exc, (json.JSONDecodeError, UnicodeError)) else "Arquivo inválido."), 400

    @app.post("/api/backup/import")
    def restore():
        authorized("backup.write")
        csrf()
        body = request.get_json(silent=True)
        try:
            with closing(db()) as con, con:
                con.execute("BEGIN IMMEDIATE")
                state, opts = current(con), options(con)
                if not isinstance(body, dict) or body.get("revision") != state["revision"]:
                    return jsonify(error="Dados alterados. Valide o arquivo novamente."), 409
                data, mode, manual, _ = prepare(body, state, opts)
                if body.get("fingerprint") != fingerprint(data, mode, manual, state["revision"]):
                    return jsonify(error="Arquivo ou opções alterados. Valide novamente."), 409
                backup = pack_backup(state["data"], opts)
                con.execute("INSERT OR REPLACE INTO import_recovery VALUES (1, ?)", (json.dumps(backup, ensure_ascii=False),))
                # Invalidate any in-flight IXC sync before replacing the dataset.
                con.execute("""UPDATE ixc_settings SET mode=?,generation=generation+1,manual_months=?,
                    last_attempt=NULL,last_success=NULL,last_error=NULL WHERE id=1""",
                    (mode, json.dumps(manual) if manual is not None else None))
                con.execute("UPDATE state SET version=version+1,payload=?,updated=? WHERE id=1",
                            (json.dumps(data, ensure_ascii=False), timestamp()))
                result = current(con)
            if mode == "ixc":
                app.extensions["ixc_wake"]()
            return jsonify(**result, mode=mode)
        except (ValueError, csv.Error, UnicodeError, RecursionError, IndexError) as exc:
            return jsonify(error=str(exc) if isinstance(exc, ValueError) and not isinstance(exc, (json.JSONDecodeError, UnicodeError)) else "Arquivo inválido."), 400
