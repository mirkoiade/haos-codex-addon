"""Fixed CASA Premium PRISM composition; no caller-supplied JavaScript or templates."""
import json


AMBER = "#FFB547"
ANTHRACITE = "#24272D"


def card(entity, name, icon):
    return {
        "type": "custom:mushroom-entity-card",
        "entity": entity,
        "name": name,
        "icon": icon,
        "layout": "horizontal",
        "tap_action": {"action": "more-info"},
        "card_mod": {
            "style": (
                "ha-card { background: rgba(36,39,45,0.78); "
                "backdrop-filter: blur(12px); border-radius: 16px; "
                "border: 1px solid rgba(255,181,71,0.10); "
                "box-shadow: 0 10px 24px rgba(0,0,0,0.35); }"
            )
        },
    }


def nav(name, path, icon):
    return {
        "type": "custom:mushroom-template-card",
        "primary": name,
        "icon": icon,
        "layout": "horizontal",
        "tap_action": {
            "action": "navigate",
            "navigation_path": "/casa-premium-test/" + path,
        },
        "card_mod": {
            "style": (
                "ha-card { background: rgba(36,39,45,0.82); "
                "border-radius: 16px; backdrop-filter: blur(12px); "
                "border: 1px solid rgba(255,181,71,0.10); } "
                "mushroom-shape-icon { --icon-color: " + AMBER + "; }"
            )
        },
    }


def person_card(entity, name, states):
    active = states is not None and states.get(entity) == "home"
    glow = "rgba(255,181,71,0.45)" if active else "rgba(184,189,199,0.14)"
    animation = "@keyframes presence-pulse {0%,100%{transform:scale(1)}50%{transform:scale(1.035)}} ha-card { animation:presence-pulse 3.2s ease-in-out infinite; }" if active else ""
    return {
        "type": "custom:mushroom-entity-card",
        "entity": entity,
        "name": name,
        "icon": "mdi:account",
        "layout": "horizontal",
        "tap_action": {"action": "more-info"},
        "card_mod": {
            "style": (
                "ha-card { background:rgba(36,39,45,0.78); border-radius:18px; "
                "border:1px solid " + glow + "; backdrop-filter:blur(12px); } "
                "mushroom-shape-icon { filter:drop-shadow(0 0 8px " + glow + "); } " + animation
            )
        },
    }


