import tempfile
import unittest
from unittest.mock import patch
from app import create_app, initial_state

class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.app = create_app(self.folder.name, "publication-test-password")
        self.client = self.app.test_client()
        csrf = self.client.get("/api/session").json["csrf"]
        login = self.client.post("/api/login", json={"username":"admin","password":"publication-test-password"}, headers={"X-CSRF-Token":csrf})
        self.headers = {"X-CSRF-Token":login.json["csrf"]}
        state = self.state()
        d = initial_state()
        d["months"][0]["installed"] = 896
        d["months"][1]["installed"] = 789
        result = self.client.put("/api/state", json={"version":state["version"],"revision":state["revision"],"data":d},headers=self.headers)
        self.assertEqual(result.status_code,200)

    def state(self):
        return self.client.get("/api/state").json

    def publish(self,p,visible,**values):
        return self.client.put(f"/api/panels/{p}",json={"revision":self.state()["revision"],"published":visible,**values},headers=self.headers)

    def test_independent_visibility_and_persistence(self):
        self.assertEqual(self.publish(4,False).status_code,200)
        self.assertEqual(self.publish(1,False).status_code,200)
        d = self.state()["data"]
        self.assertEqual(d["published"],{"1":False,"4":False})
        self.assertEqual(d["months"][0]["installed"],896)
        self.assertEqual(self.publish(8,True,month={"installed":800,"cancelled":20,"additional":None}).status_code,200)
        d = self.state()["data"]
        self.assertEqual(d["months"][0]["installed"],896)
        self.assertEqual(d["months"][1]["installed"],800)
        self.assertFalse(d["published"]["1"])
        self.assertFalse(d["published"]["4"])
        app = create_app(self.folder.name,"publication-test-password")
        self.assertEqual(app.test_client().get("/api/state").json["data"],d)
        settings = {k:d[k] for k in ("year","goal","compare","slogan","footer")}
        self.assertEqual(self.publish(1,True,settings=settings).status_code,200)
        self.assertFalse(self.state()["data"]["published"]["4"])

    def test_conflicts_and_legacy_update(self):
        old = self.state()
        self.assertEqual(self.publish(4,False).status_code,200)
        r = self.client.put("/api/panels/8",json={"revision":old["revision"],"published":False},headers=self.headers)
        self.assertEqual(r.status_code,409)
        s = self.state()
        d = s["data"]
        d.pop("published")
        r = self.client.put("/api/state",json={"version":s["version"],"revision":s["revision"],"data":d},headers=self.headers)
        self.assertEqual(r.status_code,200)
        self.assertFalse(self.state()["data"]["published"]["4"])
        self.assertEqual(self.client.put("/api/panels/8",json={"published":False}).status_code,403)
        self.assertEqual(self.publish(14,False).status_code,404)

    def test_ixc_preserves_hidden(self):
        self.assertEqual(self.publish(4,False).status_code,200)
        months = [{"installed":100,"cancelled":5,"additional":None} for _ in range(12)]
        with patch("ixc.config",return_value=("https://example.invalid","test:token")), patch("ixc.fetch_months",return_value=months):
            r = self.client.put("/api/ixc/settings",json={"mode":"ixc"},headers=self.headers)
            self.assertEqual(r.status_code,200)
            self.assertTrue(self.app.extensions["ixc_sync_once"]())
            self.assertFalse(self.state()["data"]["published"]["4"])
            self.assertEqual(self.state()["data"]["months"][0]["installed"],100)
            self.assertEqual(self.publish(4,True,month=months[0]).status_code,409)
            self.assertEqual(self.publish(4,True).status_code,200)
            self.assertEqual(self.publish(1,False).status_code,200)
            self.client.put("/api/ixc/settings",json={"mode":"manual"},headers=self.headers)
            self.assertFalse(self.state()["data"]["published"]["1"])
            self.assertEqual(self.state()["data"]["months"][0]["installed"],896)
