"""Publish over real HTTP and let the compiled Windows player decode the response."""
import hashlib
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

exe = Path(__file__).resolve().parents[1]/"windows"/"MegaIP.Player.exe"
# Compare against the exact executable distributed by this test server.
os.environ["PLAYER_BINARY"] = str(exe)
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
        token = request("/api/login", {"username":"admin","password":"integration-password-123"}, "POST", token)["csrf"]
        state = request("/api/state")
        state["data"]["months"][0]["installed"] = 896
        request("/api/state", {"version":state["version"],"data":state["data"]}, "PUT", token)
        subprocess.run([str(exe), "--probe-state", url], check=True, timeout=20)
        assert request("/api/state")["commercials"]["active"] is None
        subprocess.run([str(exe), "--probe-diagnostics", url], check=True, timeout=20)
        report=request("/api/player/diagnostics")["clients"][0]["report"]
        assert report["configured"]==13 and report["protocol"]==1
        for kind in ("wall","standalone"):
            subprocess.run([str(exe), "--probe-fleet", url, kind], check=True, timeout=20)
        fleet = request("/api/fleet")
        digest = hashlib.sha256(exe.read_bytes()).hexdigest()
        assert fleet["available_player_sha256"] == digest
        assert {d["kind"] for d in fleet["devices"]} == {"wall","standalone"}
        assert all(d["player_sha256"] == digest and d["online"] for d in fleet["devices"])
        assert all(d["updater"]["state"] == "waiting" for d in fleet["devices"])
        for kind in ("wall","standalone"):
            subprocess.run([str(exe), "--probe-fleet", url, kind, "--check-update"], check=True, timeout=20)
        checked = [d for d in request("/api/fleet")["devices"] if d["updater"]["state"] == "current"]
        assert {d["kind"] for d in checked} == {"wall","standalone"}
        assert all(d["updater"]["target"] == digest and d["updater"]["last_check"] and d["updater"]["next_check"] > d["updater"]["last_check"] and d["updater"]["last_result"] == "current" for d in checked)
        print("Updater checks and timestamps confirmed in both modes.")
        print("Exact running executable confirmed in wall and standalone check-ins.")
    finally:
        server.shutdown()
        thread.join(timeout=5)
        server.server_close()
