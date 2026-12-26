"""Opt-in advanced administration; fixed operations, no raw command forwarding."""
import os
import re
import json
import house
import admin
import hashlib
import tempfile
import errno
from urllib.parse import quote
from uuid import uuid4
from pathlib import Path
from http.client import HTTPConnection

REV={"type":"string","pattern":"^[a-f0-9]{64}$"}
ENT={"type":"string","pattern":house.ENTITY}
def tool(name,description,props,required,read):
    return {"name":name,"description":description,"inputSchema":{"type":"object","properties":props,"required":required,"additionalProperties":False},"annotations":{"readOnlyHint":read,"destructiveHint":not read,"openWorldHint":False}}
TOOLS=[
    tool("home_advanced_dashboard_audit","Inspect all static entity references including nested 3D configuration in TEST; no raw payloads.",{},[],True),
    tool("home_advanced_replace_entity","Replace an exact static entity reference in TEST only, including 3D, with a registered same-domain entity. Backup and revision required.",{"old_entity":ENT,"new_entity":ENT,"expected_revision":REV},["old_entity","new_entity","expected_revision"],False)
]
SERVICES={"switch":{"turn_on","turn_off"},"climate":{"set_temperature","set_hvac_mode"}}
TARGETS={"switch.shelly1_34945479f0b3","switch.shelly1_3494547a62e8","switch.shelly1_34945478d5db","switch.luce_mobile_ingresso","climate.samsung_windfree_208","climate.windfree_210"}
TOOLS += [
    tool("home_advanced_command","Execute an allowed lighting or climate service on one verified entity.",{"entity_id":ENT,"service":{"type":"string"},"temperature":{"type":"number"},"hvac_mode":{"type":"string"}},["entity_id","service"],False),
    tool("home_advanced_resources","List frontend resource types and local paths, excluding external URLs and query strings.",{},[],True),
    tool("home_advanced_check_config","Run Home Assistant configuration validation; return result only.",{},[],True)
]
TOOLS += [
    tool("home_advanced_assign_entity_area","Assign a registered entity to an existing area; require expected previous area.",{"entity_id":ENT,"area_id":{"type":"string"},"expected_area":{"type":["string","null"]}},["entity_id","area_id","expected_area"],False)
]
TOOLS += [
    tool("home_advanced_edit_entity_registry","Edit a bounded set of registered entity fields after a stale-revision check.",{
        "entity_id":ENT,"name":{"type":["string","null"],"maxLength":160},"icon":{"type":["string","null"],"pattern":r"^mdi:[a-z0-9_-]{1,100}$"},"area_id":{"type":["string","null"],"pattern":r"^[a-z0-9_]{1,100}$"},"disabled_by":{"type":["string","null"],"enum":["user","integration"]},"expected_revision":REV
    },["entity_id","expected_revision"],False),
    tool("home_advanced_edit_device_registry","Edit a bounded device name or area after a stale-revision check.",{
        "device_id":{"type":"string","pattern":r"^[a-zA-Z0-9_-]{1,100}$"},"name_by_user":{"type":["string","null"],"maxLength":160},"area_id":{"type":["string","null"],"pattern":r"^[a-z0-9_]{1,100}$"},"expected_revision":REV
    },["device_id","expected_revision"],False)
]
TOOLS += [
    tool("home_advanced_integration_audit","List integration domains and entry status, without credentials or configuration payloads.",{},[],True),
    tool("home_advanced_reload_themes","Reload frontend themes through the fixed Home Assistant service.",{},[],False),
    tool("home_advanced_supervisor_diagnostics","Read filtered Supervisor, Core, Host and add-on diagnostics; no credentials or raw payloads.",{},[],True),
    tool("home_advanced_reload_config","Reload a supported fixed Home Assistant configuration domain.",{"domain":{"type":"string","enum":["automation","script","scene","theme"]}},["domain"],False),
    tool("home_advanced_restart_core","Restart Core only with explicit confirmation.",{"confirmation":{"type":"string","const":"RESTART_CORE"}},["confirmation"],False)
]

