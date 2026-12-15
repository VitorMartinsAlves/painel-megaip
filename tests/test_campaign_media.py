import hashlib
import os
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from app import create_app
from campaign_media import inspect_pack

class MediaTests(unittest.TestCase):
    def test_catalog_and_immutable_download(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            media=root/"media";media.mkdir()
            tiles=[b"\xff\xd8"+bytes([i])*i+b"\xff\xd9" for i in range(1,14)]
            blob=b"MIP3"+struct.pack("<III",30,1,0)+b"".join(struct.pack("<I",len(t))+t for t in tiles)
            path=media/"christmas.mip";path.write_bytes(blob)
            digest=hashlib.sha256(blob).hexdigest()
            self.assertEqual(inspect_pack(path)["starts"],[0])
            with patch.dict(os.environ,{"CAMPAIGN_MEDIA_DIR":str(media)}):
                app=create_app(root/"data","media-test-password")
                client=app.test_client()
                self.assertEqual(client.get("/api/state").json["campaign_media"]["christmas"]["sha256"],digest)
                self.assertEqual(client.get("/api/campaign/media/"+digest).data,blob)
                self.assertEqual(client.get("/api/campaign/media/"+"0"*64).status_code,404)
                self.assertEqual(client.get("/api/campaign/media-preview/"+digest+"/0").status_code,404)
                for panel in range(1,14):
                    tile=client.get(f"/api/campaign/media-tile/{digest}/0/{panel}")
                    self.assertEqual(tile.status_code,200)
                    self.assertEqual(tile.mimetype,"image/jpeg")
                    self.assertEqual(tile.data,tiles[panel-1])
                for phase,panel in [(1,1),(0,0),(0,14)]:
                    self.assertEqual(client.get(f"/api/campaign/media-tile/{digest}/{phase}/{panel}").status_code,404)
            path.write_bytes(blob+b"x")
            with self.assertRaises(ValueError):inspect_pack(path)
