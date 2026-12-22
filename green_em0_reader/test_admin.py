import json
import unittest
from unittest.mock import patch
import tempfile
from pathlib import Path
import admin

CONFIG = {"title":"CASA","views":[{"title":"Home","path":"home","type":"sections","sections":[{"type":"grid","cards":[{"type":"tile","entity":"light.a"}]}]}]}

class AdminTests(unittest.TestCase):
    def test_validate(self):
        self.assertEqual(admin.validate(CONFIG),CONFIG)
        for card in [{"type":"markdown","content":"bad"},{"type":"button","tap_action":{"action":"call-service","service":"homeassistant.restart"}},{"type":"tile","entity":"../bad"}]:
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
        for extra in [{"color":"arbitrary"},{"grid_options":{"columns":99}},{"theme":"unknown"},{"card_mod":{"style":"anything"}}]:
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


class PremiumTests(unittest.TestCase):
    def test_premium_layout_is_responsive_and_preserves_amber_theme(self):
        import premium
        pilot={"path":"casa-3d","cards":[{"type":"custom:casa-3d-card-gha-45036025943-1","opaque":{"x":1}}]}
        before={"views":[{"path":"home"},pilot]}
        after=premium.compose(before,{"light.present":"on"})
        home=after["views"][0]
        self.assertEqual(home["grid_options"],{"columns":12,"rows":12})
        self.assertEqual(home["max_columns"],3)
        self.assertEqual(home["theme"],"Casa Premium")
        serialized=json.dumps(after)
        self.assertIn("#24272D",serialized)
        self.assertIn("#FFB547",serialized)
        for section in home["sections"]:
            self.assertEqual(section["grid_options"],{"columns":12,"rows":6})
    def test_composition_preserves_original(self):
        import premium
        pilot={"path":"casa-3d","cards":[{"type":"custom:casa-3d-card-gha-45036025943-1","opaque":{"x":1}}]}
        before={"views":[{"path":"home"},pilot,{"path":"energia","cards":[]}]}
        after=premium.compose(before)
        self.assertEqual(after["views"][1:],before["views"][1:])
        self.assertEqual(after["views"][0]["sections"][1]["cards"][1],pilot["cards"][0])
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
        entities=[card.get("entity") for section in after["views"][0]["sections"] for card in section.get("cards",[]) if isinstance(card,dict) and card.get("entity")]
        self.assertNotIn("person.mirko",entities)
        self.assertIn(pilot["cards"][0],after["views"][1]["cards"])

    def test_preflight_preserves_nested_pilot_and_other_views(self):
        import premium
        pilot={"path":"casa-3d","cards":[{"type":"custom:casa-3d-card-gha-45036025943-1","entity":"light.offline","mapping":[{"entity":"light.offline"},{"entities":["light.offline"]}]}]}
        energy={"path":"energia","cards":[{"type":"history-graph","entities":["sensor.offline"]}]}
        heating={"path":"riscaldamento","cards":[{"type":"tile","entity":"climate.offline"}]}
        before={"views":[{"path":"home"},pilot,energy,heating]}
        after=premium.compose(before,{})
        self.assertEqual(after["views"][1:],before["views"][1:])
        self.assertEqual(after["views"][0]["sections"][1]["cards"][1],pilot["cards"][0])
        self.assertEqual(premium.compose(after,{}),after)
