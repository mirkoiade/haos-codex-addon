"""Locally enabled, fixed-path dashboard write prototype. Fixed source recovery and revision-checked writes."""
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
import house
import premium

PATH = "casa-premium-test"
BACKUP = Path("/data/casa-premium-admin")
CARD_TYPES = {
    "tile","heading","grid","button","thermostat","weather-forecast","history-graph",
    "custom:casa-3d-card-gha-45036025943-1","custom:button-card","media-control","picture-entity",
    "custom:grid-layout","custom:layout-card","vertical-stack","horizontal-stack","markdown",
    "custom:mushroom-template-card","custom:mushroom-entity-card","custom:mushroom-chips-card",
    "custom:prism-button","custom:prism-heat","custom:prism-shutter","custom:prism-room",
    "custom:prism-navigation","custom:prism-sidebar","custom:mini-graph-card"
}
KEYS = {
    "color","grid_options","columns","rows","heading_style","theme","title","path","icon","type","max_columns",
    "sections","cards","views","entity","entities","name","heading","features","show_forecast","hours_to_show",
    "tap_action","action","navigation_path","vertical","show_entity_picture","features_position","show_state",
    "camera_view","styles","card","state","border-radius","background","padding","height","width","font-size",
    "font-weight","card_mod","style","primary","secondary","icon_color","layout","show_name","forecast_type",
    "alignment","chips","content","view_layout","grid_area","grid-template-columns","grid-template-rows",
    "grid-template-areas","mediaquery","grid-gap","layout_type","kiosk_mode","hide_header","hide_sidebar",
    "aspect_ratio","points_per_hour","line_width","align_state","show","fill","initial_view","color_thresholds",
    "value","multiline_secondary"
}
FEATURES = {"cover-open-close","cover-position"}

