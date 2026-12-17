import io
import shutil
import subprocess
import time
from pathlib import Path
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
        self.assertTrue(playlist(rows,["a"],100,125,0)["active"]["loop"])
        self.assertNotIn("loop",playlist(rows,["a"],100,105,180)["active"])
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
            preview=c.get("/api/fleet/preview/"+"a"*32+"/"+"c"*32).json
            self.assertEqual(preview["manifest"]["next"]["id"],"e"*32)
            self.assertTrue(preview["manifest"]["next"]["loop"])
            self.assertIn("server_time",preview)
            report={"state":"playing","media":"e"*32}
            updated=c.post("/api/fleet/checkin",json={**payload,"player_version":3,"reports":{"c"*32:report}})
            self.assertEqual(updated.status_code,200)
            entry=c.get("/api/fleet").json["devices"][0]
            self.assertEqual(entry["reports"]["c"*32],report)
            self.assertEqual(entry["player_version"],3)
            self.assertEqual(entry["effective"]["c"*32]["next"]["id"],"e"*32)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg not installed")
    def test_portrait_and_image_conversion(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=size=180x320:rate=24","-t","2","-threads","1","-c:v","libx264","-pix_fmt","yuv420p",str(p/"portrait.mp4")],check=True,timeout=30)
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=red:size=180x320","-frames:v","1","-threads","1",str(p/"poster.png")],check=True,timeout=30)
            c=create_app(folder,"test-fleet-password").test_client()
            csrf=c.get("/api/session").json["csrf"]
            csrf=c.post("/api/login",json={"password":"test-fleet-password"},headers={"X-CSRF-Token":csrf}).json["csrf"]
            for filename,kind in (("portrait.mp4","video"),("poster.png","image")):
                r=c.post("/api/commercials",data={"video":(io.BytesIO((p/filename).read_bytes()),filename)},headers={"X-CSRF-Token":csrf})
                self.assertEqual(r.status_code,202)
                ident=r.json["id"]
                for _ in range(300):
                    item=next(i for i in c.get("/api/commercials").json["items"] if i["id"]==ident)
                    if item["status"] in ("ready","error"):break
                    time.sleep(.1)
                self.assertEqual(item["status"],"ready",item)
                self.assertEqual(item["kind"],kind)
                self.assertEqual(item["duration"],10 if kind=="image" else 2)
                probe=subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=width,height","-of","csv=p=0",str(p/"commercials"/(ident+".mp4"))],text=True).strip()
                self.assertEqual(probe,"180,320")

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg not installed")
    def test_long_normal_media_not_ad(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            source=p/"rh.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=blue:size=90x160:rate=24","-t","128","-threads","1","-c:v","libx264","-pix_fmt","yuv420p",str(source)],check=True,timeout=30)
            c=create_app(folder,"test-fleet-password").test_client()
            csrf=c.get("/api/session").json["csrf"]
            csrf=c.post("/api/login",json={"password":"test-fleet-password"},headers={"X-CSRF-Token":csrf}).json["csrf"]
            h={"X-CSRF-Token":csrf}
            for purpose in ("commercial","normal"):
                r=c.post("/api/commercials",data={"purpose":purpose,"video":(io.BytesIO(source.read_bytes()),"rh.mp4")},headers=h)
                self.assertEqual(r.status_code,202)
                ident=r.json["id"]
                for _ in range(300):
                    item=next(i for i in c.get("/api/commercials").json["items"] if i["id"]==ident)
                    if item["status"] in ("ready","error"):break
                    time.sleep(.1)
                if purpose=="commercial":
                    self.assertEqual(item["status"],"error")
                else:
                    self.assertEqual(item["status"],"ready",item)
                    self.assertEqual(item["duration"],128)
                    probe=subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","default=nw=1:nk=1",str(p/"commercials"/(ident+".mp4"))],text=True).strip()
                    self.assertAlmostEqual(float(probe),128,delta=.1)
                    self.assertEqual(item["purpose"],"normal")
                    self.assertEqual(c.put("/api/commercials/"+ident,json={"enabled":True},headers=h).status_code,400)
                    self.assertEqual(c.post("/api/commercials/play",json={"id":ident},headers=h).status_code,400)
                    rule={"target":"common","normal":[],"ads":[ident],"interval_seconds":900}
                    self.assertEqual(c.put("/api/fleet/rules",json=rule,headers=h).status_code,400)
                    rule.update(normal=[ident],ads=[])
                    self.assertEqual(c.put("/api/fleet/rules",json=rule,headers=h).status_code,200)

    def test_fixed_wall_without_enrollment_isolated_from_portrait(self):
        with tempfile.TemporaryDirectory() as folder:
            c=create_app(folder,"test-fleet-password").test_client()
            token=c.get("/api/session").json["csrf"]
            token=c.post("/api/login",json={"password":"test-fleet-password"},headers={"X-CSRF-Token":token}).json["csrf"]
            h={"X-CSRF-Token":token}
            ad="e"*32; normal="d"*32
            with closing(sqlite3.connect(folder+"/state.sqlite3")) as con,con:
                for ident,purpose in ((ad,"commercial"),(normal,"normal")):
                    con.execute("INSERT INTO commercials(id,title,status,position,sha256,size,duration,purpose) VALUES(?,?,'ready',1,?,100,10,?)",(ident,ident,"f"*64,purpose))
            payload=dict(id="a"*32,secret="b"*64,hostname="CORREDOR",kind="standalone",outputs=[dict(id="c"*32,name="DISPLAY1",width=1080,height=1920)])
            c.post("/api/fleet/checkin",json=payload)
            c.put("/api/fleet/devices/"+payload["id"],json={"name":"Corredor","site":"RH","approved":True},headers=h)
            self.assertEqual(c.put("/api/fleet/rules",json={"target":payload["id"],"normal":[normal],"ads":[],"interval_seconds":900},headers=h).status_code,200)
            rule={"target":"wall-default","normal":[],"ads":[ad],"interval_seconds":900}
            self.assertEqual(c.put("/api/fleet/rules",json=rule,headers=h).status_code,200)
            self.assertEqual(c.get("/api/state").json["commercials"]["next"]["id"],ad)
            self.assertEqual(c.post("/api/fleet/checkin",json=payload).json["manifests"]["c"*32]["next"]["id"],normal)
            wall={**payload,"id":"1"*32,"kind":"wall","hostname":"WALL"}
            c.post("/api/fleet/checkin",json=wall)
            c.put("/api/fleet/devices/"+wall["id"],json={"name":"Sala","site":"","approved":True},headers=h)
            self.assertEqual(c.post("/api/fleet/checkin",json=wall).json["manifests"]["wall"]["next"]["id"],ad)
            self.assertEqual(c.put("/api/fleet/rules",json={**rule,"target":wall["id"],"ads":[]},headers=h).status_code,200)
            self.assertEqual(c.post("/api/fleet/checkin",json=wall).json["manifests"]["wall"],{"active":None,"next":None})
            self.assertEqual(c.delete("/api/fleet/rules",json={"target":"wall-default"},headers=h).status_code,200)
            self.assertEqual(c.get("/api/state").json["commercials"],{"active":None,"next":None})
