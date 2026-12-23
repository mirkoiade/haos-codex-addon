import json
import unittest
from unittest.mock import patch
import tempfile
from pathlib import Path
import admin
import pmu

CONFIG = {"title":"CASA","views":[{"title":"Home","path":"home","type":"sections","sections":[{"type":"grid","cards":[{"type":"tile","entity":"light.a"}]}]}]}

class AdminTests(unittest.TestCase):
    def test_validate(self):
        self.assertEqual(admin.validate(CONFIG),CONFIG)
        for card in [{"type":"markdown","content":"{{ secret }}"},{"type":"button","tap_action":{"action":"call-service","service":"homeassistant.restart"}},{"type":"tile","entity":"../bad"}]:
            with self.assertRaises(ValueError):
                admin.validate({"views":[{"cards":[card]}]})
    @patch.dict("os.environ",{"HOUSE_ADMIN":"0"})
    @patch("house._wire")
    def test_disabled(self,wire):
        with self.assertRaises(PermissionError):
            admin.apply(CONFIG,"x")
        wire.assert_not_called()
    @patch.dict("os.environ",{"HOUSE_ADMIN":"1"})
    @patch("house.query")
    @patch("house._wire")
    def test_apply(self,wire,query):
        before={"views":[]}
        query.side_effect=[[{"entity_id":"light.a"}],before,CONFIG]
        with tempfile.TemporaryDirectory() as d, patch.object(admin,"BACKUP",Path(d)):
            result=admin.apply(CONFIG,admin.digest(before))
            self.assertTrue(result["backup_created"])
            self.assertEqual(len(list(Path(d).iterdir())),1)
        wire.assert_called_once_with("lovelace/config/save",url_path=admin.PATH,config=CONFIG)

    @patch.dict("os.environ",{"HOUSE_ADMIN":"1"})
    @patch("house.query")
    @patch("house._wire")
    def test_restore_pilot(self,wire,query):
        card={"type":"custom:casa-3d-card-gha-45036025943-1","writes_enabled":True,"mapping":{"light":{"entity":"light.a","allow":["toggle"]}}}
        before={"views":[CONFIG["views"][0],{"path":"casa-3d","cards":[{"type":card["type"]}]}]}
        pilot={"views":[{"title":"Pilot","path":"casa-3d-collaudo","cards":[card]}]}
        after={"views":[before["views"][0],dict(pilot["views"][0],title="Casa 3D",path="casa-3d",icon="mdi:home-floor-0")]}
        query.side_effect=[before,pilot,after]
        with tempfile.TemporaryDirectory() as d, patch.object(admin,"BACKUP",Path(d)):
            self.assertEqual(admin.restore_pilot(admin.digest(before))["revision"],admin.digest(after))
            self.assertEqual(json.loads(next(Path(d).iterdir()).read_text()),before)
        wire.assert_called_once_with("lovelace/config/save",url_path=admin.PATH,config=after)
    @patch.dict("os.environ",{"HOUSE_ADMIN":"1"})
    @patch("house.query",return_value=CONFIG)
    @patch("house._wire")
    def test_restore_stale(self,wire,query):
        with self.assertRaises(ValueError):
            admin.restore_pilot("0"*64)
        wire.assert_not_called()

    @patch.dict("os.environ",{"HOUSE_ADMIN":"1"})
    @patch("house.query")
    @patch("house._wire")
    def test_replace_home_preserves_pilot(self,wire,query):
        pilot={"path":"casa-3d","cards":[{"type":"custom:casa-3d-card-gha-45036025943-1","writes_enabled":True}]}
        before={"views":[CONFIG["views"][0],pilot]}
        view=dict(CONFIG["views"][0],title="Premium")
        after={"views":[view,pilot]}
        query.side_effect=[[{"entity_id":"light.a"}],before,after]
        with tempfile.TemporaryDirectory() as d, patch.object(admin,"BACKUP",Path(d)):
            self.assertEqual(admin.replace_home(view,admin.digest(before))["revision"],admin.digest(after))
            self.assertEqual(json.loads(next(Path(d).iterdir()).read_text()),before)
        wire.assert_called_once_with("lovelace/config/save",url_path=admin.PATH,config=after)

    def test_native_style(self):
        card={"type":"tile","entity":"light.a","color":"amber","grid_options":{"columns":6,"rows":2}}
        config={"views":[{"path":"home","type":"sections","sections":[{"type":"grid","cards":[card]}]}]}
        self.assertEqual(admin.validate(config),config)
        for extra in [{"color":"arbitrary"},{"grid_options":{"columns":99}},{"theme":"unknown"},{"card_mod":{"style":"@import url(https://example.invalid/a.css);"}}]:
            with self.assertRaises(ValueError):
                admin.validate({"views":[{"cards":[dict(card,**extra)]}]})

    def test_style_preserves_pilot(self):
        pilot={"path":"casa-3d","cards":[{"type":"tile","entity":"light.a","mapping":{"keep":True}}]}
        before={"views":[CONFIG["views"][0],pilot]}
        after=admin.styled_config(before)
        self.assertEqual(after["views"][1],pilot)
        self.assertEqual(after["views"][0]["sections"][0]["cards"][0]["color"],"amber")
        self.assertNotIn("color",before["views"][0]["sections"][0]["cards"][0])
        self.assertEqual(admin.styled_config(after),after)

    @patch.dict("os.environ",{"HOUSE_ADMIN":"1"})
    @patch("house.query",return_value=CONFIG)
    @patch("house._wire")
    def test_style_stale(self,wire,query):
        with self.assertRaises(ValueError):
            admin.style_dashboard("0"*64)
        wire.assert_not_called()

    @patch.dict("os.environ",{"HOUSE_ADMIN":"1"})
    @patch("house.query")
    @patch("house._wire")
    def test_apply_readback_mismatch_rolls_back(self,wire,query):
        before={"views":[]}
        wrong={"views":[{"wrong":True}]}
        query.side_effect=[[{"entity_id":"light.a"}],before,wrong,before]
        with tempfile.TemporaryDirectory() as d, patch.object(admin,"BACKUP",Path(d)):
            with self.assertRaises(ValueError):
                admin.apply(CONFIG,admin.digest(before))
        self.assertEqual(wire.call_count,2)
        self.assertEqual(wire.call_args_list[-1].kwargs["config"],before)

    @patch.dict("os.environ",{},clear=True)
    def test_pmu_agenda_requires_authenticated_token(self):
        result=pmu.read_agenda("2026-12-23")
        self.assertEqual(result["quality"],"not_configured")
        self.assertEqual(result["appointments"],[])

    @patch.dict("os.environ",{"PMU_ACCESS_TOKEN":"a"*64})
    @patch("pmu.urlopen")
    def test_pmu_agenda_returns_only_safe_fields(self,urlopen):
        class Response:
            status=200
            def __enter__(self): return self
            def __exit__(self,*args): return False
            def read(self,_limit):
                return json.dumps([{
                    "id":"12345678-1234-1234-1234-123456789abc",
                    "starts_at":"2026-12-23T10:30:00+01:00",
                    "ends_at":"2026-12-23T11:15:00+01:00",
                    "service":"Laminazione sopracciglia",
                    "status":"confirmed",
                    "client_name":"Dato sensibile",
                }]).encode()
        urlopen.return_value=Response()
        result=pmu.read_agenda("2026-12-23")
        self.assertEqual(result["quality"],"valid")
        self.assertEqual(result["appointments"][0]["service"],"Laminazione sopracciglia")
        self.assertNotIn("client_name",json.dumps(result))
        request=urlopen.call_args.args[0]
        self.assertIn("/rest/v1/appointments?",request.full_url)
        self.assertEqual(request.headers["Authorization"],"Bearer "+"a"*64)

    def test_prism_validation_accepts_card_mod_and_layout_card(self):
        import premium
        pilot={"path":"casa-3d","cards":[{"type":"custom:casa-3d-card-gha-45036025943-1","opaque":{"x":1}}]}
        view=premium.compose({"views":[{"path":"home"},pilot]},{"camera.camera_soggiorno_scorrevole":"idle"},{"quality":"valid","appointments":[]})
        admin.validate_prism_home(view["views"][0])

    def test_prism_validation_rejects_templates_services_and_css_resources(self):
        import premium
        pilot={"path":"casa-3d","cards":[{"type":"custom:casa-3d-card-gha-45036025943-1"}]}
        view=premium.compose({"views":[{"path":"home"},pilot]},{"camera.camera_soggiorno_scorrevole":"idle"})
        home=view["views"][0]
        bad=json.loads(json.dumps(home))
        bad["cards"][1]["cards"][0]["chips"][0]["tap_action"]={"action":"call-service","service":"homeassistant.restart"}
        with self.assertRaises(ValueError):
            admin.validate_prism_home(bad)
        bad=json.loads(json.dumps(home))
        bad["cards"][0]["cards"][0]["card_mod"]={"style":"@import url(https://example.invalid/a.css);"}
        with self.assertRaises(ValueError):
            admin.validate_prism_home(bad)
        bad=json.loads(json.dumps(home))
        bad["cards"][1]["cards"][0]["chips"][0]["content"]="{{ states('sensor.secret') }}"
        with self.assertRaises(ValueError):
            admin.validate_prism_home(bad)

    def test_prism_validation_accepts_only_fixed_crm_url(self):
        action={"action":"url","url":"https://rococo-smakager-242521.netlify.app/"}
        self.assertTrue(admin.valid_action(action))
        action["url"]="https://example.invalid/"
        self.assertFalse(admin.valid_action(action))


