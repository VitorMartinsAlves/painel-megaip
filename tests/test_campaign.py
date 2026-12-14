import tempfile
import unittest
from unittest.mock import patch
from app import create_app

class CampaignTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.app = create_app(self.folder.name, "campaign-test-password")
        self.client = self.app.test_client()
        csrf = self.client.get("/api/session").json["csrf"]
        login = self.client.post("/api/login", json={"password":"campaign-test-password"}, headers={"X-CSRF-Token":csrf})
        self.headers = {"X-CSRF-Token":login.json["csrf"]}

    def test_independent_timed_campaign(self):
        before = self.client.get("/api/state").json
        with patch("app.time.time", return_value=1700000000):
            r = self.client.put("/api/campaign", json={"kind":"christmas","duration_minutes":5},headers=self.headers)
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json["ends_at"],1700000300)
        state = self.client.get("/api/state").json
        self.assertEqual(state["campaign"],r.json)
        self.assertEqual(state["data"],before["data"])
        self.assertEqual(state["revision"],before["revision"])
        restarted = create_app(self.folder.name,"campaign-test-password")
        self.assertEqual(restarted.test_client().get("/api/state").json["campaign"],r.json)
        stop = self.client.put("/api/campaign",json={"kind":"indicators"},headers=self.headers)
        self.assertEqual(stop.status_code,200)
        self.assertEqual(stop.json,{"kind":"indicators","started_at":0,"ends_at":0})
        self.assertEqual(self.client.get("/api/state").json["data"],before["data"])

    def test_security_and_validation(self):
        anon=self.app.test_client()
        self.assertEqual(anon.get("/api/campaign").status_code,401)
        self.assertEqual(anon.put("/api/campaign",json={"kind":"christmas","duration_minutes":5}).status_code,401)
        self.assertEqual(self.client.put("/api/campaign",json={"kind":"christmas","duration_minutes":5}).status_code,403)
        for kind,duration in [("other",5),("christmas",0),("christmas",True),("christmas",120)]:
            r=self.client.put("/api/campaign",json={"kind":kind,"duration_minutes":duration},headers=self.headers)
            self.assertEqual(r.status_code,400)
        self.assertEqual(anon.get("/campaign-preview").status_code,200)
        self.assertEqual(anon.get("/api/state").json["campaign"]["kind"],"indicators")
