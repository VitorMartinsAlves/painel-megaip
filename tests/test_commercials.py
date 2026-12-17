import tempfile
import unittest
from unittest.mock import patch
from app import create_app
from commercials import manifest

class CommercialTests(unittest.TestCase):
    def test_rotation(self):
        rows=[dict(id=str(i),title=str(i),status="ready",enabled=1,sha256="a"*64,size=20,duration=30) for i in range(2)]
        s=dict(enabled=True,interval_seconds=900,anchor=1000)
        self.assertIsNone(manifest(rows,s,999)["active"])
        self.assertEqual(manifest(rows,s,1000)["active"]["id"],"0")
        self.assertIsNone(manifest(rows,s,1030)["active"])
        self.assertEqual(manifest(rows,s,1900)["active"]["id"],"1")
        self.assertEqual(manifest(rows,s,1900)["next"]["id"],"0")
        self.assertEqual(manifest(rows,s,1050,1050,"1")["active"]["id"],"1")
        self.assertIsNone(manifest(rows,dict(s,enabled=False),1000)["active"])

    def test_api(self):
        with tempfile.TemporaryDirectory() as folder:
            app=create_app(folder,"test-commercial-password")
            c=app.test_client()
            self.assertEqual(c.get("/api/commercials").status_code,401)
            csrf=c.get("/api/session").json["csrf"]
            csrf=c.post("/api/login",json={"password":"test-commercial-password"},headers={"X-CSRF-Token":csrf}).json["csrf"]
            h={"X-CSRF-Token":csrf}
            self.assertFalse(c.get("/api/commercials").json["settings"]["enabled"])
            self.assertEqual(c.put("/api/commercials/settings",json={"enabled":True,"interval_seconds":900}).status_code,403)
            self.assertEqual(c.put("/api/commercials/settings",json={"enabled":True,"interval_seconds":120},headers=h).status_code,400)
            self.assertEqual(c.put("/api/commercials/settings",json={"enabled":True,"interval_seconds":900},headers=h).status_code,200)
            self.assertEqual(c.get("/api/state").json["campaign"]["kind"],"indicators")
            self.assertIsNone(c.get("/api/state").json["commercials"]["active"])
            self.assertEqual(c.post("/api/commercials/stop",headers=h).status_code,200)
            self.assertFalse(c.get("/api/commercials").json["settings"]["enabled"])