YAML_PATHS={
    "automations.yaml":"automations.yaml",
    "scripts.yaml":"scripts.yaml",
    "scenes.yaml":"scenes.yaml",
    "themes/casa_premium.yaml":"themes/casa_premium.yaml",
}
TOOLS += [
    tool("home_advanced_save_yaml","Atomically replace one allowlisted Home Assistant YAML file. Requires a fresh SHA-256 revision and validates Core before accepting it.",{
        "path":{"type":"string","enum":["automations.yaml","scripts.yaml","scenes.yaml","themes/casa_premium.yaml"]},
        "content":{"type":"string","maxLength":65536},
        "expected_revision":REV
    },["path","content","expected_revision"],False),
    tool("home_advanced_yaml_revision","Read the revision and size of one allowlisted Home Assistant YAML file.",{
        "path":{"type":"string","enum":["automations.yaml","scripts.yaml","scenes.yaml","themes/casa_premium.yaml"]}
    },["path"],True)
]

RULE_KINDS=("automation","script","scene")
RULE_ACTIONS=("list","get","create","update","delete")
TOOLS += [
    tool("home_advanced_manage_rule","List, inspect or manage one supported automation, script or scene. Use the list revision for create and the get revision for update or delete.",{
        "kind":{"type":"string","enum":["automation","script","scene"]},
        "action":{"type":"string","enum":["list","get","create","update","delete"]},
        "entity_id":{"type":"string","pattern":r"^(automation|script|scene)\.[a-z0-9_]+$"},
        "config":{"type":"object"},
        "expected_revision":REV
    },["kind","action"],False)
]
def enabled():
    return os.environ.get("HOUSE_ADVANCED")=="1" and os.environ.get("HOUSE_ADMIN")=="1"
def valid(name,args):
    if name in WEB_NAMES:
        return web_valid(name,args)
    if not isinstance(args,dict):
        return False
    if name in {"home_advanced_dashboard_audit","home_advanced_resources","home_advanced_check_config","home_advanced_integration_audit","home_advanced_reload_themes","home_advanced_supervisor_diagnostics","home_advanced_yaml_revision"}:
        if name=="home_advanced_yaml_revision":
            return set(args)=={"path"} and isinstance(args["path"],str) and args["path"] in YAML_PATHS
        return args=={}
    if name=="home_advanced_command":
        return command_valid(args)
    if name=="home_advanced_assign_entity_area":
        return area_valid(args)
    if name=="home_advanced_edit_entity_registry":
        return entity_registry_valid(args)
    if name=="home_advanced_edit_device_registry":
        return device_registry_valid(args)
    if name=="home_advanced_reload_config":
        return set(args)=={"domain"} and args["domain"] in {"automation","script","scene","theme"}
    if name=="home_advanced_restart_core":
        return set(args)=={"confirmation"} and args["confirmation"]=="RESTART_CORE"
    if name=="home_advanced_save_yaml":
        return save_yaml_valid(args)
    if name=="home_advanced_manage_rule":
        return rule_valid(args)
    if name!="home_advanced_replace_entity" or set(args)!={"old_entity","new_entity","expected_revision"}:
        return False
    return all(isinstance(args[k],str) and re.fullmatch(p,args[k]) for k,p in (("old_entity",house.ENTITY),("new_entity",house.ENTITY),("expected_revision",REV["pattern"])))
def references(node,path=""):
    if isinstance(node,dict):
        for i,(k,v) in enumerate(node.items()):
            yield from references(v,path+"/"+str(i))
            if isinstance(k,str) and re.fullmatch(house.ENTITY,k) and not house.SECRET.search(k):
                yield k,path+"/key:"+str(i)
    elif isinstance(node,list):
        for i,v in enumerate(node):
            yield from references(v,path+"/"+str(i))
    elif isinstance(node,str) and re.fullmatch(house.ENTITY,node) and not house.SECRET.search(node):
        yield node,path
def replace(node,old,new):
    if isinstance(node,dict):
        if old in node and new in node:
            raise ValueError("Key collision")
        return {(new if k==old else k):replace(v,old,new) for k,v in node.items()}
    if isinstance(node,list):
        return [replace(v,old,new) for v in node]
    return new if node==old else node
