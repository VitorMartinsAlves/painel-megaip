"""Device enrollment and deterministic per-output signage schedules."""
import hashlib
import hmac
import json
import re
import time
from contextlib import closing
from flask import abort, jsonify, request, send_from_directory
from diagnostics import local_address, clean_video
from commercials import PROFILES, variant_rows, select_profile, clip_metadata, ad_eligible, MAX_ITEMS, MAX_NORMAL_DURATION, MAX_NORMAL_MEDIA

HEX32=re.compile(r"[0-9a-f]{32}\Z")
HEX64=re.compile(r"[0-9a-f]{64}\Z")
MAX_DEVICES=100
MAX_OUTPUTS=16
STALE=45

def valid_id(value, pattern=HEX32):
    return isinstance(value,str) and bool(pattern.fullmatch(value))

UPDATE_STATES={"waiting","disabled","deferred","checking","downloading","verifying","preflight","staged","applying","current","blocked","error"}
UPDATE_REASONS={"config-disabled","custom-config","wrong-executable","untrusted-server","offline","playback","worker","manifest","local-hash","failed-marker","previous-failure","download","integrity","write-stage","preflight","preflight-timeout","preflight-rejected","launch-helper"}
UPDATE_RESULTS={"current","blocked","error","staged","applying"}
UPDATE_OUTCOMES={"applied","rolled-back","not-applied","rollback-error"}

def clean_update_report(value):
    # Optional telemetry must never prevent an otherwise valid schedule check-in.
    # Only fixed vocabulary, bounded scalar values and an optional outcome are stored.
    if not isinstance(value,dict):return None
    def enum(v,values):return v is None or isinstance(v,str) and v in values
    def timestamp(v):return v is None or type(v) is int and 0<=v<=4102444800
    def error(v):return v is None or isinstance(v,str) and bool(re.fullmatch(r"[A-Za-z0-9_. ()-]{1,120}",v))
    def hash_value(v):return v is None or valid_id(v,HEX64)
    state=value.get("state")
    if not isinstance(state,str) or state not in UPDATE_STATES:return None
    fields={"state":state}
    for key,validator in (("reason",lambda v:enum(v,UPDATE_REASONS)),("last_check",timestamp),("next_check",timestamp),("target",hash_value),("error",error),("last_result",lambda v:enum(v,UPDATE_RESULTS)),("last_reason",lambda v:enum(v,UPDATE_REASONS)),("last_error",error)):
        v=value.get(key)
        if not validator(v):return None
        fields[key]=v
    outcome=value.get("outcome")
    fields["outcome"]=None
    if outcome is not None:
        if not isinstance(outcome,dict):return None
        result,target,at,detail=(outcome.get(k) for k in ("result","target","at","error"))
        if not isinstance(result,str) or result not in UPDATE_OUTCOMES or not valid_id(target,HEX64) or at is None or not timestamp(at) or not error(detail):return None
        fields["outcome"]={"result":result,"target":target,"at":at,"error":detail}
    return fields

