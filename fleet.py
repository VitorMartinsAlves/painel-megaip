"""Device enrollment and deterministic per-output signage schedules."""
import hashlib
import hmac
import json
import re
import time
from contextlib import closing
from flask import abort, jsonify, request, send_from_directory
from diagnostics import local_address
from commercials import ad_eligible

HEX32=re.compile(r"[0-9a-f]{32}\Z")
HEX64=re.compile(r"[0-9a-f]{64}\Z")
MAX_DEVICES=100
MAX_OUTPUTS=16
STALE=45

def valid_id(value, pattern=HEX32):
    return isinstance(value,str) and bool(pattern.fullmatch(value))

def playlist(rows, ids, anchor, clock, interval):
    lookup={r["id"]:r for r in rows if r["status"]=="ready" and (not interval or ad_eligible(r))}
    items=[lookup[i] for i in ids if i in lookup]
    def clip(row,start):
        return {k:row[k] for k in ("id","title","sha256","size","duration")} | {"started_at":start,"ends_at":start+row["duration"]}
    empty={"active":None,"next":None}
    if not items: return empty
    if interval:
        cycle=max(0,(clock-anchor)//interval)
        start=anchor+cycle*interval
        current=clip(items[cycle%len(items)],start)
        if clock<anchor:return {"active":None,"next":current}
        return {"active":current if clock<current["ends_at"] else None,"next":clip(items[(cycle+1)%len(items)],start+interval)}
    total=sum(i["duration"] for i in items)
    def normal_clip(row,start):
        return {**clip(row,start),"loop":True} if len(items)==1 else clip(row,start)
    if clock<anchor:return {"active":None,"next":normal_clip(items[0],anchor)}
    start=anchor+((clock-anchor)//total)*total
    for index,item in enumerate(items):
        current=normal_clip(item,start)
        if clock<current["ends_at"]:
            return {"active":current,"next":normal_clip(items[(index+1)%len(items)],current["ends_at"])}
        start=current["ends_at"]
    return empty

def register_fleet(app,db,authorized,csrf):
    with closing(db()) as con,con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS fleet_devices(id TEXT PRIMARY KEY,secret TEXT NOT NULL,hostname TEXT NOT NULL,name TEXT NOT NULL,kind TEXT NOT NULL,approved INTEGER NOT NULL DEFAULT 0,last_seen INTEGER NOT NULL,outputs TEXT NOT NULL,site TEXT NOT NULL DEFAULT '');
        CREATE TABLE IF NOT EXISTS fleet_rules(target TEXT PRIMARY KEY,normal TEXT NOT NULL,ads TEXT NOT NULL,interval_seconds INTEGER NOT NULL,anchor INTEGER NOT NULL);
        """)
    with closing(db()) as con,con:
        if "include_common" not in {r["name"] for r in con.execute("PRAGMA table_info(fleet_rules)")}:
            con.execute("ALTER TABLE fleet_rules ADD COLUMN include_common INTEGER NOT NULL DEFAULT 0")
    with closing(db()) as con,con:
        cols={r["name"] for r in con.execute("PRAGMA table_info(fleet_devices)")}
        if "reports" not in cols: con.execute("ALTER TABLE fleet_devices ADD COLUMN reports TEXT NOT NULL DEFAULT '{}'")
        if "player_version" not in cols: con.execute("ALTER TABLE fleet_devices ADD COLUMN player_version INTEGER NOT NULL DEFAULT 1")
    def get_devices(con):
        return [dict(r) for r in con.execute("SELECT * FROM fleet_devices ORDER BY name,id")]
    def public_device(r):
        return {k:r[k] for k in ("id","hostname","name","kind","site")} | {"approved":bool(r["approved"]),"online":int(time.time())-r["last_seen"]<=STALE,"last_seen":r["last_seen"],"outputs":json.loads(r["outputs"]),"reports":json.loads(r["reports"]),"player_version":r["player_version"]}
    def resolved(con,device,output,clock):
        # A rule is an explicit override, including an empty playlist.
        rules={r["target"]:dict(r) for r in con.execute("SELECT * FROM fleet_rules")}
        keys=[device["id"]+"/"+output,device["id"]]
        if device["kind"]=="wall":keys.append("wall-default")
        if device["site"]:keys.append("site:"+device["site"])
        keys.append("common")
        chosen=next((rules[k] for k in keys if k in rules),None)
        if not chosen:return None
        rows=[dict(r) for r in con.execute("SELECT * FROM commercials WHERE status='ready'")]
        ad_ids=json.loads(chosen["ads"])
        if chosen["target"]!="common" and chosen["include_common"] and "common" in rules:
            ad_ids=list(dict.fromkeys(json.loads(rules["common"]["ads"])+ad_ids))
        ads=playlist(rows,ad_ids,chosen["anchor"],clock,chosen["interval_seconds"])
        normal=playlist(rows,json.loads(chosen["normal"]) if device["kind"]!="wall" else [],chosen["anchor"],clock,0)
        # Ads take precedence. Normal playback uses its independent wall clock;
        # after the interruption it resumes the current scheduled position.
        if ads["active"]:return ads
        if not normal["active"] and ads["next"] and (not normal["next"] or ads["next"]["started_at"]<=normal["next"]["started_at"]):return {"active":None,"next":ads["next"]}
        if normal["active"] and ads["next"] and normal["active"]["ends_at"]>ads["next"]["started_at"]:
            normal["next"]=ads["next"]
        return normal
    @app.post("/api/fleet/checkin")
    def fleet_checkin():
        if not local_address(request.remote_addr):abort(403)
        if request.content_length is None or not 0<request.content_length<=16384:abort(413)
        d=request.get_json(silent=True)
        if not isinstance(d,dict):abort(400)
        ident=d.get("id");secret=d.get("secret");host=d.get("hostname");kind=d.get("kind");outputs=d.get("outputs")
        if not valid_id(ident) or not valid_id(secret,HEX64) or not isinstance(host,str) or not 1<=len(host)<=100 or kind not in ("wall","standalone") or not isinstance(outputs,list) or len(outputs)>MAX_OUTPUTS:abort(400)
        seen=set()
        for o in outputs:
            if not isinstance(o,dict) or not valid_id(o.get("id")) or o["id"] in seen or not isinstance(o.get("name"),str) or not 1<=len(o["name"])<=100 or any(type(o.get(k)) is not int or not 100<=o[k]<=8192 for k in ("width","height")):abort(400)
            seen.add(o["id"])
        version=d.get("player_version",1)
        reports=d.get("reports",{})
        if type(version) is not int or not 1<=version<=100 or not isinstance(reports,dict) or len(reports)>MAX_OUTPUTS:abort(400)
        clean={}
        for key,value in reports.items():
            if key not in seen or not isinstance(value,dict):abort(400)
            state=value.get("state")
            if not isinstance(state,str) or not re.fullmatch(r"idle|no-program|waiting|downloading|starting|playing|finished|interrupted|watchdog|launch-error|cache-error|invalid-media|unknown|exit-[0-9A-F]{8}",state):abort(400)
            media=value.get("media")
            if media is not None and not valid_id(media):abort(400)
            clean[key]={"state":state,"media":media}
        digest=hashlib.sha256(secret.encode()).hexdigest()
        clock=int(time.time())
        with closing(db()) as con,con:
            con.execute("BEGIN IMMEDIATE")
            r=con.execute("SELECT * FROM fleet_devices WHERE id=?",(ident,)).fetchone()
            if r is None:
                if con.execute("SELECT COUNT(*) FROM fleet_devices").fetchone()[0]>=MAX_DEVICES:abort(409)
                con.execute("INSERT INTO fleet_devices(id,secret,hostname,name,kind,last_seen,outputs) VALUES(?,?,?,?,?,?,?)",(ident,digest,host,host,kind,clock,json.dumps(outputs)))
                r=con.execute("SELECT * FROM fleet_devices WHERE id=?",(ident,)).fetchone()
            elif not hmac.compare_digest(r["secret"],digest) or r["kind"]!=kind:abort(403)
            else:
                con.execute("UPDATE fleet_devices SET last_seen=?,hostname=?,outputs=? WHERE id=?",(clock,host,json.dumps(outputs),ident))
            con.execute("UPDATE fleet_devices SET reports=?,player_version=? WHERE id=?",(json.dumps(clean),version,ident))
            manifests={}
            if r["approved"]:
                for output in (["wall"] if kind=="wall" else sorted(seen)):
                    m=resolved(con,r,output,clock)
                    if m is not None:manifests[output]=m
        return jsonify(approved=bool(r["approved"]),manifests=manifests,server_time=clock)
    @app.get("/api/fleet")
    def fleet_list():
        authorized()
        with closing(db()) as con:
            devices=[]
            for r in get_devices(con):
                device=public_device(r)
                device["effective"]={}
                if r["approved"]:
                    for output in (["wall"] if r["kind"]=="wall" else [o["id"] for o in device["outputs"]]):
                        device["effective"][output]=resolved(con,r,output,int(time.time()))
                devices.append(device)
            return jsonify(devices=devices,rules=[{**dict(r),"normal":json.loads(r["normal"]),"ads":json.loads(r["ads"])} for r in con.execute("SELECT * FROM fleet_rules ORDER BY target")])
    @app.put("/api/fleet/devices/<ident>")
    def fleet_edit(ident):
        authorized();csrf()
        d=request.get_json(silent=True)
        if not isinstance(d,dict):abort(400)
        name=d.get("name");site=d.get("site","");approved=d.get("approved")
        if not isinstance(name,str) or not 1<=len(name.strip())<=100 or not isinstance(site,str) or len(site)>60 or type(approved) is not bool:abort(400)
        with closing(db()) as con,con:
            if not con.execute("UPDATE fleet_devices SET name=?,site=?,approved=? WHERE id=?",(name.strip(),site.strip(),int(approved),ident)).rowcount:abort(404)
        return jsonify(ok=True)
    @app.put("/api/fleet/rules")
    def fleet_rule():
        authorized();csrf()
        d=request.get_json(silent=True)
        if not isinstance(d,dict):abort(400)
        target=d.get("target");normal=d.get("normal");ads=d.get("ads");interval=d.get("interval_seconds")
        include=d.get("include_common",False)
        if type(include) is not bool:abort(400)
        if not isinstance(target,str) or len(target)>100 or type(interval) is not int or not 180<=interval<=14400 or any(not isinstance(x,list) or len(x)>30 or any(not valid_id(i) for i in x) or len(set(x))!=len(x) for x in (normal,ads)):abort(400)
        with closing(db()) as con,con:
            con.execute("BEGIN IMMEDIATE")
            devices=get_devices(con)
            targets={"common","wall-default"}
            for r in devices:
                if r["site"]:targets.add("site:"+r["site"])
                targets.add(r["id"])
                if r["kind"]=="standalone":targets.update(r["id"]+"/"+o["id"] for o in json.loads(r["outputs"]))
            if target not in targets:abort(400)
            if target=="wall-default" and normal:return jsonify(error="O telão mantém os indicadores como conteúdo padrão."),400
            ready={r["id"]:dict(r) for r in con.execute("SELECT * FROM commercials WHERE status='ready'")}
            if not set(normal+ads)<=ready.keys():abort(400)
            if any(not ad_eligible(ready[i]) for i in ads):
                return jsonify(error="A lista de comerciais aceita somente mídias do tipo Comercial, até 120 segundos."),400
            clock=int(time.time())+15
            con.execute("INSERT INTO fleet_rules VALUES(?,?,?,?,?,?) ON CONFLICT(target) DO UPDATE SET normal=excluded.normal,ads=excluded.ads,interval_seconds=excluded.interval_seconds,anchor=excluded.anchor,include_common=excluded.include_common",(target,json.dumps(normal),json.dumps(ads),interval,clock,int(include)))
        return jsonify(ok=True)
    @app.delete("/api/fleet/rules")
    def fleet_rule_delete():
        authorized();csrf()
        d=request.get_json(silent=True)
        if not isinstance(d,dict) or not isinstance(d.get("target"),str):abort(400)
        with closing(db()) as con,con:con.execute("DELETE FROM fleet_rules WHERE target=?",(d["target"],))
        return jsonify(ok=True)
    @app.get("/api/fleet/preview/<ident>/<output>")
    def fleet_preview(ident,output):
        authorized()
        with closing(db()) as con:
            r=con.execute("SELECT * FROM fleet_devices WHERE id=?",(ident,)).fetchone()
            if not r or not r["approved"] or r["kind"]!="standalone" or output not in {o["id"] for o in json.loads(r["outputs"])}:abort(404)
            clock=int(time.time())
            return jsonify(manifest=resolved(con,r,output,clock) or {"active":None,"next":None},server_time=clock)

    @app.get("/fleet-display/<ident>/<output>")
    def fleet_display(ident,output):
        authorized()
        with closing(db()) as con:
            r=con.execute("SELECT * FROM fleet_devices WHERE id=?",(ident,)).fetchone()
            if not r or not r["approved"] or r["kind"]!="standalone" or output not in {o["id"] for o in json.loads(r["outputs"])}:abort(404)
        return send_from_directory(app.static_folder,"fleet-display.html")

    def wall_manifest(ident=None):
        if ident is None:
            # Compatibility with the installed wall player and the original /display pages.
            # Only an explicit wall rule overrides the legacy rotation here.
            with closing(db()) as con:
                if not con.execute("SELECT 1 FROM fleet_rules WHERE target='wall-default'").fetchone():return None
                return resolved(con,{"id":"wall-default","kind":"wall","site":""},"wall",int(time.time()))
        authorized()
        with closing(db()) as con:
            r=con.execute("SELECT * FROM fleet_devices WHERE id=?",(ident,)).fetchone()
            if not r or not r["approved"] or r["kind"]!="wall":abort(404)
            return resolved(con,r,"wall",int(time.time()))
    return wall_manifest
