import json
import tempfile
import unittest
from contextlib import closing
import sqlite3
from app import create_app
from fleet import playlist

class FleetTests(unittest.TestCase):
    def test_playlist(self):
        rows=[dict(id="a",status="ready",title="A",sha256="b"*64,size=100,duration=10),dict(id="b",status="ready",title="B",sha256="c"*64,size=100,duration=20)]
        self.assertEqual(playlist(rows,["a","b"],100,110,0)["active"]["id"],"b")
        self.assertEqual(playlist(rows,["a","b"],100,130,0)["active"]["id"],"a")
        self.assertIsNone(playlist(rows,["a","b"],100,111,180)["active"])
        self.assertEqual(playlist(rows,["a","b"],100,111,180)["next"]["id"],"b")
    def test_enrollment_and_targeting(self):
        with tempfile.TemporaryDirectory() as folder:
            app=create_app(folder,"test-fleet-password")
            c=app.test_client()
            payload=dict(id="a"*32,secret="b"*64,hostname="CORREDOR",kind="standalone",outputs=[dict(id="c"*32,name="DISPLAY1",width=1080,height=1920)])
            self.assertEqual(c.get("/api/fleet").status_code,401)
            self.assertFalse(c.post("/api/fleet/checkin",json=payload).json["approved"])
            self.assertEqual(c.post("/api/fleet/checkin",json={**payload,"secret":"d"*64}).status_code,403)
            csrf=c.get("/api/session").json["csrf"]
            csrf=c.post("/api/login",json={"password":"test-fleet-password"},headers={"X-CSRF-Token":csrf}).json["csrf"]
            h={"X-CSRF-Token":csrf}
            self.assertNotIn("secret",c.get("/api/fleet").json["devices"][0])
            self.assertEqual(c.put("/api/fleet/devices/"+payload["id"],json={"name":"Corredor","site":"Recepção","approved":True},headers=h).status_code,200)
            with closing(sqlite3.connect(folder+"/state.sqlite3")) as con,con:
                con.execute("INSERT INTO commercials(id,title,status,position,sha256,size,duration) VALUES(?,?,'ready',1,?,100,10)",("e"*32,"Anúncio","f"*64))
            rule={"target":"common","normal":["e"*32],"ads":[],"interval_seconds":900}
            self.assertEqual(c.put("/api/fleet/rules",json=rule,headers=h).status_code,200)
            result=c.post("/api/fleet/checkin",json=payload).json
            self.assertTrue(result["approved"])
            self.assertEqual(result["manifests"]["c"*32]["next"]["id"],"e"*32)
            specific={**rule,"target":"a"*32+"/"+"c"*32,"normal":[]}
            self.assertEqual(c.put("/api/fleet/rules",json=specific,headers=h).status_code,200)
            self.assertEqual(c.post("/api/fleet/checkin",json=payload).json["manifests"]["c"*32],{"active":None,"next":None})
            self.assertEqual(c.delete("/api/fleet/rules",json={"target":specific["target"]},headers=h).status_code,200)
            self.assertEqual(c.get("/fleet-display/"+"a"*32+"/"+"c"*32).status_code,200)
            self.assertEqual(c.get("/api/fleet/preview/"+"a"*32+"/"+"c"*32).json["manifest"]["next"]["id"],"e"*32)