class PremiumTests(unittest.TestCase):
    def test_premium_layout_is_responsive_and_preserves_amber_theme(self):
        import premium
        pilot={"path":"casa-3d","cards":[{"type":"custom:casa-3d-card-gha-45036025943-1","opaque":{"x":1}}]}
        before={"views":[{"path":"home"},pilot]}
        after=premium.compose(before,{"light.present":"on","camera.camera_soggiorno_scorrevole":"idle"})
        home=after["views"][0]
        self.assertEqual(home["type"],"custom:grid-layout")
        self.assertEqual(home["layout"]["grid-template-columns"],"240px minmax(0, 1fr)")
        self.assertIn("(max-width: 800px)",home["layout"]["mediaquery"])
        self.assertIn("(max-width: 1200px)",home["layout"]["mediaquery"])
        self.assertEqual(home["theme"],"Casa Premium")
        serialized=json.dumps(after)
        self.assertIn("#24272D",serialized)
        self.assertIn("#FFB547",serialized)
        self.assertIn("camera.camera_soggiorno_scorrevole",serialized)
        self.assertIn("CRM PMU",serialized)
        self.assertIn("Apri CRM PMU",serialized)
        self.assertIn("https://rococo-smakager-242521.netlify.app/",serialized)
        self.assertNotIn("Agenda - entita da collegare",serialized)
        self.assertIn("Casa 3D",serialized)

    def test_agenda_is_horizontal_anonymized_and_has_no_demo_data(self):
        import premium
        pilot={"path":"casa-3d","cards":[{"type":"custom:casa-3d-card-gha-45036025943-1"}]}
        agenda={"quality":"valid","appointments":[
            {"id":"0"*36,"time":"09:30","service":"Laminazione sopracciglia","status":"confirmed"},
            {"id":"1"*36,"time":"11:00","service":"Microblading","status":"scheduled"},
        ]}
        after=premium.compose({"views":[{"path":"home"},pilot]},{},agenda)
        serialized=json.dumps(after)
        self.assertIn("09:30",serialized)
        self.assertIn("Laminazione sopracciglia",serialized)
        self.assertNotIn("Nominativo cliente",serialized)

    def test_composition_preserves_original(self):
        import premium
        pilot={"path":"casa-3d","cards":[{"type":"custom:casa-3d-card-gha-45036025943-1","opaque":{"x":1}}]}
        before={"views":[{"path":"home"},pilot,{"path":"energia","cards":[]}]}
        after=premium.compose(before)
        self.assertEqual(after["views"][1:],before["views"][1:])
        self.assertEqual(after["views"][0]["cards"][1]["cards"][5]["cards"][0],pilot["cards"][0])
        self.assertEqual(before["views"][0],{"path":"home"})
        self.assertEqual(premium.compose(after),after)

    def test_missing_pilot_rejected(self):
        import premium
        with self.assertRaises(ValueError):
            premium.compose({"views":[{"path":"home"}]})

    def test_missing_entities_are_removed_without_mapping(self):
        import premium
        pilot={"path":"casa-3d","cards":[{"type":"custom:casa-3d-card-gha-45036025943-1","opaque":{"x":1}}]}
        before={"views":[{"path":"home"},pilot]}
        after=premium.compose(before,{"light.present":"on","light.missing":"unavailable"})
        serialized=json.dumps(after)
        self.assertNotIn("person.mirko",serialized)
        self.assertIn(pilot["cards"][0],after["views"][1]["cards"])

    def test_preflight_preserves_nested_pilot_and_other_views(self):
        import premium
        pilot={"path":"casa-3d","cards":[{"type":"custom:casa-3d-card-gha-45036025943-1","entity":"light.offline","mapping":[{"entity":"light.offline"},{"entities":["light.offline"]}]}]}
        energy={"path":"energia","cards":[{"type":"history-graph","entities":["sensor.offline"]}]}
        heating={"path":"riscaldamento","cards":[{"type":"tile","entity":"climate.offline"}]}
        before={"views":[{"path":"home"},pilot,energy,heating]}
        after=premium.compose(before,{})
        self.assertEqual(after["views"][1:],before["views"][1:])
        self.assertEqual(after["views"][0]["cards"][1]["cards"][5]["cards"][0],pilot["cards"][0])
        self.assertEqual(premium.compose(after,{}),after)
