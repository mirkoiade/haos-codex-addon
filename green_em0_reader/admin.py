"""Locally enabled, fixed-path dashboard write prototype. Not exposed to MCP yet."""
import hashlib
import json
import os
import re
from pathlib import Path
import house

PATH = "casa-premium-test"
BACKUP = Path("/data/casa-premium-backup.json")
CARD_TYPES = {"tile","heading","grid","button","thermostat","weather-forecast","history-graph","custom:casa-3d-card-gha-45036025943-1"}
KEYS = {"title","path","icon","type","max_columns","sections","cards","views","entity","entities","name","heading","features","show_forecast","hours_to_show","tap_action","action","navigation_path"}
FEATURES = {"cover-open-close","cover-position"}

def digest(config):
    return hashlib.sha256(json.dumps(config,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def validate(config):
    if not isinstance(config,dict) or not isinstance(config.get("views"),list) or not 1 <= len(config["views"]) <= 12:
        raise ValueError("Invalid views")
    if len(json.dumps(config).encode()) > 48000:
        raise ValueError("Configuration too large")
    def walk(node,depth=0):
        if depth > 16:
            raise ValueError("Too deep")
        if isinstance(node,dict):
            if set(node)-KEYS:
                raise ValueError("Unsupported key")
            if "type" in node and node["type"] not in CARD_TYPES | FEATURES | {"sections","panel"}:
                raise ValueError("Unsupported type")
            if "entity" in node and not re.fullmatch(house.ENTITY,node["entity"]):
                raise ValueError("Invalid entity")
            if "entities" in node and (not isinstance(node["entities"],list) or not all(isinstance(e,str) and re.fullmatch(house.ENTITY,e) for e in node["entities"])):
                raise ValueError("Invalid entities")
            if "tap_action" in node:
                a=node["tap_action"]
                if not isinstance(a,dict) or set(a)!={"action","navigation_path"} or a["action"]!="navigate" or not re.fullmatch(r"/casa-premium-test/[a-z0-9_-]+",a["navigation_path"]):
                    raise ValueError("Unsupported action")
            for v in node.values():
                walk(v,depth+1)
        elif isinstance(node,list):
            for v in node:
                walk(v,depth+1)
        elif isinstance(node,str):
            if len(node)>160 or house.SECRET.search(node) or any(x in node for x in ("{{","{%","<",">")):
                raise ValueError("Unsupported text")
        elif type(node) not in (int,bool,type(None)):
            raise ValueError("Unsupported value")
    walk(config)
    return config

def apply(config,expected_revision):
    if os.environ.get("HOUSE_ADMIN")!="1":
        raise PermissionError("Admin disabled locally")
    validate(config)
    before=house.query("lovelace/config",url_path=PATH)
    if digest(before)!=expected_revision:
        raise ValueError("Stale revision")
    # Require a durable backup before attempting any write.
    fd=os.open(BACKUP,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w") as f:
        json.dump(before,f)
        f.flush()
        os.fsync(f.fileno())
    try:
        house._wire("lovelace/config/save",url_path=PATH,config=config)
        after=house.query("lovelace/config",url_path=PATH)
        if digest(after)!=digest(config):
            raise ValueError("Readback mismatch")
    except Exception:
        house._wire("lovelace/config/save",url_path=PATH,config=before)
        if digest(house.query("lovelace/config",url_path=PATH))!=digest(before):
            raise RuntimeError("Rollback verification failed")
        raise
    return {"revision":digest(after),"backup_created":True}
