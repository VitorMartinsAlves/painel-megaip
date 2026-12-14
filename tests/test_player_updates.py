import hashlib
import hmac
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from app import create_app


class UpdateTests(unittest.TestCase):
    def test_signed_binary_and_persistent_key(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root) / "data"
            binary = Path(root) / "player.exe"
            content = b"MZ" + b"test-player"
            binary.write_bytes(content)
            with patch.dict(os.environ, {"PLAYER_BINARY": str(binary)}):
                app = create_app(folder, "update-test-password")
                client = app.test_client()
                nonce = "ab" * 16
                self.assertEqual(client.get("/api/player/update").status_code, 400)
                manifest = client.get("/api/player/update?nonce=" + nonce).json
                key_text = (folder / "player-update.key").read_text().strip()
                key = bytes.fromhex(key_text)
                digest = hashlib.sha256(content).hexdigest()
                message = f"megaip-player-v1\n{nonce}\n{digest}\n{len(content)}".encode("ascii")
                self.assertEqual(manifest["signature"], hmac.new(key, message, hashlib.sha256).hexdigest())
                self.assertEqual(manifest["sha256"], digest)
                self.assertEqual(manifest["size"], len(content))
                self.assertNotIn(key_text, str(manifest))
                self.assertEqual(client.get("/api/player/binary/" + digest).data, content)
                self.assertEqual(client.get("/api/player/binary/" + "0" * 64).status_code, 404)
                other_nonce = "cd" * 16
                other = client.get("/api/player/update?nonce=" + other_nonce).json
                self.assertNotEqual(other["signature"], manifest["signature"])
                binary.write_bytes(b"MZnew-version")
                app2 = create_app(folder, "update-test-password")
                self.assertEqual((folder / "player-update.key").read_text().strip(), key_text)
                self.assertNotEqual(app2.test_client().get("/api/player/update?nonce=" + nonce).json["sha256"], digest)

    def test_disabled_without_binary(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"PLAYER_BINARY": ""}):
            app = create_app(folder, "update-test-password")
            self.assertEqual(app.test_client().get("/api/player/update?nonce=" + "a" * 32).status_code, 404)
            self.assertFalse((Path(folder) / "player-update.key").exists())
