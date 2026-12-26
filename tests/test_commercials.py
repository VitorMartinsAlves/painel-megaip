import tempfile
import io
import subprocess
import shutil
import time
from pathlib import Path
import unittest
from unittest.mock import patch
from app import create_app
from commercials import manifest, encoding_progress, run_encoder

class CommercialTests(unittest.TestCase):
    def test_rotation(self):
        rows=[dict(id=str(i),title=str(i),status="ready",enabled=1,sha256="a"*64,size=20,duration=30) for i in range(2)]
        s=dict(enabled=True,interval_seconds=900,anchor=1000)
        self.assertIsNone(manifest(rows,s,999)["active"])
        self.assertEqual(manifest(rows,s,1000)["active"]["id"],"0")
        self.assertIsNone(manifest(rows,s,1030)["active"])
        self.assertEqual(manifest(rows,s,1900)["active"]["id"],"1")
        self.assertEqual(manifest(rows,s,1900)["next"]["id"],"0")
        self.assertEqual(manifest(rows,s,1050,1050,"1")["active"]["id"],"1")
        self.assertIsNone(manifest(rows,dict(s,enabled=False),1000)["active"])

    def test_api(self):
        with tempfile.TemporaryDirectory() as folder:
            app=create_app(folder,"test-commercial-password")
            c=app.test_client()
            self.assertEqual(c.get("/api/commercials").status_code,401)
            csrf=c.get("/api/session").json["csrf"]
            csrf=c.post("/api/login",json={"username":"admin","password":"test-commercial-password"},headers={"X-CSRF-Token":csrf}).json["csrf"]
            h={"X-CSRF-Token":csrf}
            self.assertFalse(c.get("/api/commercials").json["settings"]["enabled"])
            self.assertEqual(c.put("/api/commercials/settings",json={"enabled":True,"interval_seconds":900}).status_code,403)
            self.assertEqual(c.put("/api/commercials/settings",json={"enabled":True,"interval_seconds":120},headers=h).status_code,400)
            self.assertEqual(c.put("/api/commercials/settings",json={"enabled":True,"interval_seconds":900},headers=h).status_code,200)
            self.assertEqual(c.get("/api/state").json["campaign"]["kind"],"indicators")
            self.assertIsNone(c.get("/api/state").json["commercials"]["active"])
            self.assertEqual(c.post("/api/commercials/stop",headers=h).status_code,200)
            self.assertFalse(c.get("/api/commercials").json["settings"]["enabled"])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg not installed")
    def test_real_conversion_and_range(self):
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/"source.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=size=320x180:rate=60",
                "-t","2","-c:v","libx264","-threads","1","-pix_fmt","yuv420p",str(source)],check=True,timeout=30)
            app=create_app(folder,"test-commercial-password")
            c=app.test_client()
            csrf=c.get("/api/session").json["csrf"]
            csrf=c.post("/api/login",json={"username":"admin","password":"test-commercial-password"},headers={"X-CSRF-Token":csrf}).json["csrf"]
            h={"X-CSRF-Token":csrf}
            result=c.post("/api/commercials",data={"video":(io.BytesIO(source.read_bytes()),"sample.mp4")},headers=h)
            self.assertEqual(result.status_code,202)
            ident=result.json["id"]
            for _ in range(200):
                item=c.get("/api/commercials").json["items"][0]
                if item["status"]=="error" or item["status"]=="ready" and all(v["status"] in ("ready","error") for v in item["variants"].values()) and not (Path(folder)/"commercials"/(ident+".upload")).exists(): break
                time.sleep(.1)
            self.assertEqual(item["status"],"ready",item.get("error"))
            self.assertEqual(item["duration"],2)
            self.assertFalse(item["enabled"])
            self.assertEqual(c.put("/api/commercials/"+ident,json={"enabled":True},headers=h).status_code,200)
            media="/api/commercials/media/"+ident+"/"+item["sha256"]
            with c.get(media,headers={"Range":"bytes=0-63"}) as response:
                self.assertEqual(response.status_code,206)
                self.assertEqual(len(response.data),64)
            self.assertEqual(c.get("/api/commercials/media/"+ident+"/"+"0"*64).status_code,404)
            self.assertEqual(c.post("/api/commercials/play",json={"id":ident},headers=h).status_code,200)
            next_item=c.get("/api/state").json["commercials"]["next"]
            self.assertEqual(next_item["id"],ident)
            with patch("commercials.now",return_value=next_item["started_at"]):
                self.assertEqual(c.get("/api/state").json["commercials"]["active"]["id"],ident)
            self.assertEqual(c.delete("/api/commercials/"+ident,headers=h).status_code,200)
            self.assertEqual(c.get(media).status_code,404)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg not installed")
    def test_video_with_longer_audio_track_converts(self):
        # The container duration includes audio after the video ends. A video-only
        # transcode must validate against the video stream, not the audio tail.
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/"audio-tail.mp4"
            subprocess.run(["ffmpeg","-v","error",
                "-f","lavfi","-i","color=c=blue:s=320x180:r=24:d=2",
                "-f","lavfi","-i","sine=frequency=440:duration=5",
                "-map","0:v:0","-map","1:a:0","-c:v","libx264",
                "-threads","1","-c:a","aac",str(source)],check=True,timeout=30)
            from commercials import PROFILES
            self.assertIn("1080p",PROFILES)
            app=create_app(folder,"test-commercial-password")
            c=app.test_client()
            csrf=c.get("/api/session").json["csrf"]
            csrf=c.post("/api/login",json={"username":"admin","password":"test-commercial-password"},
                headers={"X-CSRF-Token":csrf}).json["csrf"]
            result=c.post("/api/commercials",data={"video":(io.BytesIO(source.read_bytes()),"audio-tail.mp4")},
                headers={"X-CSRF-Token":csrf})
            self.assertEqual(result.status_code,202)
            ident=result.json["id"]
            for _ in range(300):
                item=next(i for i in c.get("/api/commercials").json["items"] if i["id"]==ident)
                if item["status"] in ("ready","error"):
                    break
                time.sleep(.1)
            self.assertEqual(item["status"],"ready",item.get("error"))
            self.assertEqual(item["duration"],2)

    def test_encoding_progress(self):
        self.assertEqual(encoding_progress({"out_time_us":"50000000","speed":"2x"},100),{"phase":"encoding","percent":50,"eta_seconds":25})
        self.assertEqual(encoding_progress({"out_time_us":"100000000","speed":"2x"},100)["percent"],99)
        self.assertIsNone(encoding_progress({"out_time_us":"N/A"},100))
        self.assertIsNone(encoding_progress({"out_time_us":"1000000","speed":"nan"},100)["eta_seconds"])
        self.assertEqual(encoding_progress({"out_time_us":"-1","speed":"0x"},100)["percent"],0)

    @unittest.skipUnless(shutil.which("ffmpeg"),"FFmpeg not installed")
    def test_encoder_reports_actual_progress(self):
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/"out.mp4"
            reports=[]
            run_encoder(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=size=160x90:rate=24","-t","2","-c:v","libx264","-threads","1",str(target)],2,30,reports.append)
            self.assertTrue(target.is_file())
            self.assertTrue(reports)
            self.assertGreater(reports[-1]["percent"],90)
            self.assertLessEqual(max(r["percent"] for r in reports),99)
            with self.assertRaises(subprocess.CalledProcessError):
                run_encoder(["ffmpeg","-v","error","-i",str(target)+".missing",str(target)],2,30,reports.append)