def run(name,args):
    if not enabled() or not valid(name,args):
        raise PermissionError
    if name in WEB_NAMES:
        return web_run(name,args)
    if name=="home_advanced_reload_config":
        domain=args["domain"]
        if domain=="theme":
            house._wire("call_service",domain="frontend",service="reload_themes",service_data={})
        else:
            house._wire("call_service",domain=domain,service="reload",service_data={})
        return {"accepted":True,"domain":domain}
    if name=="home_advanced_restart_core":
        house._wire("call_service",domain="homeassistant",service="restart",service_data={})
        return {"accepted":True}
    if name=="home_advanced_supervisor_diagnostics":
        return supervisor_diagnostics()
    if name=="home_advanced_save_yaml":
        return save_yaml(args)
    if name=="home_advanced_yaml_revision":
        return yaml_revision(args)
    if name=="home_advanced_manage_rule":
        return manage_rule(args)
    if name=="home_advanced_integration_audit":
        rows=house._wire("config_entries/get")
        return {"integrations":[house.fields(r,"domain state source disabled_by entry_id") for r in rows]}
    if name=="home_advanced_reload_themes":
        house._wire("call_service",domain="frontend",service="reload_themes",service_data={})
        return {"accepted":True}
    if name=="home_advanced_resources":
        rows=house._wire("lovelace/resources")
        return {"resources":[{"type":house.safe(r.get("type")),"path":r["url"].split("?")[0]} for r in rows if isinstance(r.get("url"),str) and re.fullmatch(r"/(?:local|hacsfiles)/[a-zA-Z0-9_./-]+",r["url"].split("?")[0]) and not house.SECRET.search(r["url"].split("?")[0])]}
    if name=="home_advanced_check_config":
        return check_config()
    if name=="home_advanced_command":
        return command(args)
    if name=="home_advanced_assign_entity_area":
        return assign_area(args)
    if name=="home_advanced_edit_entity_registry":
        return edit_entity_registry(args)
    if name=="home_advanced_edit_device_registry":
        return edit_device_registry(args)
    before=house.query("lovelace/config",url_path=admin.PATH)
    states={r["entity_id"]:r["state"] for r in house.query("get_states")}
    refs=list(references(before))
    if name=="home_advanced_dashboard_audit":
        rows={}
        for e,p in refs:
            if e not in rows:
                rows[e]={"entity":e,"status":"missing" if e not in states else states[e] if states[e] in ("unknown","unavailable") else "available","count":0}
            rows[e]["count"]+=1
        return {"revision":admin.digest(before),"references":list(rows.values())[:500],"truncated":len(rows)>500}
    old,new=args["old_entity"],args["new_entity"]
    if admin.digest(before)!=args["expected_revision"] or old==new or old.split(".")[0]!=new.split(".")[0] or new not in states or states[new] in ("unknown","unavailable") or old not in {e for e,p in refs} or house.SECRET.search(old) or house.SECRET.search(new):
        raise ValueError("Invalid replacement")
    return admin.persist(before,replace(before,old,new))

def command_valid(a):
    if not isinstance(a,dict) or not {"entity_id","service"}<=set(a) or set(a)-{"entity_id","service","temperature","hvac_mode"}:
        return False
    e,s=a["entity_id"],a["service"]
    if not isinstance(e,str) or e not in TARGETS or not isinstance(s,str) or s not in SERVICES.get(e.split(".")[0],set()):
        return False
    if s=="set_temperature":
        return set(a)=={"entity_id","service","temperature"} and type(a["temperature"]) in (int,float) and 16<=a["temperature"]<=30
    if s=="set_hvac_mode":
        return set(a)=={"entity_id","service","hvac_mode"} and a["hvac_mode"] in ("off","heat","cool","auto","dry","fan_only")
    return set(a)=={"entity_id","service"}

def command(a):
    e,s=a["entity_id"],a["service"]
    states={r["entity_id"]:r for r in house.query("get_states")}
    if e not in states or states[e]["state"] in ("unknown","unavailable"):
        raise ValueError("Unavailable entity")
    data={k:v for k,v in a.items() if k in ("temperature","hvac_mode")}
    house._wire("call_service",domain=e.split(".")[0],service=s,target={"entity_id":e},service_data=data)
    after=next((r for r in house.query("get_states") if r["entity_id"]==e),None)
    return {"accepted":True,"state":house.snapshot(after) if after else None}

