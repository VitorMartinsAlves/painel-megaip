import tempfile
import unittest
import sqlite3
from pathlib import Path
from app import create_app

ROOT_PASSWORD = "test-root-password"
USER_PASSWORD = "test-employee-password"


class AccessTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.app = create_app(self.folder.name, ROOT_PASSWORD)
        self.root = self.app.test_client()
        self.h = self.login(self.root, "admin", ROOT_PASSWORD)

    def login(self, client, name, password, expected=200):
        headers = {"X-CSRF-Token": client.get("/api/session").json["csrf"]}
        response = client.post("/api/login", json={"username": name, "password": password}, headers=headers)
        self.assertEqual(response.status_code, expected, response.get_data(as_text=True))
        return {"X-CSRF-Token": response.json["csrf"]} if expected == 200 else None

    def group(self, name, permissions):
        response = self.root.post("/api/access/groups", json={"name": name, "permissions": permissions}, headers=self.h)
        self.assertEqual(response.status_code, 200, response.get_data(as_text=True))
        return response.json["id"]

    def user(self, groups, name="rh.ana"):
        data = {"username": name, "name": "Ana RH", "enabled": True, "groups": groups, "password": USER_PASSWORD}
        response = self.root.post("/api/access/users", json=data, headers=self.h)
        self.assertEqual(response.status_code, 200, response.get_data(as_text=True))
        return response.json["id"], data

    def test_migration_and_public_compatibility(self):
        anonymous = self.app.test_client()
        csrf = anonymous.get("/api/session").json["csrf"]
        self.assertEqual(anonymous.post("/api/login", json={"password": ROOT_PASSWORD}, headers={"X-CSRF-Token": csrf}).status_code, 401)
        self.assertEqual(anonymous.get("/api/access").status_code, 401)
        self.assertEqual(anonymous.get("/api/admin/state").status_code, 401)
        self.assertEqual(anonymous.get("/api/state").status_code, 200)
        with anonymous.get("/display/0") as response:
            self.assertEqual(response.status_code, 200)
        self.assertTrue(self.root.get("/api/session").json["admin"])
        self.assertEqual(self.root.get("/api/access").json["users"][0]["username"], "admin")
        self.assertEqual(self.root.delete("/api/access/users/0", headers=self.h).status_code, 403)
        self.assertEqual(self.root.put("/api/access/users/0", json={}, headers=self.h).status_code, 403)
        self.assertEqual(self.root.post("/api/access/groups", json={"name":"x","permissions":[]}).status_code, 403)

    def test_rh_read_write_and_group_union(self):
        library = self.group("RH", ["media.write"])
        schedule = self.group("Publicação", ["schedule.read"])
        ident, _ = self.user([library, schedule])
        employee = self.app.test_client()
        headers = self.login(employee, "RH.ANA", USER_PASSWORD)
        session = employee.get("/api/session").json
        self.assertTrue(session["authenticated"])
        self.assertFalse(session["admin"])
        self.assertEqual(set(session["permissions"]), {"media.write", "media.read", "schedule.read"})
        self.assertEqual(employee.get("/api/commercials").status_code, 200)
        self.assertEqual(employee.get("/api/fleet").status_code, 200)
        self.assertEqual(set(employee.get("/api/admin/state").json), {"commercials"})
        for method, url in [
            ("GET", "/api/access"), ("POST", "/api/access/groups"), ("PUT", "/api/access/users/"+str(ident)),
            ("GET", "/api/ixc/settings"), ("PUT", "/api/ixc/settings"), ("POST", "/api/ixc/test"),
            ("POST", "/api/ixc/sync"), ("GET", "/api/player/diagnostics"), ("GET", "/api/player/events"),
            ("GET", "/api/backup/export"), ("GET", "/api/backup/recovery"), ("GET", "/api/backup/csv"),
            ("GET", "/api/backup/status"), ("POST", "/api/backup/import"), ("POST", "/api/backup/preview"),
            ("PUT", "/api/state"), ("PUT", "/api/panels/1"), ("PUT", "/api/fleet/devices/x"),
            ("PUT", "/api/fleet/rules"), ("DELETE", "/api/fleet/rules"),
            ("PUT", "/api/commercials/settings"), ("POST", "/api/commercials/play"), ("POST", "/api/commercials/stop"),
            ("DELETE", "/api/commercials/x")
        ]:
            self.assertEqual(employee.open(url, method=method, json={}, headers=headers).status_code, 403, (method,url))
        self.assertEqual(employee.put("/api/commercials/x", json={"title":"novo","enabled":True}, headers=headers).status_code, 403)
        self.assertEqual(employee.put("/api/commercials/x", json={"title":"novo"}, headers=headers).status_code, 404)
        self.assertEqual(employee.put("/api/commercials/x", json={"title":"novo"}).status_code, 403)
        with sqlite3.connect(Path(self.folder.name)/"state.sqlite3") as con:
            stored = con.execute("SELECT password_hash FROM access_users WHERE id=?", (ident,)).fetchone()[0]
            self.assertTrue(stored.startswith("scrypt:"))
            self.assertNotIn(USER_PASSWORD, stored)
        self.assertNotIn("password", self.root.get("/api/access").get_data(as_text=True))

    def test_permission_changes_apply_to_existing_session_and_disabling_revokes(self):
        group = self.group("Operação", ["indicators.write"])
        ident, data = self.user([group])
        employee = self.app.test_client()
        headers = self.login(employee, "rh.ana", USER_PASSWORD)
        self.assertEqual(employee.get("/api/admin/state").status_code, 200)
        self.assertEqual(set(employee.get("/api/ixc/settings").json), {"mode"})
        self.assertEqual(employee.put("/api/state", json={}, headers=headers).status_code, 400)
        self.assertEqual(self.root.put(f"/api/access/groups/{group}", json={"name":"Operação","permissions":["indicators.read"]}, headers=self.h).status_code, 200)
        self.assertEqual(employee.put("/api/state", json={}, headers=headers).status_code, 403)
        self.assertEqual(self.root.delete(f"/api/access/groups/{group}", headers=self.h).status_code, 200)
        self.assertEqual(employee.get("/api/admin/state").status_code, 403)
        self.assertEqual(employee.get("/api/session").json["permissions"], [])
        data.update(groups=[], enabled=False, password="")
        self.assertEqual(self.root.put(f"/api/access/users/{ident}", json=data, headers=self.h).status_code, 200)
        self.assertEqual(employee.get("/api/access").status_code, 401)
        self.login(self.app.test_client(), "rh.ana", USER_PASSWORD, 401)
        data["enabled"] = True
        self.assertEqual(self.root.put(f"/api/access/users/{ident}", json=data, headers=self.h).status_code, 200)
        self.assertFalse(employee.get("/api/session").json["authenticated"])

    def test_password_reset_self_change_and_persistence(self):
        group = self.group("TI", ["diagnostics.read"])
        ident, data = self.user([group])
        employee = self.app.test_client()
        headers = self.login(employee, "rh.ana", USER_PASSWORD)
        other = self.app.test_client()
        self.login(other, "rh.ana", USER_PASSWORD)
        self.assertEqual(employee.put("/api/access/password", json={"current_password":"invalid-password","password":"new-password-123"}, headers=headers).status_code, 403)
        self.assertEqual(employee.put("/api/access/password", json={"current_password":USER_PASSWORD,"password":"new-password-123"}, headers=headers).status_code, 200)
        self.assertTrue(employee.get("/api/session").json["authenticated"])
        self.assertFalse(other.get("/api/session").json["authenticated"])
        data["password"] = "reset-password-123"
        self.assertEqual(self.root.put(f"/api/access/users/{ident}", json=data, headers=self.h).status_code, 200)
        self.assertFalse(employee.get("/api/session").json["authenticated"])
        restarted = create_app(self.folder.name, ROOT_PASSWORD).test_client()
        self.login(restarted, "rh.ana", "reset-password-123")
        self.assertEqual(restarted.get("/api/session").json["permissions"], ["diagnostics.read"])

    def test_input_validation_and_manager_boundaries(self):
        group = self.group("Administração", ["access.manage"])
        ident, data = self.user([group])
        manager = self.app.test_client()
        headers = self.login(manager, "rh.ana", USER_PASSWORD)
        self.assertEqual(manager.get("/api/access").status_code, 200)
        self.assertEqual(manager.delete("/api/access/users/0", headers=headers).status_code, 403)
        self.assertEqual(manager.post("/api/access/groups", json={"name":"inválido","permissions":["root"]}, headers=headers).status_code, 400)
        self.assertEqual(manager.post("/api/access/users", json={**data,"username":"ADMIN"}, headers=headers).status_code, 400)
        self.assertEqual(manager.post("/api/access/users", json={**data,"username":"RH.ANA"}, headers=headers).status_code, 409)
        self.assertEqual(manager.post("/api/access/users", json={**data,"username":"rh.bia","groups":[99999]}, headers=headers).status_code, 400)
        self.assertEqual(manager.post("/api/access/users", json={**data,"username":"rh.bia","password":"123"}, headers=headers).status_code, 400)
        self.assertEqual(self.root.delete(f"/api/access/users/{ident}", headers=self.h).status_code, 200)
        self.assertFalse(manager.get("/api/session").json["authenticated"])


if __name__ == "__main__":
    unittest.main()
