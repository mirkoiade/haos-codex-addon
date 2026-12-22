"""Opt-in advanced administration; fixed operations, no raw command forwarding."""
import os
import re
import json
import house
import admin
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
    tool("home_advanced_integration_audit","List integration domains and entry status, without credentials or configuration payloads.",{},[],True),
    tool("home_advanced_reload_themes","Reload frontend themes through the fixed Home Assistant service.",{},[],False)
]
def enabled():
    return os.environ.get("HOUSE_ADVANCED")=="1" and os.environ.get("HOUSE_ADMIN")=="1"
def valid(name,args):
    if not isinstance(args,dict):
        return False
    if name in {"home_advanced_dashboard_audit","home_advanced_resources","home_advanced_check_config","home_advanced_integration_audit","home_advanced_reload_themes"}:
        return args=={}
    if name=="home_advanced_command":
        return command_valid(args)
    if name=="home_advanced_assign_entity_area":
        return area_valid(args)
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
    conn=HTTPConnection("supervisor",timeout=30)
    try:
        conn.request("POST","/core/api/config/core/check_config",headers={"Authorization":"Bearer "+os.environ["SUPERVISOR_TOKEN"],"Content-Type":"application/json"},body="{}")
        response=conn.getresponse()
        raw=response.read(65537)
        if response.status!=200 or len(raw)>65536:
            raise ValueError("Config check failed")
        result=json.loads(raw)
        return {"valid":result.get("result")=="valid"}
    finally:
        conn.close()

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
