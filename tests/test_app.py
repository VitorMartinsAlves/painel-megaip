import tempfile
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
        response = self.client.post("/api/login", json={"password":"uma-senha-de-teste"}, headers={"X-CSRF-Token":csrf})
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
        response = self.client.post("/api/login", json={"password":"uma-senha-de-teste"}, headers={"X-CSRF-Token":"!"})
        self.assertEqual(response.status_code,403)
    def test_health(self):
        self.assertEqual(self.client.get("/healthz").json,{"ok":True})
    def test_password_required(self):
        with self.assertRaises(RuntimeError):
            create_app(self.folder.name,"troque-por-uma-senha-forte")

if __name__ == "__main__":
    unittest.main()
