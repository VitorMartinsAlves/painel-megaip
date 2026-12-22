import json
import tempfile
import unittest
from unittest.mock import patch
from app import create_app, initial_state

class BackupTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.app=create_app(self.tmp.name,"backup-test-password")
        self.client=self.app.test_client()
        token=self.client.get("/api/session").json["csrf"]
        result=self.client.post("/api/login",json={"username":"admin","password":"backup-test-password"},headers={"X-CSRF-Token":token})
        self.headers={"X-CSRF-Token":result.json["csrf"]}
        self.put_state(896)
        self.assertEqual(self.client.put("/api/panels/4",json={"revision":self.state()["revision"],"published":False},headers=self.headers).status_code,200)

    def state(self):
        return self.client.get("/api/state").json

    def put_state(self,n):
        s=self.state()
        d=initial_state()
        d["months"][0]["installed"]=n
        d["months"][1]["installed"]=0
        d["goal"]=12000
        result=self.client.put("/api/state",json={"version":s["version"],"revision":s["revision"],"data":d},headers=self.headers)
        self.assertEqual(result.status_code,200)

    def preview(self,body):
        return self.client.post("/api/backup/preview",json=body,headers=self.headers)

    def restore(self,body,preview):
        return self.client.post("/api/backup/import",json={**body,"revision":preview["revision"],"fingerprint":preview["fingerprint"]},headers=self.headers)

    def exported(self):
        r=self.client.get("/api/backup/export")
        self.assertEqual(r.status_code,200)
        return json.loads(r.data)

    def test_roundtrip_and_recovery(self):
        old=self.state()
        backup=self.exported()
        self.assertEqual(backup["data"],old["data"])
        self.assertNotIn("password",backup)
        self.put_state(500)
        current=self.state()
        body={"format":"json","content":json.dumps(backup)}
        p=self.preview(body)
        self.assertEqual(p.status_code,200)
        self.assertEqual(self.state(),current)
        r=self.restore(body,p.json)
        self.assertEqual(r.status_code,200)
        self.assertEqual(self.state()["data"],old["data"])
        self.assertGreater(self.state()["version"],current["version"])
        recovery=json.loads(self.client.get("/api/backup/recovery").data)
        self.assertEqual(recovery["data"],current["data"])
        self.assertTrue(self.client.get("/api/backup/status").json["recovery_available"])

    def test_csv_and_validation(self):
        r=self.client.get("/api/backup/csv")
        content=r.data.decode("utf-8-sig")
        self.assertIn(";1;896;",content)
        content=content.replace(";1;896;",";1;1000;")
        body={"format":"csv","content":content}
        p=self.preview(body)
        self.assertEqual(p.status_code,200)
        self.assertEqual(p.json["data"]["months"][0]["installed"],1000)
        self.assertEqual(p.json["data"]["months"][1]["installed"],0)
        self.assertIsNone(p.json["data"]["months"][2]["installed"])
        self.assertFalse(p.json["data"]["published"]["4"])
        self.assertEqual(self.restore(body,p.json).status_code,200)
        for bad in (content.replace(";1;1000;",";2;1000;"),content.replace(";1;1000;",";1;-1;"),content.splitlines()[0]):
            self.assertEqual(self.preview({"format":"csv","content":bad}).status_code,400)
        backup=self.exported()
        backup["data"]["published"]={"4":"false"}
        self.assertEqual(self.preview({"format":"json","content":json.dumps(backup)}).status_code,400)

    def test_conflict_and_auth(self):
        anon=self.app.test_client()
        self.assertEqual(anon.get("/api/backup/export").status_code,401)
        self.assertEqual(anon.post("/api/backup/preview",json={}).status_code,401)
        self.assertEqual(self.client.post("/api/backup/preview",json={}).status_code,403)
        body={"format":"json","content":json.dumps(self.exported())}
        p=self.preview(body).json
        changed=json.loads(body["content"])
        changed["data"]["months"][0]["installed"]=1
        self.assertEqual(self.restore({**body,"content":json.dumps(changed)},p).status_code,409)
        self.put_state(7)
        self.assertEqual(self.restore(body,p).status_code,409)
        self.assertFalse(self.client.get("/api/backup/status").json["recovery_available"])

    def test_ixc_snapshot(self):
        with patch("ixc.config",return_value=("https://example.invalid","test:token")),patch("ixc.fetch_months",return_value=[{"installed":100,"cancelled":5,"additional":None} for _ in range(12)]):
            self.assertEqual(self.client.put("/api/ixc/settings",json={"mode":"ixc"},headers=self.headers).status_code,200)
            self.assertTrue(self.app.extensions["ixc_sync_once"]())
            backup=self.exported()
            self.assertEqual(backup["source"]["manual_months"][0]["installed"],896)
            body={"format":"json","content":json.dumps(backup)}
            p=self.preview({**body,"use_manual_snapshot":True})
            self.assertEqual(p.json["data"]["months"][0]["installed"],896)
            p=self.preview({**body,"restore_ixc":True})
            self.assertEqual(p.json["mode"],"ixc")
            self.assertEqual(self.restore({**body,"restore_ixc":True},p.json).status_code,200)
            self.assertEqual(self.exported()["source"]["mode"],"ixc")
            p=self.preview(body)
            self.assertEqual(p.json["mode"],"manual")
            self.assertEqual(self.restore(body,p.json).status_code,200)
            self.assertEqual(self.state()["data"]["months"][0]["installed"],100)
