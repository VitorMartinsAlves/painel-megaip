"""Distribute the Docker-built player on the configured intranet server."""
import hashlib
import io
import os
from pathlib import Path

from flask import abort, jsonify, send_file

MAX_BINARY = 4 * 1024 * 1024


def register_player_updates(app):
    binary = None
    digest = None
    configured = os.environ.get("PLAYER_BINARY")
    if configured:
        try:
            path = Path(configured)
            if not 0 < path.stat().st_size <= MAX_BINARY:
                raise ValueError("Invalid player size")
            binary = path.read_bytes()
            if not 0 < len(binary) <= MAX_BINARY or not binary.startswith(b"MZ"):
                raise ValueError("Invalid player binary")
            digest = hashlib.sha256(binary).hexdigest()
        except (OSError, ValueError):
            app.logger.error("Atualização do player indisponível; os indicadores continuam funcionando.")
            binary = digest = None

    # The fleet compares the same cached digest used by the automatic updater.
    app.config["PLAYER_BINARY_SHA256"] = digest

    @app.get("/api/player/update")
    def player_manifest():
        if binary is None:
            abort(404)
        return jsonify(protocol=2, sha256=digest, size=len(binary))

    @app.get("/api/player/binary/<sha>")
    def player_binary(sha):
        if binary is None or sha != digest:
            abort(404)
        return send_file(io.BytesIO(binary), mimetype="application/octet-stream",
                         as_attachment=True, download_name="MegaIP.Player.exe")