def compose(before, states=None, agenda=None):
    config = json.loads(json.dumps(before))
    homes = [i for i, view in enumerate(config["views"]) if view.get("path") == "home"]
    pilots = [view for view in config["views"] if view.get("path") == "casa-3d"]
    if len(homes) != 1 or len(pilots) != 1 or len(pilots[0].get("cards", [])) != 1:
        raise ValueError("Unexpected dashboard structure")
    pilot = pilots[0]["cards"][0]
    if pilot.get("type") != "custom:casa-3d-card-gha-45036025943-1":
        raise ValueError("Unexpected 3D card")

    def available(entity):
        if states is None:
            return True
        return isinstance(entity, str) and entity in states and states[entity] not in ("unknown", "unavailable", None)

    sidebar = []
    camera = {
        "type": "picture-entity",
        "entity": "camera.camera_soggiorno_scorrevole",
        "camera_view": "live",
        "show_name": False,
        "show_state": False,
        "aspect_ratio": "16:9",
        "tap_action": {"action": "more-info"},
        "card_mod": {"style": "ha-card { border-radius:20px; overflow:hidden; border:1px solid rgba(255,181,71,0.14); box-shadow:0 8px 22px rgba(0,0,0,0.45); }"},
    }
    if available(camera["entity"]):
        sidebar.append(camera)

    sidebar.extend([
        {
            "type": "markdown",
            "content": "Ora locale",
            "card_mod": {"style": "ha-card { background:none; border:none; box-shadow:none; text-align:center; }"}
        },
        {
            "type": "weather-forecast",
            "entity": "weather.forecast_casa",
            "show_forecast": False,
            "card_mod": {"style": "ha-card { background:rgba(36,39,45,0.72); border-radius:16px; backdrop-filter:blur(12px); border:none; }"}
        },
    ])

    energy = [
        card("sensor.shellyproem50_08f9e0e6a65c_em0_power_2", "Potenza casa", "mdi:flash"),
        card("sensor.samsung_windfree_208_potenza", "Potenza soggiorno", "mdi:thermometer"),
    ]
    sidebar.extend([item for item in energy if available(item["entity"])])

    chips = [
        {"type": "template", "content": "Casa", "icon": "mdi:home", "tap_action": {"action": "navigate", "navigation_path": "/casa-premium-test/home"}},
        {"type": "template", "content": "Luci", "icon": "mdi:lightbulb-group", "tap_action": {"action": "navigate", "navigation_path": "/casa-premium-test/luci"}},
        {"type": "template", "content": "Clima", "icon": "mdi:thermostat", "tap_action": {"action": "navigate", "navigation_path": "/casa-premium-test/clima"}},
        {"type": "template", "content": "Energia", "icon": "mdi:flash", "tap_action": {"action": "navigate", "navigation_path": "/casa-premium-test/energia"}},
        {"type": "template", "content": "Camera", "icon": "mdi:shield-home", "tap_action": {"action": "navigate", "navigation_path": "/casa-premium-test/sicurezza"}},
    ]

    controls = [
        nav("Luci e tapparelle", "luci", "mdi:lightbulb-group"),
        nav("Clima", "clima", "mdi:thermostat"),
        nav("Energia", "energia", "mdi:flash"),
        nav("Sicurezza", "sicurezza", "mdi:shield-home"),
        nav("Casa 3D", "casa-3d", "mdi:home-floor-0"),
    ]

    agenda_cards = []
    if isinstance(agenda, dict) and agenda.get("quality") == "valid":
        for appointment in agenda.get("appointments", [])[:10]:
            agenda_cards.append({
                "type": "markdown",
                "content": (
                    "### " + appointment["time"] + "\n"
                    + appointment["service"] + "\n"
                    + ("Confermato" if appointment["status"] == "confirmed" else "Programmato")
                ),
                "card_mod": {
                    "style": (
                        "ha-card { min-width:170px; background:rgba(36,39,45,0.82); "
                        "border-radius:16px; border:1px solid rgba(255,181,71,0.12); "
                        "backdrop-filter:blur(12px); text-align:center; } "
                        "h3 { color:#FFB547; margin:8px 0; }"
                    )
                },
            })
    if not agenda_cards:
        reason = "Agenda CRM da configurare"
        if isinstance(agenda, dict) and agenda.get("quality") == "not_configured":
            reason = "Agenda PMU autenticata non configurata"
        elif isinstance(agenda, dict) and agenda.get("quality") == "valid":
            reason = "Nessun appuntamento verificato oggi"
        agenda_cards.append({
            "type": "markdown",
            "content": reason,
            "card_mod": {"style": "ha-card { background:rgba(36,39,45,0.82); border-radius:16px; border:1px solid rgba(255,181,71,0.10); text-align:center; }"},
        })

    crm_card = {
        "type": "custom:mushroom-template-card",
        "primary": "Apri CRM PMU",
        "secondary": "Produzione",
        "icon": "mdi:calendar-account",
        "layout": "horizontal",
        "tap_action": {"action": "url", "url": "https://rococo-smakager-242521.netlify.app/"},
        "card_mod": {"style": "ha-card { background:rgba(36,39,45,0.82); border-radius:16px; border:1px solid rgba(255,181,71,0.12); } mushroom-shape-icon { --icon-color:#FFB547; }"},
    }

    person_cards = [
        person_card("person.mirko", "Mirko", states),
        person_card("person.oxana", "Oxana", states),
    ]
    person_cards = [item for item in person_cards if available(item["entity"])]

    main = [
        {
            "type": "custom:mushroom-chips-card",
            "alignment": "center",
            "chips": chips,
            "card_mod": {"style": "ha-card { background:rgba(36,39,45,0.78); border-radius:18px; border:1px solid rgba(255,181,71,0.10); backdrop-filter:blur(12px); }"},
        },
        {
            "type": "custom:layout-card",
            "layout_type": "custom:grid-layout",
            "layout": {
                "grid-template-columns": "repeat(2, minmax(0, 1fr))",
                "grid-gap": "10px",
                "mediaquery": {"(max-width: 800px)": {"grid-template-columns": "minmax(0, 1fr)", "grid-gap": "8px"}},
            },
            "cards": person_cards,
        },
        {
            "type": "custom:layout-card",
            "layout_type": "custom:grid-layout",
            "layout": {
                "grid-template-columns": "repeat(auto-fit, minmax(170px, 1fr))",
                "grid-gap": "10px",
                "mediaquery": {"(max-width: 800px)": {"grid-template-columns": "repeat(2, minmax(0, 1fr))", "grid-gap": "8px"}},
            },
            "cards": agenda_cards,
        },
        crm_card,
        {
            "type": "custom:layout-card",
            "layout_type": "custom:grid-layout",
            "layout": {
                "grid-template-columns": "repeat(3, minmax(0, 1fr))",
                "grid-gap": "12px",
                "mediaquery": {
                    "(max-width: 1200px)": {"grid-template-columns": "repeat(2, minmax(0, 1fr))"},
                    "(max-width: 800px)": {"grid-template-columns": "minmax(0, 1fr)", "grid-gap": "8px"},
                },
            },
            "cards": controls,
        },
        {
            "type": "custom:layout-card",
            "layout_type": "custom:grid-layout",
            "layout": {
                "grid-template-columns": "repeat(2, minmax(0, 1fr))",
                "grid-gap": "12px",
                "mediaquery": {"(max-width: 800px)": {"grid-template-columns": "minmax(0, 1fr)", "grid-gap": "8px"}},
            },
            "cards": [
                pilot,
                card("sensor.shellywalldisplay_000822454d45_temperature", "Temperatura", "mdi:thermometer"),
            ],
        },
    ]

    prism_home = {
        "title": "Casa",
        "path": "home",
        "icon": "mdi:home",
        "type": "custom:grid-layout",
        "theme": "Casa Premium",
        "background": "transparent",
        "layout": {
            "grid-template-columns": "240px minmax(0, 1fr)",
            "grid-template-rows": "auto",
            "grid-template-areas": '"sidebar main"',
            "mediaquery": {
                "(max-width: 1200px)": {
                    "grid-template-columns": "220px minmax(0, 1fr)",
                    "grid-template-areas": '"sidebar main"',
                },
                "(max-width: 800px)": {
                    "grid-template-columns": "minmax(0, 1fr)",
                    "grid-template-areas": '"sidebar" "main"',
                },
            },
        },
        "card_mod": {
            "style": (
                "hui-view { background:" + ANTHRACITE + " !important; "
                "overflow-x:hidden; } ha-app-layout { background:" + ANTHRACITE + " !important; }"
            )
        },
        "cards": [
            {"type": "vertical-stack", "view_layout": {"grid_area": "sidebar"}, "cards": sidebar},
            {"type": "vertical-stack", "view_layout": {"grid_area": "main"}, "cards": main},
        ],
    }
    config["views"][homes[0]] = prism_home
    return config