def digest(config):
    return hashlib.sha256(json.dumps(config,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def validate_card_mod(card_mod):
    """Allow only static card-mod CSS; reject templates, scripts and external resources."""
    if not isinstance(card_mod,dict):
        raise ValueError("Invalid card-mod")
    if len(card_mod)>16:
        raise ValueError("Invalid card-mod")
    dangerous=("{{","{%","</","<script","javascript:","expression(","@import","url(","behavior:","-moz-binding",";@import")
    def walk(value,depth=0):
        if depth>8:
            raise ValueError("Too deep card-mod")
        if isinstance(value,str):
            text=value.lower()
            if len(value)>8000 or house.SECRET.search(value):
                raise ValueError("Invalid card-mod text")
            if any(token in text for token in dangerous):
                raise ValueError("Unsupported card-mod resource")
        elif isinstance(value,dict):
            if len(value)>64:
                raise ValueError("Invalid card-mod")
            for key,child in value.items():
                if not isinstance(key,str) or len(key)>160:
                    raise ValueError("Invalid card-mod key")
                walk(child,depth+1)
        elif isinstance(value,list):
            if len(value)>64:
                raise ValueError("Invalid card-mod")
            for child in value:
                walk(child,depth+1)
        elif type(value) not in (int,bool,type(None)):
            raise ValueError("Invalid card-mod value")
    walk(card_mod)
    return card_mod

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
            if "color" in node and node["color"] not in {"amber","blue","teal","green","red","primary","accent"}:
                raise ValueError("Unsupported color")
            if "theme" in node and node["theme"] not in {"Backend-selected","Casa Premium"}:
                raise ValueError("Unsupported theme")
            if "card_mod" in node:
                validate_card_mod(node["card_mod"])
            if "heading_style" in node and node["heading_style"] not in {"title","subtitle"}:
                raise ValueError("Unsupported heading style")
            if "grid_options" in node:
                g=node["grid_options"]
                if not isinstance(g,dict) or set(g)-{"columns","rows"} or not all(type(v) is int and 1<=v<=12 for v in g.values()):
                    raise ValueError("Unsupported grid options")
            if "entity" in node and not re.fullmatch(house.ENTITY,node["entity"]):
                raise ValueError("Invalid entity")
            if "entities" in node and (not isinstance(node["entities"],list) or not all(isinstance(e,str) and re.fullmatch(house.ENTITY,e) for e in node["entities"])):
                raise ValueError("Invalid entities")
            if "tap_action" in node:
                a=node["tap_action"]
                if not isinstance(a,dict) or not (a=={"action":"toggle"} or (set(a)=={"action","navigation_path"} and a["action"]=="navigate" and re.fullmatch(r"/casa-premium-test/[a-z0-9_-]+",a["navigation_path"]))):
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

TOOLS = [
    {"name":"home_admin_premium_home","description":"Apply fixed premium Home layout to TEST only, preserving original 3D view.","inputSchema":{"type":"object","properties":{"expected_revision":{"type":"string","pattern":"^[a-f0-9]{64}$"}},"required":["expected_revision"],"additionalProperties":False},"annotations":{"readOnlyHint":False,"destructiveHint":True,"openWorldHint":False}},
    {"name":"home_admin_style_dashboard","description":"Apply native accent colors to existing TEST tiles without replacing views or touching Casa 3D.","inputSchema":{"type":"object","properties":{"expected_revision":{"type":"string","pattern":"^[a-f0-9]{64}$"}},"required":["expected_revision"],"additionalProperties":False},"annotations":{"readOnlyHint":False,"destructiveHint":True,"openWorldHint":False}},
    {"name":"home_admin_replace_home_view","description":"Replace only the Home view of the TEST dashboard, preserving every other view including 3D. Backup and revision check required.","inputSchema":{"type":"object","properties":{"view":{"type":"object"},"expected_revision":{"type":"string","pattern":"^[a-f0-9]{64}$"}},"required":["view","expected_revision"],"additionalProperties":False},"annotations":{"readOnlyHint":False,"destructiveHint":True,"openWorldHint":False}},
    {"name":"home_admin_restore_pilot_3d","description":"Copy the existing locally configured CASA 3D PILOTA view into the isolated test dashboard, preserving its existing controls. Backup and revision check required.","inputSchema":{"type":"object","properties":{"expected_revision":{"type":"string","pattern":"^[a-f0-9]{64}$"}},"required":["expected_revision"],"additionalProperties":False},"annotations":{"readOnlyHint":False,"destructiveHint":True,"openWorldHint":False}},
    {"name":"home_admin_revision","description":"Read revision of the isolated test dashboard.","inputSchema":{"type":"object","properties":{},"additionalProperties":False},"annotations":{"readOnlyHint":True}},
    {"name":"home_admin_save_dashboard","description":"Replace only casa-premium-test after local opt-in, backup and revision check.","inputSchema":{"type":"object","properties":{"config":{"type":"object"},"expected_revision":{"type":"string","pattern":"^[a-f0-9]{64}$"}},"required":["config","expected_revision"],"additionalProperties":False},"annotations":{"readOnlyHint":False,"destructiveHint":True,"openWorldHint":False}}
]

def valid(name,args):
    if not isinstance(args,dict):
        return False
    if name=="home_admin_replace_home_view":
        return set(args)=={"view","expected_revision"} and isinstance(args["view"],dict) and isinstance(args["expected_revision"],str) and re.fullmatch(r"[a-f0-9]{64}$",args["expected_revision"]) is not None
    if name=="home_admin_revision":
        return args=={}
    if name in {"home_admin_restore_pilot_3d","home_admin_style_dashboard","home_admin_premium_home"}:
        return set(args)=={"expected_revision"} and isinstance(args["expected_revision"],str) and re.fullmatch(r"[a-f0-9]{64}",args["expected_revision"]) is not None
    return name=="home_admin_save_dashboard" and set(args)=={"config","expected_revision"} and isinstance(args["config"],dict) and isinstance(args["expected_revision"],str) and re.fullmatch(r"[a-f0-9]{64}",args["expected_revision"]) is not None

def run(name,args):
    if os.environ.get("HOUSE_ADMIN")!="1" or not valid(name,args):
        raise PermissionError
    if name=="home_admin_revision":
        return {"revision":digest(house.query("lovelace/config",url_path=PATH))}
    if name=="home_admin_premium_home":
        return premium_home(**args)
    if name=="home_admin_style_dashboard":
        return style_dashboard(**args)
    if name=="home_admin_restore_pilot_3d":
        return restore_pilot(**args)
    if name=="home_admin_replace_home_view":
        return replace_home(**args)
    return apply(**args)

def apply(config,expected_revision):
    if os.environ.get("HOUSE_ADMIN")!="1":
        raise PermissionError("Admin disabled locally")
    validate(config)
    registered = {r["entity_id"] for r in house.query("get_states")}
    def refs(node):
        if isinstance(node, dict):
            if "entity" in node:
                yield node["entity"]
            yield from node.get("entities", [])
            for k in ("views", "sections", "cards"):
                for child in node.get(k, []):
                    yield from refs(child)
    if set(refs(config)) - registered:
        raise ValueError("Unknown entity reference")
    before=house.query("lovelace/config",url_path=PATH)
    if digest(before)!=expected_revision:
        raise ValueError("Stale revision")
    return persist(before,config)

def persist(before,config):
    # Require a durable backup before attempting any write.
    if BACKUP.is_symlink() or (BACKUP.exists() and not BACKUP.is_dir()):
        raise ValueError("Unsafe backup path")
    BACKUP.mkdir(mode=0o700,parents=True,exist_ok=True)
    if BACKUP.is_symlink() or BACKUP.stat().st_mode & 0o077:
        raise ValueError("Unsafe backup permissions")
    os.chmod(BACKUP,0o700)
    fd, backup_path = tempfile.mkstemp(prefix="dashboard-", suffix=".json", dir=BACKUP)
    with os.fdopen(fd,"w") as f:
        json.dump(before,f)
        f.flush()
        os.fsync(f.fileno())
    directory_fd = os.open(BACKUP, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)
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


def restore_pilot(expected_revision):
    if os.environ.get("HOUSE_ADMIN")!="1":
        raise PermissionError
    before=house.query("lovelace/config",url_path=PATH)
    if digest(before)!=expected_revision:
        raise ValueError("Stale revision")
    pilot=house.query("lovelace/config",url_path="casa-3d-pilota")
    candidates=[v for v in pilot.get("views",[]) if isinstance(v,dict) and len(v.get("cards",[]))==1 and v["cards"][0].get("type")=="custom:casa-3d-card-gha-45036025943-1"]
    if len(candidates)!=1:
        raise ValueError("Unexpected pilot layout")
    view=dict(candidates[0],title="Casa 3D",path="casa-3d",icon="mdi:home-floor-0")
    if len(json.dumps(view).encode())>48000:
        raise ValueError("Pilot too large")
    config=json.loads(json.dumps(before))
    matches=[i for i,v in enumerate(config["views"]) if v.get("path")=="casa-3d"]
    if len(matches)!=1:
        raise ValueError("Unexpected destination layout")
    config["views"][matches[0]]=view
    return persist(before,config)



def validate_prism_home(view):
    """Narrow PRISM/layout-card schema for TEST Home; no templates or service calls."""
    if not isinstance(view,dict) or set(view)-{"title","path","type","theme","icon","layout","cards","card_mod","background"}:
        raise ValueError("Invalid Prism keys")
    if view["path"] != "home" or view["type"] != "custom:grid-layout" or view["theme"] != "Casa Premium" or view["title"] != "Casa":
        raise ValueError("Invalid Prism view")
    layout=view.get("layout")
    if not isinstance(layout,dict) or set(layout)-{"grid-template-columns","grid-template-rows","grid-template-areas","mediaquery","grid-gap"}:
        raise ValueError("Invalid Prism layout")
    if layout.get("grid-template-columns")!="240px minmax(0, 1fr)" or layout.get("grid-template-areas")!='"sidebar main"':
        raise ValueError("Invalid Prism desktop layout")
    media=layout.get("mediaquery")
    if not isinstance(media,dict) or "(max-width: 800px)" not in media:
        raise ValueError("Missing Prism mobile layout")
    for rules in media.values():
        if not isinstance(rules,dict) or set(rules)-{"grid-template-columns","grid-template-areas","grid-template-rows","grid-gap"}:
            raise ValueError("Invalid Prism media rules")
    if "card_mod" in view:
        validate_card_mod(view["card_mod"])
    if "background" in view and view["background"]!="transparent":
        raise ValueError("Invalid Prism background")
    if not isinstance(view.get("cards"),list) or len(view["cards"])!=2:
        raise ValueError("Invalid Prism stacks")
    allowed = {
        "picture-entity":{"type","entity","camera_view","show_name","show_state","tap_action","card_mod","aspect_ratio"},
        "markdown":{"type","content","card_mod"},
        "weather-forecast":{"type","entity","show_forecast","show_current","forecast_type","card_mod"},
        "custom:mushroom-template-card":{"type","primary","secondary","icon","entity","tap_action","card_mod","icon_color","layout","multiline_secondary"},
        "custom:mushroom-entity-card":{"type","entity","name","icon","tap_action","card_mod","icon_color","layout"},
        "custom:mushroom-chips-card":{"type","chips","alignment","card_mod"},
        "custom:prism-button":{"type","entity","name","icon","tap_action","card_mod"},
        "custom:prism-heat":{"type","entity","name","tap_action","card_mod"},
        "custom:prism-shutter":{"type","entity","name","tap_action","card_mod"},
        "custom:prism-room":{"type","entity","name","tap_action","card_mod"},
        "custom:prism-navigation":{"type","cards","tap_action","card_mod"},
        "custom:prism-sidebar":{"type","cards","card_mod"},
        "custom:mini-graph-card":{"type","entities","name","hours_to_show","points_per_hour","line_width","height","align_state","show","color_thresholds","card_mod"},
        "custom:layout-card":{"type","layout_type","layout","cards","card_mod"},
        "button":{"type","name","icon","tap_action","card_mod"},
        "tile":{"type","entity","name","tap_action","card_mod","show_name","show_state","vertical","icon"},
        "custom:button-card":{"type","entity","name","icon","tap_action","styles","card_mod"},
        "vertical-stack":{"type","cards","card_mod","view_layout"},
        "horizontal-stack":{"type","cards","card_mod","view_layout"},
    }
    for stack,area in zip(view["cards"],("sidebar","main")):
        if not isinstance(stack,dict) or set(stack)-{"type","view_layout","cards","card_mod"} or stack["type"]!="vertical-stack" or stack["view_layout"]!={"grid_area":area} or not isinstance(stack["cards"],list) or not 1<=len(stack["cards"])<=32:
            raise ValueError("Invalid Prism stack")
        if "card_mod" in stack:
            validate_card_mod(stack["card_mod"])
        for card in stack["cards"]:
            if not isinstance(card,dict) or card.get("type") not in allowed or set(card)-allowed[card["type"]]:
                raise ValueError("Invalid Prism card")
            for key,value in card.items():
                if key=="card_mod":
                    validate_card_mod(value)
                elif key=="tap_action":
                    if not isinstance(value,dict) or not (value in ({"action":"toggle"},{"action":"more-info"},{"action":"none"}) or (set(value)=={"action","navigation_path"} and value["action"]=="navigate" and isinstance(value["navigation_path"],str) and re.fullmatch(r"/casa-premium-test/[a-z0-9_-]+",value["navigation_path"]))):
                        raise ValueError("Invalid Prism action")
                elif key in {"show_name","show_state","show_forecast","show_current","vertical","multiline_secondary"}:
                    if type(value) is not bool:
                        raise ValueError("Invalid flag")
                elif key=="entities":
                    if not isinstance(value,list) or not all(isinstance(entity,str) and re.fullmatch(house.ENTITY,entity) for entity in value):
                        raise ValueError("Invalid Prism entities")
                elif key in {"cards","chips"}:
                    if not isinstance(value,list) or len(value)>32:
                        raise ValueError("Invalid Prism nested cards")
                    for child in value:
                        if not isinstance(child,dict):
                            raise ValueError("Invalid Prism nested card")
                        for nested_key,nested_value in child.items():
                            if isinstance(nested_value,str) and (len(nested_value)>160 or house.SECRET.search(nested_value) or any(x in nested_value for x in ("{{","{%","<",">"))):
                                raise ValueError("Invalid nested Prism text")
                        if "card_mod" in child:
                            validate_card_mod(child["card_mod"])
                        if "tap_action" in child:
                            action=child["tap_action"]
                            if not isinstance(action,dict) or not (action in ({"action":"toggle"},{"action":"more-info"},{"action":"none"}) or (set(action)=={"action","navigation_path"} and action["action"]=="navigate" and isinstance(action["navigation_path"],str) and re.fullmatch(r"/casa-premium-test/[a-z0-9_-]+",action["navigation_path"]))):
                                raise ValueError("Invalid nested Prism action")
                elif key=="layout":
                    if card["type"]=="custom:layout-card":
                        if not isinstance(value,dict) or set(value)-{"grid-template-columns","grid-template-rows","grid-template-areas","mediaquery","grid-gap"}:
                            raise ValueError("Invalid nested Prism layout")
                    elif not isinstance(value,str) or len(value)>160:
                        raise ValueError("Invalid Prism layout value")
                elif isinstance(value,(dict,list)):
                    if key not in {"styles","show","color_thresholds"}:
                        raise ValueError("Unsupported Prism structure")
                elif not isinstance(value,str) or len(value)>160 or house.SECRET.search(value) or any(x in value for x in ("{{","{%","<",">")):
                    raise ValueError("Invalid Prism text")
            if "entity" in card and not re.fullmatch(house.ENTITY,card["entity"]):
                raise ValueError("Invalid Prism entity")
            domains={"picture-entity":{"camera"},"custom:prism-button":{"light","switch"},"custom:prism-heat":{"climate"},"custom:prism-shutter":{"cover"}}
            if card["type"] in domains and card.get("entity","").split(".")[0] not in domains[card["type"]]:
                raise ValueError("Invalid Prism domain")
            if card.get("camera_view","live")!="live":
                raise ValueError("Invalid camera mode")
    return view

def replace_home(view,expected_revision):
    if os.environ.get("HOUSE_ADMIN")!="1":
        raise PermissionError
    if view.get("type")=="custom:grid-layout":
        validate_prism_home(view)
    else:
        validate({"views":[view]})
    if view.get("path")!="home":
        raise ValueError("Invalid home path")
    registered={r["entity_id"] for r in house.query("get_states")}
    def refs(node):
        if isinstance(node,dict):
            if "entity" in node:
                yield node["entity"]
            yield from node.get("entities",[])
            for k in ("sections","cards"):
                for child in node.get(k,[]):
                    yield from refs(child)
    if set(refs(view))-registered:
        raise ValueError("Unknown entity reference")
    before=house.query("lovelace/config",url_path=PATH)
    if digest(before)!=expected_revision:
        raise ValueError("Stale revision")
    config=json.loads(json.dumps(before))
    matches=[i for i,v in enumerate(config["views"]) if v.get("path")=="home"]
    if len(matches)!=1:
        raise ValueError("Unexpected home layout")
    config["views"][matches[0]]=view
    return persist(before,config)


def styled_config(before):
    config=json.loads(json.dumps(before))
    colors={"light":"amber","switch":"amber","cover":"amber","climate":"blue","sensor":"teal"}
    def walk(node):
        if isinstance(node,dict):
            if node.get("type")=="tile" and isinstance(node.get("entity"),str):
                color=colors.get(node["entity"].split(".")[0])
                if color:
                    node["color"]=color
            for key in ("sections","cards"):
                for child in node.get(key,[]):
                    walk(child)
    for view in config["views"]:
        if view.get("path") in {"home","luci","clima","energia","elettrodomestici","multimedia","sicurezza"}:
            walk(view)
    return config

def style_dashboard(expected_revision):
    if os.environ.get("HOUSE_ADMIN")!="1":
        raise PermissionError
    before=house.query("lovelace/config",url_path=PATH)
    if digest(before)!=expected_revision:
        raise ValueError("Stale revision")
    return persist(before,styled_config(before))


def premium_home(expected_revision):
    if os.environ.get("HOUSE_ADMIN")!="1":
        raise PermissionError
    before=house.query("lovelace/config",url_path=PATH)
    if digest(before)!=expected_revision:
        raise ValueError("Stale revision")
    states={r["entity_id"]:r["state"] for r in house.query("get_states") if isinstance(r,dict) and isinstance(r.get("entity_id"),str)}
    config=premium.compose(before,states)
    return persist(before,config)
