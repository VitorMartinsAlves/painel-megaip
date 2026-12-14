"""Serve a Docker-built Windows player with challenge-authenticated updates.

The private enrollment key stays in the persistent data volume and is copied
to the Windows player once through a trusted administrative channel.
"""
import hashlib
import hmac
import io
import os
import re
import secrets
from pathlib import Path

from flask import abort, jsonify, request, send_file

HEX64 = re.compile(r"[0-9a-f]{64}")
NONCE = re.compile(r"[0-9a-f]{32}")
MAX_BINARY = 4 * 1024 * 1024


def load_key(folder):
    path = Path(folder) / "player-update.key"
    if not path.exists():
        # Use an exclusive creation, never replace an enrolled key.
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            pass
        else:
            with os.fdopen(fd, "w", encoding="ascii") as f:
                f.write(secrets.token_hex(32) + "\n")
                f.flush()
                os.fsync(f.fileno())
    value = path.read_text(encoding="ascii").strip()
    if not HEX64.fullmatch(value):
        raise ValueError("Invalid player update key")
    return bytes.fromhex(value)


def signature(key, nonce, digest, size):
    message = f"megaip-player-v1\n{nonce}\n{digest}\n{size}".encode("ascii")
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def register_player_updates(app, folder):
    binary = None
    key = None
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
            key = load_key(folder)
            digest = hashlib.sha256(binary).hexdigest()
        except (OSError, ValueError, UnicodeError):
            app.logger.error("Atualização do player indisponível; os indicadores continuam funcionando.")
            binary = key = digest = None

    @app.get("/api/player/update")
    def player_manifest():
        if key is None:
            abort(404)
        nonce = request.args.get("nonce", "")
        if not NONCE.fullmatch(nonce):
            abort(400)
        return jsonify(nonce=nonce, sha256=digest, size=len(binary),
                       signature=signature(key, nonce, digest, len(binary)))

    @app.get("/api/player/binary/<sha>")
    def player_binary(sha):
        if key is None or sha != digest:
            abort(404)
        return send_file(io.BytesIO(binary), mimetype="application/octet-stream",
                         as_attachment=True, download_name="MegaIP.Player.exe")
