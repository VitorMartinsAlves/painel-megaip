import hashlib
import io
import json
import shutil
import sqlite3
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from app import create_app
from unittest.mock import patch

PASSWORD="test-quality-password"

def auth(app):
    c=app.test_client()
    csrf=c.get("/api/session").json["csrf"]
    csrf=c.post("/api/login",json={"username":"admin","password":PASSWORD},headers={"X-CSRF-Token":csrf}).json["csrf"]
    return c,{"X-CSRF-Token":csrf}

def wait_profiles(c,root,ident):
    for _ in range(400):
        m=next(i for i in c.get("/api/commercials").json["items"] if i["id"]==ident)
        if m["status"]=="error":
            raise AssertionError(m)
        if set(m["variants"])=={"1080p","900p","720p"} and all(v["status"] in ("ready","error") for v in m["variants"].values()) and not (root/(ident+".upload")).exists():
            return m
        time.sleep(.1)
    raise AssertionError(m)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg not installed")
class QualityTests(unittest.TestCase):
    def source(self,path,fps=24):
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",f"color=blue:size=1920x1080:rate={fps}","-t","2","-threads","1","-c:v","libx264","-pix_fmt","yuv420p",str(path)],check=True,timeout=30)
    def test_upload_variants_schedule_and_range(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp);self.source(folder/"test.mp4")
            c,h=auth(create_app(folder,PASSWORD))
            r=c.post("/api/commercials",data={"purpose":"normal","video":(io.BytesIO((folder/"test.mp4").read_bytes()),"test.mp4")},headers=h)
            self.assertEqual(r.status_code,202)
            ident=r.json["id"];root=folder/"commercials"
            m=wait_profiles(c,root,ident)
            for profile,w,height in (("1080p",1920,1080),("900p",1600,900),("720p",1280,720)):
                v=m["variants"][profile];self.assertEqual(v["status"],"ready",v)
                self.assertEqual((v["width"],v["height"]),(w,height))
                path=root/(ident+("" if profile=="1080p" else "."+profile)+".mp4")
                self.assertEqual(v["sha256"],digest(path))
                probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=width,height,avg_frame_rate,codec_name,pix_fmt","-of","json",str(path)]))["streams"][0]
                self.assertEqual((probe["width"],probe["height"],probe["avg_frame_rate"],probe["codec_name"],probe["pix_fmt"]),(w,height,"24/1","h264","yuv420p"))
                with c.get("/api/commercials/media/"+ident+"/"+v["sha256"],headers={"Range":"bytes=0-63"}) as response:
                    self.assertEqual(response.status_code,206)
                    self.assertEqual(response.data,path.read_bytes()[:64])
            rule={"target":"wall-default","normal":[ident],"ads":[],"interval_seconds":900,"wall_mode":"media"}
            for profile in ("900p","720p","1080p"):
                r=c.put("/api/fleet/rules",json={**rule,"normal_profiles":{ident:profile}},headers=h)
                self.assertEqual(r.status_code,200,r.get_data(as_text=True))
                clip=c.get("/api/state").json["commercials"]["next"]
                self.assertEqual(clip["sha256"],m["variants"][profile]["sha256"])
                self.assertEqual(clip["profile"],profile)
                self.assertEqual(clip["size"],m["variants"][profile]["size"])
            self.assertEqual(c.put("/api/fleet/rules",json={**rule,"normal_profiles":{ident:"4k"}},headers=h).status_code,400)
            self.assertEqual(c.put("/api/fleet/rules",json={**rule,"normal_profiles":{"a"*32:"720p"}},headers=h).status_code,400)
            self.assertEqual(c.delete("/api/commercials/"+ident,headers=h).status_code,200)
            self.assertFalse(any(root.glob(ident+"*")))
            self.assertEqual(c.get("/api/state").json["commercials"]["next"],None)

    def test_full_range_jpeg_and_video_convert_to_limited_range(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            image=folder/"portrait.jpg"
            video=folder/"full-range.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=size=180x320:rate=24",
                "-frames:v","1","-c:v","mjpeg","-pix_fmt","yuvj420p","-threads","1",str(image)],check=True,timeout=30)
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=size=320x180:rate=24",
                "-t","2","-vf","scale=out_range=pc,format=yuv420p","-c:v","libx264","-color_range","pc",
                "-threads","1",str(video)],check=True,timeout=30)
            c,h=auth(create_app(folder,PASSWORD))
            root=folder/"commercials"
            for source,kind,length in ((image,"image",10),(video,"video",2)):
                with self.subTest(source=source.name):
                    r=c.post("/api/commercials",data={"video":(io.BytesIO(source.read_bytes()),source.name)},headers=h)
                    self.assertEqual(r.status_code,202,r.get_data(as_text=True))
                    ident=r.json["id"]
                    m=wait_profiles(c,root,ident)
                    self.assertEqual(m["kind"],kind)
                    self.assertEqual(m["duration"],length)
                    for profile,v in m["variants"].items():
                        self.assertEqual(v["status"],"ready",v)
                        path=root/(ident+("" if profile=="1080p" else "."+profile)+".mp4")
                        probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0",
                            "-show_entries","stream=codec_name,profile,pix_fmt,color_range,avg_frame_rate,sample_aspect_ratio",
                            "-of","json",str(path)]))["streams"][0]
                        self.assertEqual((probe["codec_name"],probe["profile"],probe["pix_fmt"],probe.get("color_range","tv"),
                            probe["avg_frame_rate"],probe["sample_aspect_ratio"]),("h264","Main","yuv420p","tv","24/1","1:1"))

    def test_mislabeled_video_preserves_motion(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            source=folder/"motion.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=size=180x320:rate=24",
                "-t","2","-c:v","libx264","-threads","1","-pix_fmt","yuv420p",str(source)],check=True,timeout=30)
            c,h=auth(create_app(folder,PASSWORD))
            r=c.post("/api/commercials",data={"video":(io.BytesIO(source.read_bytes()),"motion.jpg")},headers=h)
            self.assertEqual(r.status_code,202)
            ident=r.json["id"];root=folder/"commercials"
            m=wait_profiles(c,root,ident)
            self.assertEqual(m["kind"],"video")
            self.assertEqual(m["duration"],2)
            for profile,v in m["variants"].items():
                self.assertEqual(v["status"],"ready",v)
                path=root/(ident+("" if profile=="1080p" else "."+profile)+".mp4")
                hashes=subprocess.check_output(["ffmpeg","-v","error","-i",str(path),"-f","framemd5","-"]).decode()
                frames=[line.rsplit(",",1)[-1].strip() for line in hashes.splitlines() if line and not line.startswith("#")]
                self.assertGreater(len(set(frames)),1)

    def test_two_normal_uploads_can_queue_together(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp);self.source(folder/"test.mp4")
            c,h=auth(create_app(folder,PASSWORD));root=folder/"commercials"
            data=(folder/"test.mp4").read_bytes()
            ids=[]
            for title in ("first.mp4","second.mp4"):
                response=c.post("/api/commercials",data={"purpose":"normal","video":(io.BytesIO(data),title)},headers=h)
                self.assertEqual(response.status_code,202,response.get_data(as_text=True))
                ids.append(response.json["id"])
            for ident in ids:
                m=wait_profiles(c,root,ident)
                self.assertTrue(all(v["status"]=="ready" for v in m["variants"].values()),m)

    def test_automatic_migration_never_replaces_existing_hash(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp);app=create_app(folder,PASSWORD);root=folder/"commercials";ident="a"*32
            source=root/(ident+".mp4");self.source(source,25)
            old_hash=digest(source)
            with sqlite3.connect(folder/"state.sqlite3") as con:
                con.execute("INSERT INTO commercials(id,title,status,position,sha256,size,duration,purpose) VALUES(?,?,'ready',1,?, ?,2,'normal')",(ident,"Antigo",old_hash,source.stat().st_size))
                con.execute("INSERT INTO fleet_rules(target,normal,ads,interval_seconds,anchor,wall_mode) VALUES('wall-default',?,'[]',900,?,'media')",(json.dumps([ident]),int(time.time())+15))
            c,h=auth(create_app(folder,PASSWORD))
            m=wait_profiles(c,root,ident)
            self.assertEqual(m["sha256"],old_hash)
            self.assertEqual(digest(source),old_hash)
            self.assertEqual(m["standard_1080"],0)
            self.assertTrue(all(v["status"]=="ready" for v in m["variants"].values()),m)
            self.assertNotEqual(m["variants"]["1080p"]["sha256"],old_hash)
            playback=c.get("/api/state").json["commercials"]
            self.assertEqual((playback["active"] or playback["next"])["sha256"],old_hash)
            rule={"target":"wall-default","normal":[ident],"ads":[],"interval_seconds":900,"wall_mode":"media","normal_profiles":{ident:"720p"}}
            self.assertEqual(c.put("/api/fleet/rules",json=rule,headers=h).status_code,200)
            self.assertEqual(c.get("/api/state").json["commercials"]["next"]["sha256"],m["variants"]["720p"]["sha256"])
            restarted,h2=auth(create_app(folder,PASSWORD))
            self.assertEqual(restarted.get("/api/state").json["commercials"]["next"]["profile"],"720p")

    def test_common_ads_inherit_profile_without_affecting_direct_rule(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp);c,h=auth(create_app(folder,PASSWORD));ident="c"*32
            with sqlite3.connect(folder/"state.sqlite3") as con:
                con.execute("INSERT INTO commercials(id,title,status,position,sha256,size,duration,purpose,standard_checked,standard_1080) VALUES(?,?,'ready',1,?,100,10,'commercial',1,1)",(ident,"Teste","a"*64))
                con.execute("INSERT INTO commercial_variants(media_id,profile,status,sha256,size,duration,width,height) VALUES(?,'720p','ready',?,50,10,1280,720)",(ident,"d"*64))
            rule={"target":"common","normal":[],"ads":[ident],"interval_seconds":900,"ads_profiles":{ident:"720p"}}
            self.assertEqual(c.put("/api/fleet/rules",json=rule,headers=h).status_code,200)
            payload={"id":"a"*32,"secret":"b"*64,"hostname":"Corredor","kind":"standalone","outputs":[{"id":"b"*32,"name":"TV","width":1920,"height":1080}]}
            self.assertEqual(c.post("/api/fleet/checkin",json=payload).status_code,200)
            self.assertEqual(c.put("/api/fleet/devices/"+payload["id"],json={"name":"Corredor","site":"","approved":True},headers=h).status_code,200)
            override={**rule,"target":payload["id"],"include_common":True,"ads_profiles":{ident:"1080p"}}
            self.assertEqual(c.put("/api/fleet/rules",json=override,headers=h).status_code,200)
            clip=c.post("/api/fleet/checkin",json=payload).json["manifests"]["b"*32]["next"]
            self.assertEqual(clip["profile"],"720p")
            override["include_common"]=False
            self.assertEqual(c.put("/api/fleet/rules",json=override,headers=h).status_code,200)
            clip=c.post("/api/fleet/checkin",json=payload).json["manifests"]["b"*32]["next"]
            self.assertEqual(clip["profile"],"1080p")

    def test_unavailable_profile_refused_without_affecting_rule(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp);c,h=auth(create_app(folder,PASSWORD));ident="b"*32
            with sqlite3.connect(folder/"state.sqlite3") as con:
                con.execute("INSERT INTO commercials(id,title,status,position,sha256,size,duration,purpose,standard_checked) VALUES(?,?,'ready',1,?,100,2,'normal',1)",(ident,"Teste","c"*64))
            rule={"target":"wall-default","normal":[ident],"ads":[],"interval_seconds":900,"wall_mode":"media"}
            self.assertEqual(c.put("/api/fleet/rules",json=rule,headers=h).status_code,200)
            self.assertEqual(c.put("/api/fleet/rules",json={**rule,"normal_profiles":{ident:"900p"}},headers=h).status_code,409)
            self.assertEqual(c.get("/api/state").json["commercials"]["next"]["sha256"],"c"*64)
