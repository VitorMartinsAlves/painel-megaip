"""Declarative campaign catalog and persistent rotation."""
import json
import re
import time
from contextlib import closing
from datetime import datetime, timezone, timedelta
from pathlib import Path
from flask import abort, jsonify, request, send_from_directory

CATALOG = Path(__file__).resolve().parent / "campaigns"
COLOR = re.compile(r"#[0-9a-fA-F]{6}")
ID = re.compile(r"[a-z0-9-]{1,40}")
COMMON = {"type", "color", "motion", "speed", "amount", "from", "until", "fade", "opacity", "font", "variant"}
FIELDS = {
    "gradient": {"color2"}, "rect": {"x","y","w","h"}, "ellipse": {"x","y","w","h"},
    "polygon": {"points"}, "text": {"x","y","text","size","w"}, "logo": {"x","y","w","h"},
    "snow": {"count","size"}, "star": {"x","y","size"},
    "glow": {"x","y","w","h"}, "ribbon": {"points","size"},
}
def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("Valor fora do intervalo.")
    return value
def numeric(value, low, high):
    if type(value) not in (int, float) or not low <= value <= high:
        raise ValueError("Coordenada ou efeito inválido.")
    return value
def validate_scene(scene):
    if not isinstance(scene,dict) or set(scene)!={"version","loop_seconds","layers"} or type(scene["version"]) is not int or scene["version"]!=1:
        raise ValueError("Versão de animação inválida.")
    integer(scene["loop_seconds"],4,120)
    layers=scene["layers"]
    if not isinstance(layers,list) or not 1<=len(layers)<=160: raise ValueError("Quantidade de camadas inválida.")
    particles=0
    for layer in layers:
        if not isinstance(layer,dict) or not isinstance(layer.get("type"),str) or layer["type"] not in FIELDS: raise ValueError("Tipo de camada inválido.")
        kind=layer["type"]
        if not FIELDS[kind]<=set(layer) or set(layer)-COMMON-FIELDS[kind]: raise ValueError("Campos de camada inválidos.")
        if kind!="logo" and not COLOR.fullmatch(str(layer.get("color",""))): raise ValueError("Cor inválida.")
        if "color2" in layer and not COLOR.fullmatch(str(layer["color2"])): raise ValueError("Cor inválida.")
        for k in ("x","y"):
            if k in layer: numeric(layer[k],-200,2200)
        for k in ("w","h","size"):
            if k in layer: numeric(layer[k],1,2000)
        if "points" in layer:
            points=layer["points"]
            if not isinstance(points,list) or not 6<=len(points)<=80 or len(points)%2: raise ValueError("Polígono inválido.")
            for v in points: numeric(v,-200,2200)
        if "text" in layer:
            v=layer["text"]
            if not isinstance(v,str) or not 1<=len(v)<=100 or any(ord(c)<32 for c in v): raise ValueError("Texto inválido.")
        if "count" in layer:
            particles+=integer(layer["count"],1,128)
            if particles>256 or layer["size"]>30: raise ValueError("Partículas demais ou muito grandes.")
        if "motion" in layer and layer["motion"] not in ("pulse","sway"): raise ValueError("Efeito inválido.")
        if "opacity" in layer: numeric(layer["opacity"],0,1)
        if "font" in layer and (kind!="text" or layer["font"] not in ("serif","sans")): raise ValueError("Fonte inválida.")
        if "variant" in layer and (kind!="logo" or layer["variant"] not in ("brand","white")): raise ValueError("Logo inválido.")
        if "from" in layer or "until" in layer or "fade" in layer:
            start=numeric(layer.get("from",0),0,scene["loop_seconds"])
            end=numeric(layer.get("until",scene["loop_seconds"]),0,scene["loop_seconds"])
            fade=numeric(layer.get("fade",0),0,6)
            if start>=end or 2*fade>end-start: raise ValueError("Janela de animação inválida.")
        if kind=="ribbon" and len(layer["points"])!=8: raise ValueError("Curva inválida.")
        if "speed" in layer: numeric(layer["speed"],.5,120)
        if "amount" in layer: numeric(layer["amount"],0,.5)
    if len(json.dumps(scene,ensure_ascii=True).encode())>24000: raise ValueError("Animação muito grande.")
    return scene
def load_catalog():
    catalog={}
    for path in sorted(CATALOG.glob("*.json")):
        obj=json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(obj,dict) or set(obj)!={"id","title","scene"} or not isinstance(obj["id"],str) or not ID.fullmatch(obj["id"]) or obj["id"]=="indicators" or obj["id"] in catalog: raise ValueError("Identificador de campanha inválido.")
        if not isinstance(obj["title"],str) or not 1<=len(obj["title"])<=80: raise ValueError("Título inválido.")
        validate_scene(obj["scene"])
        catalog[obj["id"]]=obj
    return catalog
def clock():
    return int(time.time())
