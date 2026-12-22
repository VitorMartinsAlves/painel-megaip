import json
import os
import tempfile
import unittest
from datetime import date
from unittest.mock import patch

from app import create_app, initial_state
from ixc import IXCError, count_month, fetch_months


class IXCTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        env = patch.dict(os.environ, {"IXC_URL": "https://ixc.example", "IXC_TOKEN": "1:fake"})
        env.start()
        self.addCleanup(env.stop)
        self.app = create_app(self.folder.name, "uma-senha-de-teste")
        self.client = self.app.test_client()
        csrf = self.client.get("/api/session").json["csrf"]
        result = self.client.post("/api/login", json={"username":"admin","password": "uma-senha-de-teste"},
                                  headers={"X-CSRF-Token": csrf})
        self.headers = {"X-CSRF-Token": result.json["csrf"]}

    def mode(self, mode):
        return self.client.put("/api/ixc/settings", json={"mode": mode}, headers=self.headers)

    def publish(self, state):
        return self.client.put("/api/state", json=state, headers=self.headers)

    def test_manual_default_and_credentials_private(self):
        self.assertEqual(self.client.get("/api/ixc/settings").json["mode"], "manual")
        self.assertNotIn("1:fake", self.client.get("/api/ixc/settings").get_data(as_text=True))
        self.assertEqual(self.app.test_client().get("/api/ixc/settings").status_code, 401)
        with patch("ixc.fetch_months") as fetch:
            self.assertFalse(self.app.extensions["ixc_sync_once"]())
            fetch.assert_not_called()

    def test_switch_sync_restore_and_preserve_metadata(self):
        state = self.client.get("/api/state").json
        state["data"]["months"][0]["installed"] = 77
        state["data"]["goal"] = 500
        self.assertEqual(self.publish(state).status_code, 200)
        self.assertEqual(self.mode("ixc").status_code, 200)
        state = self.client.get("/api/state").json
        state["data"]["months"][0]["installed"] = 88
        self.assertEqual(self.publish(state).status_code, 409)
        imported = [{"installed": 10, "cancelled": 3, "additional": None} for _ in range(12)]
        with patch("ixc.fetch_months", return_value=imported):
            self.assertTrue(self.app.extensions["ixc_sync_once"]())
            first = self.client.get("/api/state").json
            self.assertTrue(self.app.extensions["ixc_sync_once"]())
            self.assertEqual(first["revision"], self.client.get("/api/state").json["revision"])
        self.assertEqual(first["data"]["months"], imported)
        self.assertEqual(first["data"]["goal"], 500)
        state = self.client.get("/api/state").json
        state["data"]["goal"] = 600
        self.assertEqual(self.publish(state).status_code, 200)
        self.assertEqual(self.mode("manual").status_code, 200)
        manual = self.client.get("/api/state").json["data"]
        self.assertEqual(manual["months"][0]["installed"], 77)
        self.assertEqual(manual["goal"], 600)
        reopened = create_app(self.folder.name, "uma-senha-de-teste")
        self.assertEqual(reopened.test_client().get("/api/state").json["data"], manual)

    def test_failure_and_mode_switch_during_sync(self):
        self.assertEqual(self.mode("ixc").status_code, 200)
        original = self.client.get("/api/state").json
        with patch("ixc.fetch_months", side_effect=IXCError("IXC offline")):
            self.assertFalse(self.app.extensions["ixc_sync_once"]())
        self.assertEqual(self.client.get("/api/state").json, original)
        self.assertEqual(self.client.get("/api/ixc/settings").json["last_error"], "IXC offline")
        def switched(*args):
            self.assertEqual(self.mode("manual").status_code, 200)
            return [{"installed": 900, "cancelled": 0, "additional": None} for _ in range(12)]
        with patch("ixc.fetch_months", side_effect=switched):
            self.assertFalse(self.app.extensions["ixc_sync_once"]())
        self.assertEqual(self.client.get("/api/state").json["data"]["months"], original["data"]["months"])

    def test_configuration_required_and_csrf(self):
        with patch.dict(os.environ, {"IXC_TOKEN": ""}):
            self.assertEqual(self.mode("ixc").status_code, 400)
        self.assertEqual(self.client.put("/api/ixc/settings", json={"mode": "ixc"}).status_code, 403)
        self.assertEqual(self.client.post("/api/ixc/sync", headers=self.headers).status_code, 409)

    def test_counts_only_elapsed_months(self):
        with patch("ixc.count_month", side_effect=[5, 2, 7, 3]) as count:
            months = fetch_months("https://example", "1:fake", 2024, date(2024, 2, 15))
        self.assertEqual(months[0], {"installed": 5, "cancelled": 2, "additional": None})
        self.assertEqual(months[1]["installed"], 7)
        self.assertIsNone(months[2]["installed"])
        self.assertEqual(count.call_args_list[-1].args[-1], date(2024, 2, 15))

    def test_response_and_request_validation(self):
        with patch("ixc.build_opener") as opener:
            response = opener.return_value.open.return_value.__enter__.return_value
            response.read.return_value = json.dumps({"total": "8", "registros": [
                {"data_ativacao": "2024-01-15"}]}).encode()
            self.assertEqual(count_month("https://ixc.example/webservice/v1", "1:fake", "data_ativacao",
                                         date(2024, 1, 1), date(2024, 1, 31)), 8)
            req = opener.return_value.open.call_args.args[0]
            self.assertEqual(req.get_method(), "GET")
            self.assertEqual(req.get_header("Ixcsoft"), "listar")
            self.assertEqual(json.loads(req.data)["rp"], "1")
            response.read.return_value = b'{"total":"8","registros":[{"data_ativacao":"2023-01-01"}]}'
            with self.assertRaises(IXCError):
                count_month("https://ixc.example", "1:fake", "data_ativacao", date(2024, 1, 1), date(2024, 1, 31))
            response.read.return_value = b'{"total":"8"}'
            with self.assertRaises(IXCError):
                count_month("https://ixc.example", "1:fake", "data_ativacao", date(2024, 1, 1), date(2024, 1, 31))