def check_config():
    token=os.environ.get("SUPERVISOR_TOKEN","").strip()
    if not token:
        raise PermissionError
    conn=HTTPConnection("supervisor",timeout=30)
    try:
        conn.request("POST","/core/api/config/core/check_config",headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"},body="{}")
        response=conn.getresponse()
        if response.status in (401, 403):
            raise PermissionError
        raw=response.read(65537)
        if response.status!=200 or len(raw)>65536:
            raise ValueError("Config check failed")
        result=json.loads(raw)
        return {"valid":result.get("result")=="valid"}
    finally:
        conn.close()

def rule_valid(a):
    if not isinstance(a,dict) or set(a)-{"kind","action","entity_id","config","expected_revision"}:
        return False
    kind=a.get("kind")
    action=a.get("action")
    if kind not in RULE_KINDS or action not in RULE_ACTIONS:
        return False
    if action=="list":
        return set(a)=={"kind","action"}
    if action=="get":
        return set(a)=={"kind","action","entity_id"} and isinstance(a["entity_id"],str) and re.fullmatch(r"^(automation|script|scene)\.[a-z0-9_]+$",a["entity_id"]) is not None and a["entity_id"].split(".",1)[0]==kind
    required = {"kind", "action", "expected_revision"}
    if action != "create":
        required.add("entity_id")
    if action != "delete":
        required.add("config")
    if set(a) != required:
        return False
    if not isinstance(a["expected_revision"], str) or not re.fullmatch(REV["pattern"], a["expected_revision"]):
        return False
    if action != "create" and (
        not isinstance(a["entity_id"], str)
        or not re.fullmatch(rf"{kind}\.[a-z0-9_]+", a["entity_id"])
    ):
        return False
    if action == "delete":
        return True
    config = a["config"]
    return (isinstance(config, dict) and "id" not in config and rule_config_safe(config)
            and len(json.dumps(config, ensure_ascii=True)) <= 65536)


def rule_config_safe(node,depth=0):
    if depth>20:
        return False
    if isinstance(node,dict):
        if house.SECRET.search(json.dumps(sorted(node.keys()))) and any(k.lower() in {"password","token","secret","api_key","credential","private_key","webhook"} for k in node):
            return False
        return all(isinstance(k,str) and len(k)<=100 and rule_config_safe(v,depth+1) for k,v in node.items())
    if isinstance(node,list):
        return len(node)<=1000 and all(rule_config_safe(v,depth+1) for v in node)
    if isinstance(node,str):
        return len(node)<=4096 and not house.SECRET.search(node)
    return node is None or type(node) in (bool,int,float)

def rule_items(kind):
    return sorted(
        (row for row in house.query("config/entity_registry/list")
         if isinstance(row, dict) and row.get("platform") == ("homeassistant" if kind == "scene" else kind)
         and isinstance(row.get("entity_id"), str)
         and re.fullmatch(rf"{kind}\.[a-z0-9_]+", row["entity_id"])),
        key=lambda row: row["entity_id"],
    )


def rule_revision(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(encoded.encode()).hexdigest()


def rule_request(method, kind, key, config=None):
    token = os.environ.get("SUPERVISOR_TOKEN", "").strip()
    if not token:
        raise PermissionError
    conn = HTTPConnection("supervisor", timeout=30)
    try:
        conn.request(method, f"/core/api/config/{kind}/config/{quote(key, safe='')}",
                     headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
                     body=json.dumps(config) if config is not None else None)
        response = conn.getresponse()
        if response.status in (401, 403):
            raise PermissionError
        if response.status == 404 and method == "GET":
            return None
        raw = response.read(65537)
        if response.status != 200 or len(raw) > 65536:
            return {"quality": "core_rejected", "status": response.status}
        value = json.loads(raw)
        if not isinstance(value, dict):
            raise ValueError("Invalid rule response")
        return value
    finally:
        conn.close()


def manage_rule(a):
    kind, action = a["kind"], a["action"]
    items = rule_items(kind)
    if action in ("list", "create"):
        revision = rule_revision([(row["entity_id"], row.get("unique_id")) for row in items])
        if action == "list":
            return {"kind": kind, "items": [house.fields(row, "entity_id name") for row in items],
                    "revision": revision}
        if a["expected_revision"] != revision:
            return {"quality": "stale_revision"}
        key = "casa_" + uuid4().hex
        if rule_request("GET", kind, key) is not None:
            return {"quality": "key_unavailable"}
        config = a["config"]
        previous = None
    else:
        entity_id = a["entity_id"]
        matches = [row for row in items if row["entity_id"] == entity_id]
        if len(matches) != 1:
            return {"quality": "rule_not_found"}
        key = matches[0].get("unique_id")
        if key is None:
            entry = house.query("config/entity_registry/get", entity_id=entity_id)
            key = entry.get("unique_id") if isinstance(entry, dict) else None
        if not isinstance(key, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,160}", key):
            return {"quality": "rule_not_editable"}
        previous = rule_request("GET", kind, key)
        if previous is None:
            return {"quality": "rule_not_editable"}
        if previous.get("quality") == "core_rejected":
            return previous
        revision = rule_revision(previous)
        if action == "get":
            return {"kind": kind, "entity_id": entity_id, "revision": revision,
                    "outline": list(house.outline(previous))[:100]}
        if a["expected_revision"] != revision:
            return {"quality": "stale_revision"}
        config = a.get("config")

    if previous is not None:
        # Keep a recovery copy under the existing private admin directory.
        if admin.BACKUP.is_symlink() or admin.BACKUP.stat().st_mode & 0o077:
            raise PermissionError
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", prefix=f"{kind}-",
                                         suffix=".json", dir=admin.BACKUP, delete=False) as backup:
            json.dump({"key": key, "config": previous}, backup)
            backup.flush()
            os.fsync(backup.fileno())
        if rule_request("GET", kind, key) != previous:
            return {"quality": "stale_revision"}
    method = "DELETE" if action == "delete" else "POST"
    result = rule_request(method, kind, key, config)
    if result.get("result") != "ok":
        return result if result.get("quality") == "core_rejected" else {"quality": "invalid_core_response"}
    current = rule_request("GET", kind, key)
    expected = dict(config, id=key) if config is not None and kind != "script" else config
    if current != expected:
        # A concurrent edit or Core normalization may explain a mismatch.
        return {"quality": "readback_mismatch", "review_required": True}
    try:
        if not check_config()["valid"]:
            raise ValueError("Core rejected the resulting configuration")
    except (OSError, ValueError):
        # Restore only while the configuration still matches this write.
        if rule_request("GET", kind, key) != current:
            return {"quality": "rollback_conflict", "review_required": True}
        restore = "DELETE" if previous is None else "POST"
        restored = rule_request(restore, kind, key, previous)
        if restored.get("result") != "ok" or rule_request("GET", kind, key) != previous:
            return {"quality": "rollback_failed", "review_required": True}
        return {"quality": "config_validation_failed", "rolled_back": True}
    return {"accepted": True, "revision": rule_revision(current),
            "backup_created": previous is not None}


def yaml_root():
    root=Path(os.environ.get("HA_CONFIG_ROOT","/config"))
    if root.is_symlink():
        raise ValueError("Symlink config root")
    root.resolve(strict=True)
    return root

def protected_yaml_path(name):
    if name not in YAML_PATHS:
        raise ValueError("Path not allowlisted")
    root=yaml_root()
    target=(root/YAML_PATHS[name]).resolve(strict=False)
    if target.parent != root and root not in target.parents:
        raise ValueError("Path escapes config root")
    cur=root
    for part in Path(YAML_PATHS[name]).parts:
        cur=cur/part
        if cur.is_symlink():
            raise ValueError("Symlink in config path")
    return target

def yaml_revision(args):
    target=protected_yaml_path(args["path"])
    if not target.exists():
        return {"path":args["path"],"exists":False,"revision":hashlib.sha256(b"").hexdigest(),"size":0}
    if not target.is_file() or target.is_symlink():
        raise ValueError("Invalid YAML file")
    data=target.read_bytes()
    return {"path":args["path"],"exists":True,"revision":hashlib.sha256(data).hexdigest(),"size":len(data)}

def save_yaml_valid(a):
    return isinstance(a,dict) and set(a)=={"path","content","expected_revision"} and isinstance(a["path"],str) and a["path"] in YAML_PATHS and isinstance(a["content"],str) and len(a["content"])<=65536 and isinstance(a["expected_revision"],str) and re.fullmatch(r"[a-f0-9]{64}",a["expected_revision"]) is not None

def save_yaml(a):
    try:
        return write_yaml(a)
    except OSError as exc:
        if exc.errno not in (errno.EACCES, errno.EPERM, errno.EROFS):
            raise
        return {"quality": "access_denied", "category": "yaml_filesystem",
                "path": a["path"]}


def write_yaml(a):
    target=protected_yaml_path(a["path"])
    before=target.read_bytes() if target.exists() else b""
    before_revision=hashlib.sha256(before).hexdigest()
    if before_revision!=a["expected_revision"]:
        raise ValueError("Stale revision")
    content=a["content"].encode("utf-8")
    if b"\x00" in content or house.SECRET.search(a["content"]) or "!secret " in a["content"].lower() or "password:" in a["content"].lower():
        raise ValueError("Secret or unsafe YAML")
    target.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".casa-",suffix=".yaml",dir=target.parent)
    backup=None
    replaced=False
    backup_dir=target.parent/".casa-backups"
    try:
        if backup_dir.is_symlink():
            raise ValueError("Unsafe backup path")
        os.fchmod(fd,0o600)
        with os.fdopen(fd,"wb") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        if target.exists():
            backup_dir.mkdir(mode=0o700,parents=True,exist_ok=True)
            os.chmod(backup_dir,0o700)
            if backup_dir.is_symlink():
                raise ValueError("Unsafe backup path")
            fd2,backup_path=tempfile.mkstemp(prefix=f"{target.name}.",suffix=".backup",dir=backup_dir)
            backup=Path(backup_path)
            os.fchmod(fd2,0o600)
            with os.fdopen(fd2,"wb") as f:
                f.write(before)
                f.flush()
                os.fsync(f.fileno())
        os.replace(tmp,target)
        replaced=True
        result=check_config()
        if not result.get("valid"):
            raise ValueError("Config validation failed")
    except Exception:
        if not replaced:
            raise
        if target.exists():
            if backup:
                restore_fd,restore_tmp=tempfile.mkstemp(prefix=".casa-rollback-",suffix=".yaml",dir=target.parent)
                try:
                    os.fchmod(restore_fd,0o600)
                    with os.fdopen(restore_fd,"wb") as f:
                        f.write(backup.read_bytes())
                        f.flush()
                        os.fsync(f.fileno())
                    os.replace(restore_tmp,target)
                finally:
                    Path(restore_tmp).unlink(missing_ok=True)
                if target.read_bytes()!=before:
                    raise RuntimeError("Rollback verification failed")
            else:
                target.unlink(missing_ok=True)
        elif backup:
            os.replace(backup,target)
            if target.read_bytes()!=before:
                raise RuntimeError("Rollback verification failed")
        raise
    finally:
        Path(tmp).unlink(missing_ok=True)
    after=target.read_bytes()
    return {"accepted":True,"path":a["path"],"revision":hashlib.sha256(after).hexdigest(),"backup_created":backup is not None}

