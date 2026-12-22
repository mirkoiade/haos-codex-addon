import unittest
from unittest.mock import patch
import advanced
import server
import tempfile
from pathlib import Path
import hashlib

class AdvancedTests(unittest.TestCase):
    def test_disabled_default(self):
        with patch.dict("os.environ",{},clear=True):
            self.assertFalse(advanced.enabled())
            self.assertFalse(server.Server().advanced)
            with self.assertRaises(PermissionError):
                advanced.run("home_advanced_dashboard_audit",{})
    def test_requires_both_flags(self):
        with patch.dict("os.environ",{"HOUSE_ADVANCED":"1","HOUSE_ADMIN":"0"},clear=True):
            self.assertFalse(advanced.enabled())
        with patch.dict("os.environ",{"HOUSE_ADVANCED":"1","HOUSE_ADMIN":"1"},clear=True):
            self.assertTrue(advanced.enabled())
    def test_nested_refs(self):
        source={"custom":{"objects":[{"entity":"switch.old","action":{"target":"switch.old"}}]}}
        self.assertEqual(len(list(advanced.references(source))),2)
        self.assertEqual(advanced.replace(source,"switch.old","switch.new")["custom"]["objects"][0]["entity"],"switch.new")
        self.assertEqual(source["custom"]["objects"][0]["entity"],"switch.old")
    def test_collision(self):
        with self.assertRaises(ValueError):
            advanced.replace({"switch.old":1,"switch.new":2},"switch.old","switch.new")
    def test_command_validation(self):
        self.assertTrue(advanced.command_valid({"entity_id":"switch.shelly1_34945479f0b3","service":"turn_on"}))
        self.assertFalse(advanced.command_valid({"entity_id":"lock.front_door","service":"unlock"}))
        self.assertFalse(advanced.command_valid({"entity_id":"switch.unknown","service":"turn_on"}))
        self.assertFalse(advanced.command_valid({"entity_id":"climate.windfree_210","service":"set_temperature","temperature":99}))
        self.assertFalse(advanced.command_valid({"entity_id":"switch.shelly1_34945479f0b3","service":"turn_on","temperature":20}))

    def test_rule_validation_and_dispatch(self):
        self.assertTrue(advanced.rule_valid({"kind":"automation","action":"list"}))
        self.assertFalse(advanced.rule_valid({"kind":"lock","action":"list"}))
        self.assertTrue(advanced.rule_valid({"kind":"script","action":"get","entity_id":"script.test"}))
        self.assertFalse(advanced.rule_valid({"kind":"script","action":"get","entity_id":"automation.test"}))
        self.assertFalse(advanced.rule_valid({"kind":"automation","action":"create","config":{"password":"secret"},"expected_revision":"0"*64}))

    @patch.dict("os.environ",{"HOUSE_ADVANCED":"1","HOUSE_ADMIN":"1","HA_CONFIG_ROOT":"/tmp/casa-config"},clear=True)
    @patch("advanced.check_config",return_value={"valid":True})
    def test_yaml_atomic_save_and_symlink_rejection(self,check):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"themes").mkdir()
            content="- alias: Casa\n  state: on\n"
            (root/"themes/casa_premium.yaml").write_text(content)
            revision=hashlib.sha256(content.encode()).hexdigest()
            with patch.dict("os.environ",{"HA_CONFIG_ROOT":d,"HOUSE_ADVANCED":"1","HOUSE_ADMIN":"1"}):
                result=advanced.save_yaml({"path":"themes/casa_premium.yaml","content":"- alias: Casa\n  state: off\n","expected_revision":revision})
                self.assertTrue(result["accepted"])
                self.assertEqual((root/"themes/casa_premium.yaml").read_text(),"- alias: Casa\n  state: off\n")
            self.assertTrue(check.called)
            outside=Path(d).parent/"casa-outside"
            outside.write_text("test")
            try:
                (root/"automations.yaml").symlink_to(outside)
                with patch.dict("os.environ",{"HA_CONFIG_ROOT":d,"HOUSE_ADVANCED":"1","HOUSE_ADMIN":"1"}):
                    with self.assertRaises(ValueError):
                        advanced.save_yaml({"path":"automations.yaml","content":"[]\n","expected_revision":"0"*64})
            finally:
                outside.unlink(missing_ok=True)

    @patch.dict("os.environ",{"HOUSE_ADVANCED":"1","HOUSE_ADMIN":"1"},clear=True)
    @patch("house.query")
    @patch("house._wire")
    def test_registry_bounded_edit(self,wire,query):
        entity=[{"entity_id":"light.a","name":"Old","area_id":None,"disabled_by":None}]
        areas=[{"area_id":"living_room"}]
        query.side_effect=[entity,areas,entity]
        args={"entity_id":"light.a","name":"Living light","area_id":"living_room","expected_revision":"0"*64}
        args["expected_revision"]=advanced.registry_revision("entity")
        with patch("advanced.registry_revision",side_effect=[args["expected_revision"],args["expected_revision"],args["expected_revision"]]):
            with patch("house.query",side_effect=[entity,areas,[dict(entity[0],name="Living light",area_id="living_room")]]):
                result=advanced.edit_entity_registry(args)
        self.assertEqual(result["updated"],["name","area_id"])
        wire.assert_called_with("config/entity_registry/update",entity_id="light.a",name="Living light",area_id="living_room")

    @patch.dict("os.environ",{"HOUSE_ADVANCED":"1","HOUSE_ADMIN":"1","HA_CONFIG_ROOT":"/tmp/casa-config"},clear=True)
    @patch("advanced.check_config",return_value={"valid":False})
    def test_yaml_validation_failure_rolls_back_and_keeps_backup(self,check):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            content="- alias: Casa\n  state: on\n"
            (root/"automations.yaml").write_text(content)
            revision=hashlib.sha256(content.encode()).hexdigest()
            with patch.dict("os.environ",{"HA_CONFIG_ROOT":d,"HOUSE_ADVANCED":"1","HOUSE_ADMIN":"1"}):
                with self.assertRaises(ValueError):
                    advanced.save_yaml({"path":"automations.yaml","content":"- alias: Casa\n  state: off\n","expected_revision":revision})
            self.assertEqual((root/"automations.yaml").read_text(),content)
            backups=list((root/".casa-backups").glob("automations.yaml.*.backup"))
            self.assertEqual(len(backups),1)
            self.assertEqual(backups[0].read_text(),content)

    @patch("house._wire")
    def test_rule_update_readback_and_rollback(self,wire):
        wire.side_effect=[
            {"config":{"alias":"Old"}},
            None,
            {"config":{"alias":"New"}},
        ]
        args={"kind":"automation","action":"update","entity_id":"automation.test","config":{"alias":"New"},"expected_revision":"0"*64}
        with patch("advanced.rule_revision",side_effect=["0"*64,"1"*64,"1"*64]):
            result=advanced.manage_rule(args)
        self.assertTrue(result["accepted"])

    @patch("house._wire")
    def test_rule_update_failure_rolls_back(self,wire):
        wire.side_effect=[
            {"config":{"alias":"Old"}},
            None,
            {"config":{"alias":"Wrong"}},
            None,
            {"config":{"alias":"Old"}},
        ]
        args={"kind":"automation","action":"update","entity_id":"automation.test","config":{"alias":"New"},"expected_revision":"0"*64}
        with patch("advanced.rule_revision",side_effect=["0"*64,"0"*64]):
            with self.assertRaises(ValueError):
                advanced.manage_rule(args)

    def test_yaml_backup_failure_preserves_original(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            target=root/"automations.yaml"
            original=b"[]\n"
            target.write_bytes(original)
            (root/".casa-backups").write_text("blocked")
            with patch.dict("os.environ",{"HA_CONFIG_ROOT":d}):
                with self.assertRaises(OSError):
                    advanced.save_yaml({"path":"automations.yaml","content":"- alias: Test\n","expected_revision":hashlib.sha256(original).hexdigest()})
            self.assertEqual(target.read_bytes(),original)
