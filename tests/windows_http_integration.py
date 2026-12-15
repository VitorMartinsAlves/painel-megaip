"""Publish over real HTTP and let the compiled Windows player decode the response."""
import json
import os
import subprocess
import sys
import tempfile
import threading
import urllib.request
import http.cookiejar
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import create_app
from werkzeug.serving import make_server

with tempfile.TemporaryDirectory() as folder:
    server = make_server("127.0.0.1", 0, create_app(folder, "integration-password-123"))
    url = f"http://127.0.0.1:{server.server_port}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def request(path, data=None, method="GET", token=""):
        req = urllib.request.Request(url+path, data=None if data is None else json.dumps(data).encode(),
            headers={"Content-Type":"application/json","X-CSRF-Token":token}, method=method)
        with client.open(req, timeout=5) as response:
            return json.load(response)
    try:
        token = request("/api/session")["csrf"]
        token = request("/api/login", {"password":"integration-password-123"}, "POST", token)["csrf"]
        state = request("/api/state")
        state["data"]["months"][0]["installed"] = 896
        request("/api/state", {"version":state["version"],"data":state["data"]}, "PUT", token)
        exe = Path(__file__).resolve().parents[1]/"windows"/"MegaIP.Player.exe"
        subprocess.run([str(exe), "--probe-state", url], check=True, timeout=20)
        request("/api/campaign", {"kind":"christmas","duration_minutes":1}, "PUT", token)
        subprocess.run([str(exe), "--probe-campaign", url], check=True, timeout=20)
        if os.environ.get("CAMPAIGN_MEDIA_DIR"):
            media=request("/api/state")["campaign_media"]["christmas"]
            assert media["starts"]==[0,6,19] and media["loop_seconds"]==30
            from urllib.request import urlopen
            for phase in range(3):
                with urlopen(url+"/api/campaign/media-tile/"+media["sha256"]+"/"+str(phase)+"/1",timeout=10) as response:
                    assert response.headers.get_content_type()=="image/jpeg" and response.read(2)==b"\xff\xd8"
            subprocess.run([str(exe), "--probe-media", url], check=True, timeout=90)
            stress=Path(folder)/"wall-stress.json"
            subprocess.run([str(exe), "--stress-wall", url, str(stress)], check=True, timeout=90)
            result=json.loads(stress.read_text(encoding="utf-8-sig"))
            assert result["panels"]==13 and result["pixels"]==33177600 and result["frames"]==60
            assert result["blits"]+result["fallbacks"]>=26
            print("Synthetic 13-screen stress:",result,flush=True)
            subprocess.run([str(exe), "--probe-diagnostics", url], check=True, timeout=20)
            report=request("/api/player/diagnostics")["clients"][0]["report"]
            assert report["configured"]==13 and report["protocol"]==1
            request("/api/campaign", {"kind":"christmas","duration_minutes":1}, "PUT", token)
            subprocess.run([str(exe), "--media-loop-test", url], check=True, timeout=35)
    finally:
        server.shutdown()
        thread.join(timeout=5)
        server.server_close()