def playlist(rows, ids, anchor, clock, interval, indicator_seconds=0, profiles=None, variants=None):
    lookup={r["id"]:r for r in rows if r["status"]=="ready" and (not interval or ad_eligible(r))}
    items=[select_profile(lookup[i],variants or {},(profiles or {}).get(i)) for i in ids if i in lookup]
    items=[i for i in items if i is not None]
    def clip(row,start):
        return {k:row[k] for k in ("id","title","sha256","size","duration")} | {"started_at":start,"ends_at":start+row["duration"],**clip_metadata(row)}
    empty={"active":None,"next":None}
    if not items: return empty
    if interval:
        cycle=max(0,(clock-anchor)//interval)
        start=anchor+cycle*interval
        current=clip(items[cycle%len(items)],start)
        if clock<anchor:return {"active":None,"next":current}
        return {"active":current if clock<current["ends_at"] else None,"next":clip(items[(cycle+1)%len(items)],start+interval)}
    total=sum(i["duration"]+indicator_seconds for i in items)
    def normal_clip(row,start):
        return {**clip(row,start),"loop":True,"loop_anchor":anchor} if len(items)==1 and not indicator_seconds else clip(row,start)
    if clock<anchor:return {"active":None,"next":normal_clip(items[0],anchor+indicator_seconds)}
    start=anchor+((clock-anchor)//total)*total
    for index,item in enumerate(items):
        current=normal_clip(item,start+indicator_seconds)
        if clock<current["started_at"]:return {"active":None,"next":current}
        if clock<current["ends_at"]:
            return {"active":current,"next":normal_clip(items[(index+1)%len(items)],current["ends_at"]+indicator_seconds)}
        start=current["ends_at"]
    return empty

def wall_playlist(rows, ids, anchor, clock, indicator_seconds, profiles=None, variants=None):
    # Keep a short rolling look-ahead so clips shorter than the polling
    # interval do not disappear between HTTP responses.
    result=playlist(rows,ids,anchor,clock,0,indicator_seconds,profiles,variants)
    next_clip=result["next"]
    if not next_clip or next_clip.get("loop"):return result
    queue=[]
    for _ in range(12):
        if not next_clip:break
        queue.append(next_clip)
        next_clip=playlist(rows,ids,anchor,next_clip["ends_at"],0,indicator_seconds,profiles,variants)["next"]
        # Without indicator gaps, at the exact end the following clip is active.
        if not indicator_seconds:
            next_clip=playlist(rows,ids,anchor,queue[-1]["ends_at"],0,0,profiles,variants)["active"]
    return {**result,"queue":queue}

def register_fleet(app,db,authorized,csrf):
    with closing(db()) as con,con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS fleet_devices(id TEXT PRIMARY KEY,secret TEXT NOT NULL,hostname TEXT NOT NULL,name TEXT NOT NULL,kind TEXT NOT NULL,approved INTEGER NOT NULL DEFAULT 0,last_seen INTEGER NOT NULL,outputs TEXT NOT NULL,site TEXT NOT NULL DEFAULT '');
        CREATE TABLE IF NOT EXISTS fleet_rules(target TEXT PRIMARY KEY,normal TEXT NOT NULL,ads TEXT NOT NULL,interval_seconds INTEGER NOT NULL,anchor INTEGER NOT NULL);
        """)
    with closing(db()) as con,con:
        if "include_common" not in {r["name"] for r in con.execute("PRAGMA table_info(fleet_rules)")}:
            con.execute("ALTER TABLE fleet_rules ADD COLUMN include_common INTEGER NOT NULL DEFAULT 0")
        if "wall_mode" not in {r["name"] for r in con.execute("PRAGMA table_info(fleet_rules)")}:
            con.execute("ALTER TABLE fleet_rules ADD COLUMN wall_mode TEXT NOT NULL DEFAULT 'legacy'")
        for name in ("normal_profiles","ads_profiles"):
            if name not in {r["name"] for r in con.execute("PRAGMA table_info(fleet_rules)")}:
                con.execute("ALTER TABLE fleet_rules ADD COLUMN "+name+" TEXT NOT NULL DEFAULT '{}'")
    with closing(db()) as con,con:
        cols={r["name"] for r in con.execute("PRAGMA table_info(fleet_devices)")}
        if "reports" not in cols: con.execute("ALTER TABLE fleet_devices ADD COLUMN reports TEXT NOT NULL DEFAULT '{}'")
        if "player_version" not in cols: con.execute("ALTER TABLE fleet_devices ADD COLUMN player_version INTEGER NOT NULL DEFAULT 1")
        if "player_sha256" not in cols: con.execute("ALTER TABLE fleet_devices ADD COLUMN player_sha256 TEXT")
        if "updater" not in cols: con.execute("ALTER TABLE fleet_devices ADD COLUMN updater TEXT")
    def get_devices(con):
        return [dict(r) for r in con.execute("SELECT * FROM fleet_devices ORDER BY name,id")]
    def public_device(r):
        return {k:r[k] for k in ("id","hostname","name","kind","site")} | {"approved":bool(r["approved"]),"online":int(time.time())-r["last_seen"]<=STALE,"last_seen":r["last_seen"],"outputs":json.loads(r["outputs"]),"reports":json.loads(r["reports"]),"player_version":r["player_version"],"player_sha256":r["player_sha256"],"updater":json.loads(r["updater"]) if r["updater"] else None}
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
        variants=variant_rows(con)
        normal_profiles=json.loads(chosen["normal_profiles"])
        ads_profiles=json.loads(chosen["ads_profiles"])
        if device["kind"]=="wall" and chosen["wall_mode"]!="legacy":
            mode=chosen["wall_mode"]
            if mode=="indicators":return {"active":None,"next":None}
            return wall_playlist(rows,json.loads(chosen["normal"]),chosen["anchor"],clock,
                            chosen["interval_seconds"] if mode=="mixed" else 0,normal_profiles,variants)
        ad_ids=json.loads(chosen["ads"])
        if chosen["target"]!="common" and chosen["include_common"] and "common" in rules:
            common_ids=json.loads(rules["common"]["ads"])
            common_profiles=json.loads(rules["common"]["ads_profiles"])
            ads_profiles={**{k:v for k,v in ads_profiles.items() if k not in common_ids},**common_profiles}
            ad_ids=list(dict.fromkeys(common_ids+ad_ids))
        ads=playlist(rows,ad_ids,chosen["anchor"],clock,chosen["interval_seconds"],profiles=ads_profiles,variants=variants)
        normal=playlist(rows,json.loads(chosen["normal"]) if device["kind"]!="wall" else [],chosen["anchor"],clock,0,profiles=normal_profiles,variants=variants)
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
        # Optional for compatibility: each check-in describes the currently running
        # player. Missing hash clears previous data, e.g. after an older rollback.
        player_hash=d.get("player_sha256")
        if player_hash is not None and not valid_id(player_hash,HEX64):abort(400)
        update_report=clean_update_report(d.get("updater"))
        reports=d.get("reports",{})
        if type(version) is not int or not 1<=version<=100 or not isinstance(reports,dict) or len(reports)>MAX_OUTPUTS:abort(400)
        clean={}
        for key,value in reports.items():
            if (key not in seen and not (kind=="wall" and key=="wall")) or not isinstance(value,dict):abort(400)
            state=value.get("state")
            if not isinstance(state,str) or not re.fullmatch(r"idle|no-program|waiting|downloading|starting|playing|finished|interrupted|watchdog|launch-error|cache-error|invalid-media|unknown|exit-[0-9A-F]{8}",state):abort(400)
            media=value.get("media")
            if media is not None and not valid_id(media):abort(400)
            clean[key]={"state":state,"media":media}
            performance=clean_video(value.get("performance"))
            if performance is not None:clean[key]["performance"]=performance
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
            con.execute("UPDATE fleet_devices SET reports=?,player_version=?,player_sha256=?,updater=? WHERE id=?",(json.dumps(clean),version,player_hash,json.dumps(update_report) if update_report else None,ident))
            manifests={}
            if r["approved"]:
                for output in (["wall"] if kind=="wall" else sorted(seen)):
                    m=resolved(con,r,output,clock)
                    if m is not None:manifests[output]=m
        return jsonify(approved=bool(r["approved"]),manifests=manifests,server_time=clock)
    @app.get("/api/fleet")
    def fleet_list():
        authorized("screens.read", "schedule.read", "preview.read", "diagnostics.read")
        with closing(db()) as con:
            devices=[]
            for r in get_devices(con):
                device=public_device(r)
                if not app.config["ACCESS_HAS"]("diagnostics.read"):
                    device["updater"]=None
                    for report in device["reports"].values():report.pop("performance",None)
                device["effective"]={}
                if r["approved"]:
                    for output in (["wall"] if r["kind"]=="wall" else [o["id"] for o in device["outputs"]]):
                        device["effective"][output]=resolved(con,r,output,int(time.time()))
                devices.append(device)
            return jsonify(devices=devices,available_player_sha256=app.config.get("PLAYER_BINARY_SHA256"),rules=[{**dict(r),"normal":json.loads(r["normal"]),"ads":json.loads(r["ads"]),"normal_profiles":json.loads(r["normal_profiles"]),"ads_profiles":json.loads(r["ads_profiles"])} for r in con.execute("SELECT * FROM fleet_rules ORDER BY target")])
    @app.put("/api/fleet/devices/<ident>")
    def fleet_edit(ident):
        authorized("screens.write");csrf()
        d=request.get_json(silent=True)
        if not isinstance(d,dict):abort(400)
        name=d.get("name");site=d.get("site","");approved=d.get("approved")
        if not isinstance(name,str) or not 1<=len(name.strip())<=100 or not isinstance(site,str) or len(site)>60 or type(approved) is not bool:abort(400)
        with closing(db()) as con,con:
            if not con.execute("UPDATE fleet_devices SET name=?,site=?,approved=? WHERE id=?",(name.strip(),site.strip(),int(approved),ident)).rowcount:abort(404)
        return jsonify(ok=True)
    @app.put("/api/fleet/rules")
    def fleet_rule():
        authorized("schedule.write");csrf()
        d=request.get_json(silent=True)
        if not isinstance(d,dict):abort(400)
        target=d.get("target");normal=d.get("normal");ads=d.get("ads");interval=d.get("interval_seconds")
        include=d.get("include_common",False)
        mode=d.get("wall_mode","legacy")
        if not isinstance(mode,str) or mode not in ("legacy","indicators","mixed","media") or type(include) is not bool:abort(400)
        if not isinstance(target,str) or len(target)>100 or type(interval) is not int or not (10 if mode=="mixed" else 180)<=interval<=14400 or any(not isinstance(x,list) or len(x)>MAX_ITEMS or any(not valid_id(i) for i in x) or len(set(x))!=len(x) for x in (normal,ads)):abort(400)
        normal_profiles=d.get("normal_profiles",{})
        ads_profiles=d.get("ads_profiles",{})
        for selected,ids in ((normal_profiles,normal),(ads_profiles,ads)):
            if not isinstance(selected,dict) or not set(selected)<=set(ids) or any(not isinstance(v,str) or v not in PROFILES for v in selected.values()):
                return jsonify(error="Perfil de qualidade inválido."),400
        with closing(db()) as con,con:
            con.execute("BEGIN IMMEDIATE")
            devices=get_devices(con)
            targets={"common","wall-default"}
            for r in devices:
                if r["site"]:targets.add("site:"+r["site"])
                targets.add(r["id"])
                if r["kind"]=="standalone":targets.update(r["id"]+"/"+o["id"] for o in json.loads(r["outputs"]))
            if target not in targets:abort(400)
            is_wall=target=="wall-default" or any(r["id"]==target and r["kind"]=="wall" for r in devices)
            if mode!="legacy":
                if not is_wall or ads or include or (mode=="indicators" and normal) or (mode!="indicators" and not normal):
                    return jsonify(error="Selecione um modo e uma sequência de mídias válidos para o telão."),400
            elif target=="wall-default" and normal:
                return jsonify(error="Escolha o modo de programação do telão para exibir mídias continuamente."),400
            ready={r["id"]:dict(r) for r in con.execute("SELECT * FROM commercials WHERE status='ready'")}
            if not set(normal+ads)<=ready.keys():abort(400)
            variants=variant_rows(con)
            for selected in (normal_profiles,ads_profiles):
                if any(select_profile(ready[k],variants,v) is None for k,v in selected.items()):
                    return jsonify(error="A versão selecionada ainda não está disponível."),409
            if mode!="legacy" and any(not 1<=ready[i]["duration"]<=MAX_NORMAL_DURATION or not 0<ready[i]["size"]<MAX_NORMAL_MEDIA for i in normal):
                return jsonify(error="Mídia incompatível com a programação do telão."),400
            if any(not ad_eligible(ready[i]) for i in ads):
                return jsonify(error="A lista de comerciais aceita somente mídias do tipo Comercial, até 120 segundos."),400
            clock=int(time.time())+15
            con.execute("INSERT INTO fleet_rules(target,normal,ads,interval_seconds,anchor,include_common,wall_mode,normal_profiles,ads_profiles) VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(target) DO UPDATE SET normal=excluded.normal,ads=excluded.ads,interval_seconds=excluded.interval_seconds,anchor=excluded.anchor,include_common=excluded.include_common,wall_mode=excluded.wall_mode,normal_profiles=excluded.normal_profiles,ads_profiles=excluded.ads_profiles",(target,json.dumps(normal),json.dumps(ads),interval,clock,int(include),mode,json.dumps(normal_profiles),json.dumps(ads_profiles)))
        return jsonify(ok=True)
    @app.delete("/api/fleet/rules")
    def fleet_rule_delete():
        authorized("schedule.write");csrf()
        d=request.get_json(silent=True)
        if not isinstance(d,dict) or not isinstance(d.get("target"),str):abort(400)
        with closing(db()) as con,con:con.execute("DELETE FROM fleet_rules WHERE target=?",(d["target"],))
        return jsonify(ok=True)
    @app.get("/api/fleet/preview/<ident>/<output>")
    def fleet_preview(ident,output):
        authorized("preview.read", "schedule.read")
        with closing(db()) as con:
            r=con.execute("SELECT * FROM fleet_devices WHERE id=?",(ident,)).fetchone()
            if not r or not r["approved"] or r["kind"]!="standalone" or output not in {o["id"] for o in json.loads(r["outputs"])}:abort(404)
            clock=int(time.time())
            return jsonify(manifest=resolved(con,r,output,clock) or {"active":None,"next":None},server_time=clock)

    @app.get("/fleet-display/<ident>/<output>")
    def fleet_display(ident,output):
        authorized("preview.read", "schedule.read")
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
        authorized("preview.read", "schedule.read")
        with closing(db()) as con:
            r=con.execute("SELECT * FROM fleet_devices WHERE id=?",(ident,)).fetchone()
            if not r or not r["approved"] or r["kind"]!="wall":abort(404)
            return resolved(con,r,"wall",int(time.time()))
    return wall_manifest