def supervisor_diagnostics():
    out={}
    for op,key,fields in (
        ("supervisor/info","supervisor","version supported update_available"),
        ("core/info","core","version state"),
        ("host/info","host","operating_system features"),
        ("supervisor/addons","addons","addons"),
    ):
        try:
            row=house._wire(op)
        except Exception:
            continue
        if key=="addons" and isinstance(row,dict):
            out[key]=[house.fields(a,"name slug state protected") for a in row.get("addons",[])[:100] if isinstance(a,dict)]
        elif isinstance(row,dict):
            out[key]=house.fields(row,fields)
    return out

def registry_revision(kind):
    rows=house.query(f"config/{kind}_registry/list")
    return hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(",",":"),default=str).encode()).hexdigest()

def entity_registry_valid(a):
    if not isinstance(a,dict) or set(a)-{"entity_id","name","icon","area_id","disabled_by","expected_revision"} or "entity_id" not in a or "expected_revision" not in a:
        return False
    if set(a)=={"entity_id","expected_revision"}:
        return False
    if not isinstance(a["entity_id"],str) or not re.fullmatch(house.ENTITY,a["entity_id"]) or house.SECRET.search(a["entity_id"]):
        return False
    if not isinstance(a["expected_revision"],str) or not re.fullmatch(r"[a-f0-9]{64}",a["expected_revision"]):
        return False
    for key in ("name","icon","area_id","disabled_by"):
        if key not in a:
            continue
        value=a[key]
        if value is not None and not isinstance(value,str):
            return False
        if key=="name" and value is not None and (len(value)>160 or house.SECRET.search(value)):
            return False
        if key=="icon" and value is not None and not re.fullmatch(r"mdi:[a-z0-9_-]{1,100}",value):
            return False
        if key=="area_id" and value is not None and not re.fullmatch(r"[a-z0-9_]{1,100}",value):
            return False
        if key=="disabled_by" and value is not None and value not in ("user","integration"):
            return False
    return True

