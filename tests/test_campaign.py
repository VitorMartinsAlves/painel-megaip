import tempfile
import unittest
import time
from unittest.mock import patch
from campaigns import validate_scene, load_catalog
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
        self.client.put("/api/campaign",json={"kind":"indicators"},headers=self.headers)

    def test_independent_timed_campaign(self):
        before = self.client.get("/api/state").json
        start = int(time.time())
        r = self.client.put("/api/campaign", json={"kind":"christmas","duration_minutes":5},headers=self.headers)
        self.assertEqual(r.status_code,200)
        self.assertGreaterEqual(r.json["started_at"], start)
        self.assertLessEqual(r.json["started_at"], int(time.time()))
        self.assertEqual(r.json["ends_at"]-r.json["started_at"],300)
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

    def test_schedule_and_catalog(self):
        scene=self.client.get("/api/campaign/scenes/christmas").json
        self.assertEqual(scene["id"],"christmas")
        self.assertGreater(len(scene["scene"]["layers"]),50)
        self.assertTrue(validate_scene(scene["scene"]))
        start=1800000000
        settings={"enabled":True,"scene_id":"christmas","start_at":start,"end_at":start+1800,"interval_seconds":900,"duration_seconds":30}
        self.assertEqual(self.client.put("/api/campaign/schedule",json=settings,headers=self.headers).status_code,200)
        for offset,expected in [(-1,"indicators"),(0,"christmas"),(29,"christmas"),(30,"indicators"),(899,"indicators"),(900,"christmas"),(1800,"indicators")]:
            with patch("campaigns.clock",return_value=start+offset):
                data=self.client.get("/api/state").json["campaign"]
                self.assertEqual(data["kind"],expected)
                if expected=="christmas":
                    self.assertEqual(data["mode"],"scheduled")
                    self.assertEqual(data["scene"],scene["scene"])
        with patch("campaigns.clock",return_value=start+35):
            self.assertEqual(self.client.put("/api/campaign",json={"kind":"christmas","duration_minutes":1},headers=self.headers).json["mode"],"manual")
        with patch("campaigns.clock",return_value=start+100):
            self.assertEqual(self.client.get("/api/state").json["campaign"]["kind"],"indicators")
        restarted=create_app(self.folder.name,"campaign-test-password")
        with patch("campaigns.clock",return_value=start+900):
            self.assertEqual(restarted.test_client().get("/api/state").json["campaign"]["mode"],"scheduled")
            self.client.put("/api/campaign",json={"kind":"indicators"},headers=self.headers)
            self.assertEqual(self.client.get("/api/state").json["campaign"]["kind"],"indicators")
        self.assertFalse(self.client.get("/api/campaign/schedule").json["schedule"]["enabled"])
        self.assertEqual(self.client.put("/api/campaign/schedule",json={**settings,"duration_seconds":999},headers=self.headers).status_code,400)
        self.assertEqual(self.client.put("/api/campaign/schedule",json=settings).status_code,403)
        scene["scene"]["layers"][0]["color"]="bad"
        with self.assertRaises(ValueError):validate_scene(scene["scene"])