def scheduled_window(s,now):
    if not s["enabled"] or now<s["start_at"] or now>=s["end_at"]: return None
    start=s["start_at"]+((now-s["start_at"])//s["interval_seconds"])*s["interval_seconds"]
    end=min(start+s["duration_seconds"],s["end_at"])
    return (start,end) if start<=now<end else None
def register_campaigns(app,db,authorized,csrf):
    catalog=load_catalog()
    local=timezone(timedelta(hours=-3))
    start=int(datetime(2026,12,14,tzinfo=local).timestamp())
    end=int(datetime(2026,12,26,tzinfo=local).timestamp())
    with closing(db()) as con, con:
        con.execute("""CREATE TABLE IF NOT EXISTS campaign_schedule (
            id INTEGER PRIMARY KEY CHECK(id=1), enabled INTEGER NOT NULL, scene_id TEXT NOT NULL,
            start_at INTEGER NOT NULL,end_at INTEGER NOT NULL,interval_seconds INTEGER NOT NULL,duration_seconds INTEGER NOT NULL)""")
        con.execute("INSERT OR IGNORE INTO campaign_schedule VALUES (1,1,'christmas',?,?,900,30)",(start,end))
    def schedule(con):
        result=dict(con.execute("SELECT enabled,scene_id,start_at,end_at,interval_seconds,duration_seconds FROM campaign_schedule WHERE id=1").fetchone())
        result["enabled"]=bool(result["enabled"])
        return result
    def prefetch():
        with closing(db()) as con:
            auto=schedule(con)
        return auto['scene_id'] if auto['enabled'] and clock()<auto['end_at'] else None
    app.extensions['campaign_prefetch']=prefetch
    def effective():
        now=clock()
        with closing(db()) as con, con:
            con.execute("BEGIN")
            manual=dict(con.execute("SELECT kind,started_at,ends_at FROM campaign WHERE id=1").fetchone())
            auto=schedule(con)
        if manual["kind"] in catalog and manual["started_at"]<=now<manual["ends_at"]:
            return {**manual,"scene":catalog[manual["kind"]]["scene"],"mode":"manual"}
        window=scheduled_window(auto,now)
        if window and auto["scene_id"] in catalog:
            return {"kind":auto["scene_id"],"started_at":window[0],"ends_at":window[1],"scene":catalog[auto["scene_id"]]["scene"],"mode":"scheduled"}
        return {"kind":"indicators","started_at":0,"ends_at":0}
    @app.get("/campaign-preview")
    def campaign_preview():
        return send_from_directory(app.static_folder,"display.html")
    @app.get("/api/campaign/scenes/<scene_id>")
    def scene(scene_id):
        if scene_id not in catalog: abort(404)
        return jsonify(catalog[scene_id])
    @app.get("/api/campaign/schedule")
    def get_schedule():
        authorized()
        with closing(db()) as con:
            auto=schedule(con)
        return jsonify(schedule=auto,catalog=[{"id":v["id"],"title":v["title"]} for v in catalog.values()])
    @app.put("/api/campaign/schedule")
    def set_schedule():
        authorized()
        csrf()
        body=request.get_json(silent=True)
        try:
            if not isinstance(body,dict) or type(body.get("enabled")) is not bool or not isinstance(body.get("scene_id"),str) or body["scene_id"] not in catalog: raise ValueError("Campanha ou programação inválida.")
            start=integer(body.get("start_at"),0,4102444800)
            end=integer(body.get("end_at"),0,4102444800)
            interval=integer(body.get("interval_seconds"),300,14400)
            duration=integer(body.get("duration_seconds"),10,120)
            if end<=start or end-start>366*86400 or duration>=interval: raise ValueError("Período ou intervalo inválido.")
        except ValueError as exc:
            return jsonify(error=str(exc)),400
        with closing(db()) as con, con:
            con.execute("UPDATE campaign_schedule SET enabled=?,scene_id=?,start_at=?,end_at=?,interval_seconds=?,duration_seconds=? WHERE id=1",(body["enabled"],body["scene_id"],start,end,interval,duration))
        return jsonify(schedule=body)
    @app.get("/api/campaign")
    def get_campaign():
        authorized()
        return jsonify(effective())
    @app.put("/api/campaign")
    def set_campaign():
        authorized()
        csrf()
        body=request.get_json(silent=True)
        if not isinstance(body,dict) or not isinstance(body.get("kind"),str) or body["kind"] not in set(catalog)|{"indicators"}: return jsonify(error="Campanha inválida."),400
        kind=body["kind"]
        if kind=="indicators":
            with closing(db()) as con, con:
                con.execute("UPDATE campaign SET kind='indicators',started_at=0,ends_at=0 WHERE id=1")
                con.execute("UPDATE campaign_schedule SET enabled=0 WHERE id=1")
            return jsonify(effective())
        duration=body.get("duration_minutes")
        if type(duration) is not int or duration not in (1,5,15,30,60): return jsonify(error="Duração inválida."),400
        start=clock()
        with closing(db()) as con, con:
            con.execute("UPDATE campaign SET kind=?,started_at=?,ends_at=? WHERE id=1",(kind,start,start+duration*60))
        return jsonify(effective())
    return effective