def edit_entity_registry(a):
    if registry_revision("entity")!=a["expected_revision"]:
        raise ValueError("Stale registry revision")
    before=next((r for r in house.query("config/entity_registry/list") if r.get("entity_id")==a["entity_id"]),None)
    if before is None:
        raise ValueError("Unknown entity")
    if "area_id" in a and a["area_id"] is not None:
        if not any(r.get("area_id")==a["area_id"] for r in house.query("config/area_registry/list")):
            raise ValueError("Unknown area")
    fields={k:a[k] for k in ("name","icon","area_id","disabled_by") if k in a}
    try:
        house._wire("config/entity_registry/update",entity_id=a["entity_id"],**fields)
        after=next((r for r in house.query("config/entity_registry/list") if r.get("entity_id")==a["entity_id"]),None)
        if after is None or any(after.get(key)!=value for key,value in fields.items()):
            raise ValueError("Readback failed")
    except Exception:
        rollback={key:before.get(key) for key in fields}
        house._wire("config/entity_registry/update",entity_id=a["entity_id"],**rollback)
        restored=next((r for r in house.query("config/entity_registry/list") if r.get("entity_id")==a["entity_id"]),None)
        if not restored or any(restored.get(key)!=value for key,value in rollback.items()):
            raise RuntimeError("Rollback verification failed")
        raise
    return {"entity_id":a["entity_id"],"updated":list(fields),"revision":registry_revision("entity")}

