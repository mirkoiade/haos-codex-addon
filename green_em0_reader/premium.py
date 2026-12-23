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


def compose(before, states=None):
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
        {
            "type": "markdown",
            "content": "Agenda - entita da collegare",
            "card_mod": {"style": "ha-card { background:rgba(36,39,45,0.72); border-radius:16px; border:none; }"}
        },
    ])

    energy = [
        card("sensor.shellyproem50_08f9e0e6a65c_em0_power_2", "Potenza casa", "mdi:flash"),
        card("sensor.samsung_windfree_208_potenza", "Potenza soggiorno", "mdi:thermometer"),
    ]
    sidebar.extend([item for item in energy if available(item["entity"])])
    sidebar.append({
        "type": "markdown",
        "content": "CRM PMU - collegamento da configurare",
        "card_mod": {"style": "ha-card { background:rgba(36,39,45,0.72); border-radius:16px; border:1px solid rgba(255,181,71,0.10); }"}
    })

    chips = [
        {"type": "template", "content": "CASA", "tap_action": {"action": "navigate", "navigation_path": "/casa-premium-test/home"}},
        {"type": "template", "content": "LUCI", "tap_action": {"action": "navigate", "navigation_path": "/casa-premium-test/luci"}},
        {"type": "template", "content": "CLIMA", "tap_action": {"action": "navigate", "navigation_path": "/casa-premium-test/clima"}},
        {"type": "template", "content": "ENERGIA", "tap_action": {"action": "navigate", "navigation_path": "/casa-premium-test/energia"}},
        {"type": "template", "content": "SICUREZZA", "tap_action": {"action": "navigate", "navigation_path": "/casa-premium-test/sicurezza"}},
    ]

    controls = [
        nav("Luci e tapparelle", "luci", "mdi:lightbulb-group"),
        nav("Clima", "clima", "mdi:thermostat"),
        nav("Energia", "energia", "mdi:flash"),
        nav("Sicurezza", "sicurezza", "mdi:shield-home"),
        nav("Casa 3D", "casa-3d", "mdi:home-floor-0"),
    ]

    main = [
        {
            "type": "custom:mushroom-chips-card",
            "alignment": "center",
            "chips": chips,
            "card_mod": {"style": "ha-card { background:rgba(36,39,45,0.78); border-radius:50px; border:1px solid rgba(255,181,71,0.10); backdrop-filter:blur(12px); }"},
        },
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
