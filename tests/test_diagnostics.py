import tempfile
import unittest
from unittest.mock import patch
from app import create_app

REPORT={"protocol":1,"configured":13,"connected":13,"panels":list(range(1,14)),
        "pixels":33177600,"mode":"campaign","renderer":"gdi-bitblt","target_fps":20,
        "batch_fps":19.5,"mean_ms":3.2,"max_ms":12.0,"cpu_percent":18.5,
        "ram_mb":215,"available_mb":1024,"decode_ms":1200,"phase":1,"low_memory":False,"d3d11":"available"}

class DiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.app=create_app(self.tmp.name,"diagnostics-test-password")
        self.client=self.app.test_client()
    def login(self):
        token=self.client.get("/api/session").json["csrf"]
        self.client.post("/api/login",json={"username":"admin","password":"diagnostics-test-password"},headers={"X-CSRF-Token":token})
    def test_report_read_and_staleness(self):
        url="/api/player/diagnostics"
        before=self.client.get("/api/state").json["revision"]
        self.assertEqual(self.client.get(url).status_code,401)
        with patch("diagnostics.clock",return_value=1800000000):
            self.assertEqual(self.client.post(url,json=REPORT).status_code,204)
            self.assertEqual(self.client.post(url,json=REPORT).status_code,429)
        self.login()
        with patch("diagnostics.clock",return_value=1800000001):
            data=self.client.get(url).json["clients"][0]
            self.assertTrue(data["fresh"])
            self.assertEqual(data["report"],REPORT)
        with patch("diagnostics.clock",return_value=1800000040):
            self.assertFalse(self.client.get(url).json["clients"][0]["fresh"])
        self.assertEqual(self.client.get("/api/state").json["revision"],before)
    def test_validation_and_intranet(self):
        url="/api/player/diagnostics"
        for body in ({},{**REPORT,"panels":[1]*13},{**REPORT,"target_fps":999},{**REPORT,"cpu_percent":True},{**REPORT,"extra":"x"},{**REPORT,"mean_ms":100,"max_ms":1}):
            self.assertEqual(self.client.post(url,json=body).status_code,400)
        self.assertEqual(self.client.post(url,json=REPORT,environ_overrides={"REMOTE_ADDR":"8.8.8.8"}).status_code,403)
        self.assertEqual(self.client.post(url,json=REPORT,environ_overrides={"REMOTE_ADDR":"192.168.99.150"}).status_code,204)

    def test_native_video_telemetry(self):
        url="/api/player/diagnostics"
        native={**REPORT,"renderer":"dcomp-shared","target_fps":0,"video_frames":200,"video_skipped":2,"video_status":"playing"}
        self.assertEqual(self.client.post(url,json={**native,"video_status":"bad"}).status_code,400)
        self.assertEqual(self.client.post(url,json={**native,"video_frames":-1}).status_code,400)
        self.assertEqual(self.client.post(url,json=native).status_code,204)
        self.login()
        self.assertEqual(self.client.get(url).json["clients"][0]["report"],native)

    def test_extended_performance_is_bounded_optional(self):
        url="/api/player/diagnostics"
        native={**REPORT,"video":{"profile":"900p","width":1600,"height":900,"expected_fps":24,"fps":23.8,"frames":240,"skipped":2,"submit_mean_ms":2.0,"submit_max_ms":6.0},
            "gpu":{"renderer_engine_percent":40,"decode_engine_percent":12,"decode":"hardware-observed","dedicated_mb":None,"shared_mb":90,"renderer_cpu_percent":3.5}}
        for bad in ({**native,"video":{**native["video"],"width":50000}},
                    {**native,"gpu":{**native["gpu"],"decode_engine_percent":101}},
                    {**native,"video":{**native["video"],"submit_mean_ms":10}},
                    {**native,"gpu":{"decode":"fake"}}):
            self.assertEqual(self.client.post(url,json=bad).status_code,400)
        self.assertEqual(self.client.post(url,json=native).status_code,204)
        self.login()
        self.assertEqual(self.client.get(url).json["clients"][0]["report"],native)

    def test_continuous_player_reports_all_playback_states(self):
        url="/api/player/diagnostics"
        for i,status in enumerate(("no-program","waiting","downloading","cache-error","invalid-media","unknown","playing")):
            with patch("diagnostics.clock",return_value=1800000000+i*3):
                self.assertEqual(self.client.post(url,json={**REPORT,"video_status":status,"video_frames":1500000}).status_code,204)

    def test_event_history(self):
        url="/api/player/events"
        event={"id":"a"*32,"at":1800000000,"level":"error","component":"renderer","message":"exit-80004005"}
        body={"client":"WALL-PC","events":[event]}
        self.assertEqual(self.client.get(url).status_code,401)
        self.assertEqual(self.client.post(url,json=body,environ_overrides={"REMOTE_ADDR":"8.8.8.8"}).status_code,403)
        with patch("diagnostics.clock",return_value=1800000000):
            self.assertEqual(self.client.post(url,json={"client":"WALL-PC","events":[{**event,"message":"a"*501}]}).status_code,400)
            self.assertEqual(self.client.post(url,json=body).status_code,204)
            self.assertEqual(self.client.post(url,json=body).status_code,429)
        with patch("diagnostics.clock",return_value=1800000003):
            self.assertEqual(self.client.post(url,json=body).status_code,204)
            self.login()
            result=self.client.get(url).json["events"]
            self.assertEqual(len(result),1)
            self.assertEqual(result[0]["message"],event["message"])
            recreated=create_app(self.tmp.name,"diagnostics-test-password").test_client()
            token=recreated.get("/api/session").json["csrf"]
            recreated.post("/api/login",json={"username":"admin","password":"diagnostics-test-password"},headers={"X-CSRF-Token":token})
            self.assertEqual(len(recreated.get(url).json["events"]),1)
        with patch("diagnostics.clock",return_value=1800000000+8*86400):
            self.assertEqual(self.client.get(url).json["events"],[])