def device_registry_valid(a):
    if not isinstance(a,dict) or set(a)-{"device_id","name_by_user","area_id","expected_revision"} or "device_id" not in a or "expected_revision" not in a:
        return False
    if set(a)=={"device_id","expected_revision"}:
        return False
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}",a["device_id"]) or not re.fullmatch(r"[a-f0-9]{64}",a["expected_revision"]):
        return False
    if "name_by_user" in a and a["name_by_user"] is not None and (not isinstance(a["name_by_user"],str) or len(a["name_by_user"])>160 or house.SECRET.search(a["name_by_user"])):
        return False
    if "area_id" in a and a["area_id"] is not None and (not isinstance(a["area_id"],str) or not re.fullmatch(r"[a-z0-9_]{1,100}",a["area_id"])):
        return False
    return True

def edit_device_registry(a):
    if registry_revision("device")!=a["expected_revision"]:
        raise ValueError("Stale registry revision")
    before=next((r for r in house.query("config/device_registry/list") if r.get("id")==a["device_id"]),None)
    if before is None:
        raise ValueError("Unknown device")
    if "area_id" in a and a["area_id"] is not None:
        if not any(r.get("area_id")==a["area_id"] for r in house.query("config/area_registry/list")):
            raise ValueError("Unknown area")
    fields={k:a[k] for k in ("name_by_user","area_id") if k in a}
    try:
        house._wire("config/device_registry/update",device_id=a["device_id"],**fields)
        after=next((r for r in house.query("config/device_registry/list") if r.get("id")==a["device_id"]),None)
        if after is None or any(after.get(key)!=value for key,value in fields.items()):
            raise ValueError("Readback failed")
    except Exception:
        rollback={key:before.get(key) for key in fields}
        house._wire("config/device_registry/update",device_id=a["device_id"],**rollback)
        restored=next((r for r in house.query("config/device_registry/list") if r.get("id")==a["device_id"]),None)
        if not restored or any(restored.get(key)!=value for key,value in rollback.items()):
            raise RuntimeError("Rollback verification failed")
        raise
    return {"device_id":a["device_id"],"updated":list(fields),"revision":registry_revision("device")}

def area_valid(a):
    if set(a)!={"entity_id","area_id","expected_area"}:
        return False
    return isinstance(a["entity_id"],str) and bool(re.fullmatch(house.ENTITY,a["entity_id"])) and not house.SECRET.search(a["entity_id"]) and isinstance(a["area_id"],str) and bool(re.fullmatch(r"[a-z0-9_]{1,100}",a["area_id"])) and (a["expected_area"] is None or isinstance(a["expected_area"],str) and bool(re.fullmatch(r"[a-z0-9_]{1,100}",a["expected_area"])))

