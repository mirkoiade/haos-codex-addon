"""Fixed premium Home composition; no caller-supplied JavaScript."""
import json

def card(entity, name, icon, color="#FFB547"):
    return {
        "type": "custom:button-card", "entity": entity, "name": name,
        "icon": icon, "show_state": True,
        "tap_action": {"action": "more-info"},
        "styles": {
            "card": [{"background": "#24272D"}, {"border-radius": "20px"}, {"padding": "18px"}, {"height": "112px"}],
            "icon": [{"color": color}, {"width": "30px"}],
            "name": [{"font-size": "14px"}, {"color": "#B8BDC7"}],
            "state": [{"font-size": "24px"}, {"font-weight": "600"}, {"color": "#F4F4F5"}]
        }
    }

def compose(before, states=None):
    config=json.loads(json.dumps(before))
    homes=[i for i,v in enumerate(config["views"]) if v.get("path")=="home"]
    pilots=[v for v in config["views"] if v.get("path")=="casa-3d"]
    if len(homes)!=1 or len(pilots)!=1 or len(pilots[0].get("cards",[]))!=1:
        raise ValueError("Unexpected dashboard structure")
    pilot=pilots[0]["cards"][0]
    if pilot.get("type")!="custom:casa-3d-card-gha-45036025943-1":
        raise ValueError("Unexpected 3D card")
    def nav(name,icon,path):
        return {"type":"custom:button-card","name":name,"icon":icon,
                "tap_action":{"action":"navigate","navigation_path":"/casa-premium-test/"+path},
                "styles":{"card":[{"background":"#24272D"},{"border-radius":"18px"},{"height":"76px"}],"icon":[{"color":"#FFB547"},{"width":"28px"}]}}
    def section(cards):
        return {"type":"grid","cards":cards}
    def light(entity,name):
        c=card(entity,name,"mdi:lightbulb")
        c["tap_action"]={"action":"toggle"}
        return c
    config["views"][homes[0]]={
        "title":"Casa","path":"home","icon":"mdi:home","type":"sections","max_columns":3,
        "theme":"Casa Premium","sections":[
            section([{"type":"heading","heading":"CASA PREMIUM","heading_style":"title"},
                     {"type":"weather-forecast","entity":"weather.forecast_casa","show_forecast":False},
                     card("person.mirko","Mirko","mdi:account"),
                     card("person.oxana","Oxana","mdi:account"),
                     card("sensor.shellywalldisplay_000822454d45_temperature","Comfort","mdi:thermometer"),
                     card("sensor.shellywalldisplay_000822454d45_humidity","Umidità","mdi:water-percent")]),
            section([{"type":"heading","heading":"Casa interattiva","heading_style":"title"},
                     pilot,nav("Apri Casa 3D","mdi:home-floor-0","casa-3d")]),
            section([{"type":"heading","heading":"Controllo ambienti","heading_style":"title"},
                     card("sensor.shellyproem50_08f9e0e6a65c_em0_power_2","Potenza casa","mdi:flash"),
                     light("switch.shelly1_34945479f0b3","Soggiorno"),
                     light("switch.shelly1_3494547a62e8","Cucina"),
                     light("switch.shelly1_34945478d5db","Camera"),
                     light("switch.luce_mobile_ingresso","Ingresso")]),
            section([nav("Luci","mdi:lightbulb-group","luci"),nav("Clima","mdi:air-conditioner","clima"),nav("Energia","mdi:flash","energia"),nav("Sicurezza","mdi:shield-home","sicurezza")])
        ]}
    if states is not None:
        def available(entity):
            return isinstance(entity,str) and entity in states and states[entity] not in ("unknown","unavailable",None)
        def clean(node):
            if isinstance(node,dict) and node.get("type")=="custom:casa-3d-card-gha-45036025943-1":
                return node
            if isinstance(node,list):
                cleaned=[]
                for child in node:
                    if isinstance(child,dict) and child.get("type")=="custom:casa-3d-card-gha-45036025943-1":
                        cleaned.append(child)
                        continue
                    if isinstance(child,dict) and isinstance(child.get("entity"),str):
                        if not available(child["entity"]):
                            continue
                    if isinstance(child,dict) and isinstance(child.get("entities"),list):
                        child=dict(child)
                        child["entities"]=[entity for entity in child["entities"] if available(entity)]
                        if not child["entities"]:
                            continue
                    cleaned.append(clean(child))
                return cleaned
            if isinstance(node,dict):
                return {key:clean(value) for key,value in node.items()}
            return node
        config["views"][homes[0]]=clean(config["views"][homes[0]])
    for view in config["views"]:
        if view.get("path")=="home" and view.get("type")=="sections":
            view["grid_options"]={"columns":12,"rows":12}
            for section_node in view.get("sections",[]):
                if isinstance(section_node,dict):
                    section_node["grid_options"]={"columns":12,"rows":6}
    return config
