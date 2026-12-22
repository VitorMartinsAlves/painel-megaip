import hashlib
import os
import io
import shutil
import subprocess
import time
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from contextlib import closing
import sqlite3
from app import create_app
from fleet import playlist, wall_playlist

class FleetTests(unittest.TestCase):
    def test_updater_report_is_bounded_optional_and_persists(self):
        with tempfile.TemporaryDirectory() as folder:
            app=create_app(folder,"test-fleet-password")
            c=app.test_client()
            payload=dict(id="1"*32,secret="2"*64,hostname="WALL",kind="wall",outputs=[])
            token=c.get("/api/session").json["csrf"]
            c.post("/api/login",json={"username":"admin","password":"test-fleet-password"},headers={"X-CSRF-Token":token})
            at=int(time.time())
            target="3"*64
            status=dict(state="blocked",reason="previous-failure",last_check=at,next_check=at+300,target=target,error=None,last_result="blocked",last_reason="previous-failure",last_error=None,outcome=dict(result="rolled-back",target=target,at=at-10,error="IOException (0x80131620)"))
            def post(report):return c.post("/api/fleet/checkin",json={**payload,"updater":report})
            def report():return c.get("/api/fleet").json["devices"][0]["updater"]
            self.assertEqual(post(status).status_code,200)
            self.assertEqual(report(),status)
            restarted=create_app(folder,"test-fleet-password").test_client()
            token=restarted.get("/api/session").json["csrf"]
            restarted.post("/api/login",json={"username":"admin","password":"test-fleet-password"},headers={"X-CSRF-Token":token})
            self.assertEqual(restarted.get("/api/fleet").json["devices"][0]["updater"],status)
            # Optional malformed diagnostics must not interrupt scheduling or be stored.
            for invalid in ({**status,"state":[]},{**status,"last_check":True},{**status,"target":"bad"},{**status,"error":"x"*121},{**status,"outcome":{"result":"fake"}},{**status,"reason":"arbitrary"}):
                self.assertEqual(post(invalid).status_code,200)
                self.assertIsNone(report())
            self.assertEqual(post(status).status_code,200)
            self.assertEqual(c.post("/api/fleet/checkin",json=payload).status_code,200)
            self.assertIsNone(report())

    def test_exact_running_build_and_legacy_rollback(self):
        with tempfile.TemporaryDirectory() as root:
            binary=Path(root)/"player.exe"
            binary.write_bytes(b"MZtest-player")
            current=hashlib.sha256(binary.read_bytes()).hexdigest()
            folder=Path(root)/"data"
            with patch.dict(os.environ,{"PLAYER_BINARY":str(binary)}):
                app=create_app(folder,"test-fleet-password")
                c=app.test_client()
                wall=dict(id="1"*32,secret="2"*64,hostname="WALL",kind="wall",outputs=[],player_version=4)
                portrait=dict(id="3"*32,secret="4"*64,hostname="CORREDOR",kind="standalone",outputs=[],player_version=4)
                self.assertEqual(c.get("/api/fleet").status_code,401)
                self.assertEqual(c.post("/api/fleet/checkin",json=wall).status_code,200)
                self.assertEqual(c.post("/api/fleet/checkin",json={**portrait,"player_sha256":current}).status_code,200)
                token=c.get("/api/session").json["csrf"]
                c.post("/api/login",json={"username":"admin","password":"test-fleet-password"},headers={"X-CSRF-Token":token})
                def details():return c.get("/api/fleet").json
                def devices():return {d["hostname"]:d for d in details()["devices"]}
                self.assertEqual(details()["available_player_sha256"],c.get("/api/player/update").json["sha256"])
                self.assertIsNone(devices()["WALL"]["player_sha256"])
                self.assertEqual(devices()["CORREDOR"]["player_sha256"],current)
                self.assertEqual(c.post("/api/fleet/checkin",json={**wall,"player_sha256":"f"*64}).status_code,200)
                self.assertEqual(devices()["WALL"]["player_sha256"],"f"*64)
                for invalid in ("bad","A"*64,12,[],"a"*65):
                    self.assertEqual(c.post("/api/fleet/checkin",json={**wall,"player_sha256":invalid}).status_code,400)
                self.assertEqual(devices()["WALL"]["player_sha256"],"f"*64)
                self.assertEqual(c.post("/api/fleet/checkin",json={**wall,"secret":"5"*64,"player_sha256":current}).status_code,403)
                self.assertEqual(devices()["WALL"]["player_sha256"],"f"*64)
                self.assertEqual(c.post("/api/fleet/checkin",json={**wall,"player_sha256":current}).status_code,200)
                self.assertEqual(devices()["WALL"]["player_sha256"],current)
                # A rollback to a player without build reporting must clear the old value.
                self.assertEqual(c.post("/api/fleet/checkin",json=wall).status_code,200)
                self.assertIsNone(devices()["WALL"]["player_sha256"])
                with patch("fleet.time.time",return_value=time.time()+46):
                    self.assertFalse(devices()["CORREDOR"]["online"])
                binary.write_bytes(b"MZanother-build")
                restarted=create_app(folder,"test-fleet-password").test_client()
                token=restarted.get("/api/session").json["csrf"]
                restarted.post("/api/login",json={"username":"admin","password":"test-fleet-password"},headers={"X-CSRF-Token":token})
                after=restarted.get("/api/fleet").json
                self.assertNotEqual(after["available_player_sha256"],current)
                self.assertEqual(next(d for d in after["devices"] if d["hostname"]=="CORREDOR")["player_sha256"],current)

    def test_playlist(self):
        rows=[dict(id="a",status="ready",title="A",sha256="b"*64,size=100,duration=10),dict(id="b",status="ready",title="B",sha256="c"*64,size=100,duration=20)]
        self.assertEqual(playlist(rows,["a","b"],100,110,0)["active"]["id"],"b")
        self.assertEqual(playlist(rows,["a","b"],100,130,0)["active"]["id"],"a")
        self.assertIsNone(playlist(rows,["a","b"],100,111,180)["active"])
        self.assertEqual(playlist(rows,["a","b"],100,111,180)["next"]["id"],"b")
        self.assertTrue(playlist(rows,["a"],100,125,0)["active"]["loop"])
        self.assertNotIn("loop",playlist(rows,["a"],100,105,180)["active"])
    def test_mixed_playlist_uses_full_media_duration_and_indicator_gaps(self):
        rows=[dict(id="a",status="ready",title="A",sha256="b"*64,size=100,duration=128),
              dict(id="b",status="ready",title="B",sha256="c"*64,size=100,duration=20)]
        def manifest(t):return playlist(rows,["a","b"],100,t,0,10)
        self.assertEqual(manifest(99)["next"]["started_at"],110)
        self.assertIsNone(manifest(109)["active"])
        self.assertEqual(manifest(110)["active"]["id"],"a")
        self.assertEqual(manifest(237)["active"]["ends_at"],238)
        self.assertIsNone(manifest(238)["active"])
        self.assertEqual(manifest(238)["next"]["started_at"],248)
        self.assertEqual(manifest(248)["active"]["id"],"b")
        self.assertEqual(manifest(278)["active"]["id"],"a")
        continuous=wall_playlist(rows,["a","b"],100,110,0)["queue"]
        self.assertEqual([c["id"] for c in continuous[:4]],["b","a","b","a"])
        self.assertEqual([c["started_at"] for c in continuous[:3]],[228,248,376])
        mixed=wall_playlist(rows,["a","b"],100,110,10)["queue"]
        self.assertEqual([c["started_at"] for c in mixed[:3]],[248,278,416])

    def test_wall_modes_persist_and_override_legacy(self):
        with tempfile.TemporaryDirectory() as folder:
            c=create_app(folder,"test-fleet-password").test_client()
            token=c.get("/api/session").json["csrf"]
            token=c.post("/api/login",json={"username":"admin","password":"test-fleet-password"},headers={"X-CSRF-Token":token}).json["csrf"]
            h={"X-CSRF-Token":token}
            a,b="a"*32,"b"*32
            with closing(sqlite3.connect(folder+"/state.sqlite3")) as con,con:
                for ident,purpose,seconds in ((a,"normal",128),(b,"commercial",20)):
                    con.execute("INSERT INTO commercials(id,title,status,position,sha256,size,duration,purpose) VALUES(?,?,'ready',1,?,100,?,?)",(ident,ident,"f"*64,seconds,purpose))
            wall=dict(id="1"*32,secret="2"*64,hostname="WALL",kind="wall",outputs=[])
            report={"state":"downloading","media":a}
            self.assertEqual(c.post("/api/fleet/checkin",json={**wall,"reports":{"wall":report}}).status_code,200)
            self.assertEqual(next(d for d in c.get("/api/fleet").json["devices"] if d["id"]==wall["id"])["reports"]["wall"],report)
            c.put("/api/fleet/devices/"+wall["id"],json={"name":"Telão","site":"","approved":True},headers=h)
            rule=dict(target="wall-default",normal=[a,b],ads=[],interval_seconds=900,wall_mode="media")
            def publish(**changes):
                return c.put("/api/fleet/rules",json={**rule,**changes},headers=h)
            def current_rule(target="wall-default"):
                return next(r for r in c.get("/api/fleet").json["rules"] if r["target"]==target)
            def manifests_at(t):
                with patch("fleet.time.time",return_value=t):
                    fixed=c.get("/api/state").json["commercials"]
                    enrolled=c.post("/api/fleet/checkin",json=wall).json["manifests"]["wall"]
                    preview=c.get("/api/state?wall_device="+wall["id"]).json["commercials"]
                    self.assertEqual(fixed,enrolled)
                    self.assertEqual(fixed,preview)
                    return fixed
            self.assertEqual(publish().status_code,200)
            anchor=current_rule()["anchor"]
            self.assertEqual(current_rule()["wall_mode"],"media")
            self.assertEqual(manifests_at(anchor-1)["next"]["id"],a)
            self.assertEqual(manifests_at(anchor)["active"]["id"],a)
            self.assertEqual(manifests_at(anchor+128)["active"]["id"],b)
            self.assertEqual(manifests_at(anchor+148)["active"]["id"],a)
            self.assertEqual(publish(normal=[a]).status_code,200)
            anchor=current_rule()["anchor"]
            for t in (anchor,anchor+128,anchor+512):
                clip=manifests_at(t)["active"]
                self.assertTrue(clip["loop"])
                self.assertEqual(clip["loop_anchor"],anchor)
            self.assertEqual(publish(wall_mode="mixed",interval_seconds=10).status_code,200)
            anchor=current_rule()["anchor"]
            self.assertIsNone(manifests_at(anchor)["active"])
            self.assertEqual(manifests_at(anchor+10)["active"]["id"],a)
            self.assertIsNone(manifests_at(anchor+138)["active"])
            self.assertEqual(manifests_at(anchor+148)["active"]["id"],b)
            self.assertEqual(publish(wall_mode="media",normal=[]).status_code,400)
            self.assertEqual(publish(wall_mode="mixed",interval_seconds=0).status_code,400)
            self.assertEqual(publish(target="common").status_code,400)
            self.assertEqual(publish(wall_mode="indicators",normal=[]).status_code,200)
            anchor=current_rule()["anchor"]
            self.assertEqual(manifests_at(anchor),{"active":None,"next":None})
            # An enrolled videowall may still override the fixed telão.
            self.assertEqual(publish(target=wall["id"],normal=[b]).status_code,200)
            self.assertEqual(c.post("/api/fleet/checkin",json=wall).json["manifests"]["wall"]["next"]["id"],b)
            # Reopening the same database preserves the programming and media references.
            reopened=create_app(folder,"test-fleet-password").test_client()
            self.assertEqual(reopened.get("/api/state").json["commercials"],{"active":None,"next":None})

    def test_enrollment_and_targeting(self):
        with tempfile.TemporaryDirectory() as folder:
            app=create_app(folder,"test-fleet-password")
            c=app.test_client()
            payload=dict(id="a"*32,secret="b"*64,hostname="CORREDOR",kind="standalone",outputs=[dict(id="c"*32,name="DISPLAY1",width=1080,height=1920)])
            self.assertEqual(c.get("/api/fleet").status_code,401)
            self.assertFalse(c.post("/api/fleet/checkin",json=payload).json["approved"])
            self.assertEqual(c.post("/api/fleet/checkin",json={**payload,"secret":"d"*64}).status_code,403)
            csrf=c.get("/api/session").json["csrf"]
            csrf=c.post("/api/login",json={"username":"admin","password":"test-fleet-password"},headers={"X-CSRF-Token":csrf}).json["csrf"]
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
            csrf=c.post("/api/login",json={"username":"admin","password":"test-fleet-password"},headers={"X-CSRF-Token":csrf}).json["csrf"]
            for filename,kind in (("portrait.mp4","video"),("poster.png","image")):
                r=c.post("/api/commercials",data={"video":(io.BytesIO((p/filename).read_bytes()),filename)},headers={"X-CSRF-Token":csrf})
                self.assertEqual(r.status_code,202)
                ident=r.json["id"]
                for _ in range(300):
                    item=next(i for i in c.get("/api/commercials").json["items"] if i["id"]==ident)
                    if item["status"]=="error" or item["status"]=="ready" and all(v["status"] in ("ready","error") for v in item["variants"].values()) and not (Path(folder)/"commercials"/(ident+".upload")).exists():break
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
            csrf=c.post("/api/login",json={"username":"admin","password":"test-fleet-password"},headers={"X-CSRF-Token":csrf}).json["csrf"]
            h={"X-CSRF-Token":csrf}
            for purpose in ("commercial","normal"):
                r=c.post("/api/commercials",data={"purpose":purpose,"video":(io.BytesIO(source.read_bytes()),"rh.mp4")},headers=h)
                self.assertEqual(r.status_code,202)
                ident=r.json["id"]
                for _ in range(300):
                    item=next(i for i in c.get("/api/commercials").json["items"] if i["id"]==ident)
                    if item["status"]=="error" or item["status"]=="ready" and all(v["status"] in ("ready","error") for v in item["variants"].values()) and not (Path(folder)/"commercials"/(ident+".upload")).exists():break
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
            token=c.post("/api/login",json={"username":"admin","password":"test-fleet-password"},headers={"X-CSRF-Token":token}).json["csrf"]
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