def assign_area(a):
    entity=a["entity_id"]
    area=a["area_id"]
    previous=a["expected_area"]
    if not any(r.get("area_id")==area for r in house.query("config/area_registry/list")):
        raise ValueError("Unknown area")
    def current():
        return next((r for r in house.query("config/entity_registry/list") if r.get("entity_id")==entity),None)
    before=current()
    if before is None or before.get("area_id")!=previous:
        raise ValueError("Stale entity")
    house._wire("config/entity_registry/update",entity_id=entity,area_id=area)
    after=current()
    if after is None or after.get("area_id")!=area:
        house._wire("config/entity_registry/update",entity_id=entity,area_id=previous)
        raise ValueError("Readback failed")
    return {"entity_id":entity,"previous_area":previous,"area_id":area}

# Dedicated web publishing: no arbitrary configuration paths or public backups.
WEB_PATH={"type":"string","pattern":r"^[a-zA-Z0-9_-]+\.(html|css|js|json|svg)$"}
WEB_TOOLS=[
 tool("home_web_revision","Read revision of a CASA Premium web asset.",{"path":WEB_PATH},["path"],True),
 tool("home_web_upload","Publish a CASA Premium text asset with automatic backup and revision check.",{"path":WEB_PATH,"content":{"type":"string","maxLength":16000},"expected_revision":REV},["path","content","expected_revision"],False),
 tool("home_web_backup","Save a private snapshot of a CASA Premium web asset.",{"path":WEB_PATH,"expected_revision":REV},["path","expected_revision"],False),
 tool("home_web_restore","Restore a private snapshot by SHA-256.",{"path":WEB_PATH,"expected_revision":REV,"backup_revision":REV},["path","expected_revision","backup_revision"],False)
]
TOOLS += WEB_TOOLS
WEB_NAMES={t["name"] for t in WEB_TOOLS}
def web_valid(name,a):
    if not isinstance(a,dict) or name not in WEB_NAMES:
        return False
    spec=next(t["inputSchema"] for t in WEB_TOOLS if t["name"]==name)
    if set(a)!=set(spec["required"]):
        return False
    for k,v in a.items():
        if not isinstance(v,str):
            return False
        rule=spec["properties"][k]
        if "pattern" in rule and not re.fullmatch(rule["pattern"],v):
            return False
        if k=="content" and (len(v.encode("utf-8"))>16000 or "\x00" in v):
            return False
    return True

def web_path(parts):
    root=yaml_root()
    cur=root
    for part in parts:
        cur=cur/part
        if cur.is_symlink():
            raise ValueError("Unsafe web path")
    return cur

def web_digest(data):
    return hashlib.sha256(data).hexdigest()

def web_read(path):
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError("Unsafe web file")
    if not path.exists():
        return None
    with path.open("rb") as f:
        data=f.read(1048577)
    if len(data)>1048576:
        raise ValueError("Asset too large")
    return data

def web_write(path,data,mode):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".casa-web-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            os.fchmod(f.fileno(),mode)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        Path(tmp).unlink(missing_ok=True)

def web_run(name,a):
    if not enabled() or not web_valid(name,a):
        raise PermissionError
    path=web_path(("www","casa-premium",a["path"]))
    before=web_read(path)
    revision=web_digest(before or b"")
    out={"path":a["path"],"revision":revision,"exists":before is not None,"size":len(before or b"")}
    if name=="home_web_revision":
        return out
    if a["expected_revision"]!=revision:
        return {"quality":"stale_revision","revision":revision}
    def backup(data):
        if data is None:
            return None
        digest=web_digest(data)
        dest=web_path((".casa-web-backups",a["path"],digest))
        if web_read(dest)!=data:
            web_write(dest,data,0o600)
        return digest
    if name=="home_web_backup":
        return dict(out,backup_revision=backup(before))
    if name=="home_web_restore":
        data=web_read(web_path((".casa-web-backups",a["path"],a["backup_revision"])))
        if data is None or web_digest(data)!=a["backup_revision"]:
            return {"quality":"backup_not_found"}
    else:
        data=a["content"].encode("utf-8")
    saved=backup(before)
    web_write(path,data,0o644)
    if web_read(path)!=data:
        if before is None:
            path.unlink(missing_ok=True)
        else:
            web_write(path,before,0o644)
        return {"quality":"readback_failed"}
    return {"accepted":True,"path":a["path"],"revision":web_digest(data),"backup_revision":saved,"size":len(data)}
