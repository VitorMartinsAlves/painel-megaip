"""Bounded, observational wall telemetry. It cannot change indicators or campaigns."""
import ipaddress
import math
import re
import threading
import time

from flask import abort, jsonify, request

PRIVATE = tuple(ipaddress.ip_network(x) for x in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16","fc00::/7"))
MAX_CLIENTS = 16
STALE = 35
EXPIRE = 3600
clock = time.time
FIELDS = {
    "protocol","configured","connected","panels","pixels","mode","renderer",
    "target_fps","batch_fps","mean_ms","max_ms","cpu_percent","ram_mb",
    "available_mb","decode_ms","phase","low_memory","d3d11"
}

def local_address(value):
    try:
        address = ipaddress.ip_address(value)
        if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
            address = address.ipv4_mapped
        if address.is_loopback or any(address.version == n.version and address in n for n in PRIVATE):
            return str(address)
    except ValueError:
        pass
    return None

def optional_number(value, lo, hi, integer=False):
    return value is None or ((type(value) is int if integer else type(value) in (int,float)) and lo<=value<=hi and math.isfinite(value))

def clean_video(value):
    if value is None:return None
    if not isinstance(value,dict) or set(value)-{"profile","width","height","expected_fps","fps","frames","skipped","submit_mean_ms","submit_max_ms"}:return None
    if value.get("profile") not in (None,"1080p","900p","720p"):return None
    for key,lo,hi,integer in (("width",1,1920,True),("height",1,1920,True),("expected_fps",1,120,True),("fps",0,120,False),
                              ("frames",0,2147483647,True),("skipped",0,2147483647,True),("submit_mean_ms",0,3600000,False),("submit_max_ms",0,3600000,False)):
        if not optional_number(value.get(key),lo,hi,integer):return None
    if value.get("submit_mean_ms") is not None and value.get("submit_max_ms") is not None and value["submit_mean_ms"]>value["submit_max_ms"]:return None
    return value

def clean_gpu(value):
    if value is None:return None
    if not isinstance(value,dict) or set(value)-{"renderer_engine_percent","decode_engine_percent","dedicated_mb","shared_mb","renderer_cpu_percent","decode"}:return None
    if value.get("decode") not in (None,"unknown","hardware-observed"):return None
    for key,hi in (("renderer_engine_percent",100),("decode_engine_percent",100),("renderer_cpu_percent",100),("dedicated_mb",10000000),("shared_mb",10000000)):
        if not optional_number(value.get(key),0,hi):return None
    return value

def valid_report(data):
    if not isinstance(data,dict) or not FIELDS <= set(data) or set(data)-FIELDS-{"video_frames","video_skipped","video_status","video","gpu"}:
        return False
    def integer(key,lo,hi):
        return type(data[key]) is int and lo <= data[key] <= hi
    def real(key,lo,hi):
        v=data[key]
        return type(v) in (int,float) and lo<=v<=hi and math.isfinite(v)
    if not integer("protocol",1,1) or not integer("configured",1,13) or not integer("connected",0,data["configured"]):
        return False
    panels=data["panels"]
    if not isinstance(panels,list) or len(panels)!=data["connected"] or any(type(p) is not int or not 1<=p<=13 for p in panels) or len(set(panels))!=len(panels):
        return False
    if data["mode"] not in ("offline","protected","transition","campaign","indicators") or data["renderer"] not in ("gdi-bitblt","gdi-plus","mixed","idle","dcomp-shared"):
        return False
    if data["d3d11"] not in ("available","unavailable","unknown"):
        return False
    if type(data["target_fps"]) is not int or data["target_fps"] not in (0,5,10,20,24,30):
        return False
    for field in ("video_frames","video_skipped"):
        if field in data and not integer(field,0,2147483647): return False
    status=data.get("video_status")
    if status is not None and (not isinstance(status,str) or not re.fullmatch(r"idle|no-program|waiting|downloading|cache-error|invalid-media|unknown|starting|playing|finished|interrupted|watchdog|launch-error|exit-[0-9A-F]{8}",status)):
        return False
    if (data.get("video") is not None and clean_video(data["video"]) is None) or (data.get("gpu") is not None and clean_gpu(data["gpu"]) is None):return False
    return (integer("pixels",0,250000000) and integer("ram_mb",0,10000000)
            and integer("available_mb",-1,10000000) and integer("phase",-1,7)
            and real("batch_fps",0,1000) and real("mean_ms",0,3600000)
            and real("max_ms",data["mean_ms"],3600000) and real("cpu_percent",0,100)
            and real("decode_ms",0,3600000) and type(data["low_memory"]) is bool)

def register_diagnostics(app, authorized):
    # No persistence, no credentials, no raw host names, no writes to business data.
    # A private-network sender can spoof metrics; they are never used as commands.
    reports={}
    lock=threading.Lock()
    @app.post("/api/player/diagnostics")
    def report_diagnostics():
        source=local_address(request.remote_addr)
        if not source:
            abort(403)
        if request.content_length is None or not 0 < request.content_length <= 4096:
            abort(413)
        data=request.get_json(silent=True)
        if not valid_report(data):
            return jsonify(error="Telemetria inválida."),400
        now=clock()
        with lock:
            old=reports.get(source)
            if old and now-old["received_at"]<2:
                return "",429
            for key in list(reports):
                if now-reports[key]["received_at"]>EXPIRE:
                    del reports[key]
            if source not in reports and len(reports)>=MAX_CLIENTS:
                del reports[min(reports,key=lambda key:reports[key]["received_at"])]
            reports[source]={"received_at":now,"report":data}
        return "",204
    @app.get("/api/player/diagnostics")
    def read_diagnostics():
        authorized("diagnostics.read")
        now=clock()
        with lock:
            result=[{**entry,"age_seconds":max(0,round(now-entry["received_at"])),"fresh":now-entry["received_at"]<=STALE}
                    for entry in sorted(reports.values(),key=lambda entry:entry["received_at"],reverse=True)
                    if now-entry["received_at"]<=EXPIRE]
        return jsonify(clients=result,stale_after_seconds=STALE)

# Persistent, bounded event history, separate from indicators and live metrics.
def register_events(app, db, authorized):
    from contextlib import closing
    max_events = 3000
    ttl = 7 * 86400
    levels = ("info", "warn", "error")
    components = ("player", "installer", "network", "schedule", "renderer", "download", "updater", "topology")
    rates = {}
    lock = threading.Lock()
    with closing(db()) as con, con:
        con.execute("""CREATE TABLE IF NOT EXISTS player_events (
            seq INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, received_at INTEGER NOT NULL,
            at INTEGER NOT NULL, client TEXT NOT NULL, source TEXT NOT NULL,
            level TEXT NOT NULL, component TEXT NOT NULL, message TEXT NOT NULL)""")

    def prune(con, now):
        con.execute("DELETE FROM player_events WHERE received_at < ?", (now-ttl,))
        con.execute("DELETE FROM player_events WHERE seq <= (SELECT seq FROM player_events ORDER BY seq DESC LIMIT 1 OFFSET ?)", (max_events,))

    @app.post("/api/player/events")
    def post_player_events():
        source = local_address(request.remote_addr)
        if not source:
            abort(403)
        if request.content_length is None or not 0 < request.content_length <= 24576:
            abort(413)
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or set(data) != {"client", "events"}:
            abort(400)
        client, events = data["client"], data["events"]
        if not isinstance(client, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", client) or not isinstance(events, list) or not 1 <= len(events) <= 20:
            abort(400)
        now = int(clock())
        rows = []
        for event in events:
            if not isinstance(event, dict) or set(event) != {"id", "at", "level", "component", "message"}:
                abort(400)
            uid, at, level, component, message = (event[k] for k in ("id","at","level","component","message"))
            if not isinstance(uid, str) or not re.fullmatch(r"[0-9a-f]{32}", uid) or type(at) is not int or not 0 <= at <= 4102444800 or level not in levels or component not in components or not isinstance(message, str) or not 1 <= len(message) <= 500:
                abort(400)
            message = re.sub(r"[\x00-\x1f\x7f]", " ", message)
            rows.append((uid, now, at, client, source, level, component, message))
        with lock:
            if now-rates.get(source, -100) < 2:
                return "", 429
            if len(rates) >= 64:
                rates.pop(min(rates, key=rates.get))
            rates[source] = now
        with closing(db()) as con, con:
            con.executemany("INSERT OR IGNORE INTO player_events(id,received_at,at,client,source,level,component,message) VALUES (?,?,?,?,?,?,?,?)", rows)
            prune(con, now)
        return "", 204

    @app.get("/api/player/events")
    def get_player_events():
        authorized("diagnostics.read")
        now = int(clock())
        with closing(db()) as con:
            events = con.execute("SELECT * FROM player_events WHERE received_at >= ? ORDER BY seq DESC LIMIT 300", (now-ttl,)).fetchall()
        return jsonify(events=[dict(row) for row in events], retention_days=7, max_events=max_events)
