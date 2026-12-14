import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from app import create_app


class UpdateTests(unittest.TestCase):
    def test_binary_without_enrollment(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root) / "data"
            binary = Path(root) / "player.exe"
            content = b"MZtest-player"
            binary.write_bytes(content)
            with patch.dict(os.environ, {"PLAYER_BINARY": str(binary)}):
                app = create_app(folder, "update-test-password")
                client = app.test_client()
                digest = hashlib.sha256(content).hexdigest()
                response = client.get("/api/player/update")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json, {"protocol": 2, "sha256": digest, "size": len(content)})
                self.assertFalse((folder / "player-update.key").exists())
                self.assertEqual(client.get("/api/player/binary/" + digest).data, content)
                self.assertEqual(client.get("/api/player/binary/" + "0" * 64).status_code, 404)
                # Old key is ignored, even if invalid. No automatic deletion of user files.
                (folder / "player-update.key").write_text("legacy")
                binary.write_bytes(b"MZnew-version")
                app2 = create_app(folder, "update-test-password")
                self.assertEqual((folder / "player-update.key").read_text(), "legacy")
                self.assertNotEqual(app2.test_client().get("/api/player/update").json["sha256"], digest)

    def test_disabled_without_binary(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"PLAYER_BINARY": ""}):
            app = create_app(folder, "update-test-password")
            self.assertEqual(app.test_client().get("/api/player/update").status_code, 404)
            self.assertFalse((Path(folder) / "player-update.key").exists())

    def test_invalid_binary(self):
        with tempfile.TemporaryDirectory() as folder:
            binary = Path(folder) / "invalid.exe"
            binary.write_bytes(b"not an executable")
            with patch.dict(os.environ, {"PLAYER_BINARY": str(binary)}):
                app = create_app(folder, "update-test-password")
                self.assertEqual(app.test_client().get("/api/player/update").status_code, 404)
