import tempfile
import json
import sqlite3
from pathlib import Path
import unittest
from app import create_app, initial_state, PANEL_MONTHS

class AppTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.app = create_app(self.folder.name, "uma-senha-de-teste")
        self.client = self.app.test_client()
    def auth(self):
        csrf = self.client.get("/api/session").json["csrf"]
        response = self.client.post("/api/login", json={"username":"admin","password":"uma-senha-de-teste"}, headers={"X-CSRF-Token":csrf})
        self.assertEqual(response.status_code, 200)
        return {"X-CSRF-Token":response.json["csrf"]}
    def test_mapping(self):
        self.assertEqual([p for p,m in sorted(PANEL_MONTHS.items(), key=lambda item:item[1])], [4,8,9,6,5,10,7,12,3,2,11,13])
        for panel in range(1,14):
            self.assertEqual(self.client.get(f"/display/{panel}").status_code, 200)
        self.assertEqual(self.client.get("/display/14").status_code,404)
    def test_auth_and_csrf(self):
        self.assertEqual(self.client.put("/api/state",json={}).status_code,401)
        self.auth()
        self.assertEqual(self.client.put("/api/state",json={}).status_code,403)
    def test_publish_conflict_persistence(self):
        headers=self.auth()
        data=initial_state()
        data["months"][0]["installed"]=896
        data["months"][0]["cancelled"]=0
        body={"version":0,"data":data}
        self.assertEqual(self.client.put("/api/state",json=body,headers=headers).status_code,200)
        self.assertEqual(self.client.put("/api/state",json=body,headers=headers).status_code,409)
        state=create_app(self.folder.name,"uma-senha-de-teste").test_client().get("/api/state").json
        self.assertEqual(state["data"]["months"][0]["installed"],896)
        self.assertEqual(state["data"]["months"][0]["cancelled"],0)
        self.assertIsNone(state["data"]["months"][1]["installed"])
    def test_validation(self):
        headers=self.auth()
        data=initial_state()
        for bad in [-1, True, 1.5, "10"]:
            data["months"][0]["installed"]=bad
            self.assertEqual(self.client.put("/api/state",json={"version":0,"data":data},headers=headers).status_code,400)
        data=initial_state()
        data["compare"]=[2,2]
        self.assertEqual(self.client.put("/api/state",json={"version":0,"data":data},headers=headers).status_code,400)
    def test_login_requires_session_csrf(self):
        response = self.client.post("/api/login", json={"username":"admin","password":"uma-senha-de-teste"}, headers={"X-CSRF-Token":"!"})
        self.assertEqual(response.status_code,403)
    def test_restored_same_version_conflicts(self):
        headers = self.auth()
        original = self.client.get("/api/state").json
        data = original["data"]
        data["months"][0]["installed"] = 999
        with sqlite3.connect(Path(self.folder.name) / "state.sqlite3") as db:
            db.execute("UPDATE state SET payload=? WHERE id=1", (json.dumps(data),))
        response = self.client.put("/api/state", json={"version":original["version"], "revision":original["revision"], "data":initial_state()}, headers=headers)
        self.assertEqual(response.status_code,409)
        current = self.client.get("/api/state").json
        self.assertEqual(current["data"]["months"][0]["installed"],999)
        response = self.client.put("/api/state", json={"version":current["version"],"revision":current["revision"],"data":data}, headers=headers)
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json["revision"],self.client.get("/api/state").json["revision"])
    def test_invalid_unicode_and_multiline(self):
        headers = self.auth()
        for value in ["bad\ud800", "a\nb"]:
            data = initial_state()
            data["slogan"] = value
            self.assertEqual(self.client.put("/api/state",json={"version":0,"data":data},headers=headers).status_code,400)
        self.assertEqual(self.client.post("/api/login",json={"username":"admin","password":"bad\ud800"},headers=headers).status_code,401)
    def test_health(self):
        self.assertEqual(self.client.get("/healthz").json,{"ok":True})
    def test_password_required(self):
        with self.assertRaises(RuntimeError):
            create_app(self.folder.name,"troque-por-uma-senha-forte")

if __name__ == "__main__":
    unittest.main()
