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

    @patch("house.query")
    @patch("advanced.rule_request")
    def test_rule_readback_uses_registry_key(self, request, query):
        for kind, platform in (("automation", "automation"), ("script", "script"), ("scene", "homeassistant")):
            entity = f"{kind}.renamed"
            query.return_value = [{"entity_id": entity, "platform": platform, "unique_id": "original"}]
            request.return_value = {"alias": "Example", "token": "private"}
            listing = advanced.manage_rule({"kind": kind, "action": "list"})
            self.assertEqual(listing["items"], [{"entity_id": entity}])
            result = advanced.manage_rule({"kind": kind, "action": "get", "entity_id": entity})
            request.assert_called_with("GET", kind, "original")
            self.assertEqual(result["revision"], advanced.rule_revision(request.return_value))
            self.assertNotIn("private", str(result))

    @patch("house.query", return_value=[
        {"entity_id": "automation.test", "platform": "automation", "unique_id": "original"},
    ])
    @patch("advanced.rule_request")
    @patch("advanced.check_config", return_value={"valid": True})
    def test_rule_update_rechecks_revision_and_preserves_backup(self, check, request, query):
        previous = {"id": "original", "alias": "Before"}
        current = {"id": "original", "alias": "After"}
        args = {"kind": "automation", "action": "update", "entity_id": "automation.test",
                "config": {"alias": "After"}, "expected_revision": advanced.rule_revision(previous)}
        with tempfile.TemporaryDirectory() as directory:
            with patch("advanced.admin.BACKUP", Path(directory)):
                request.side_effect = [previous, previous, {"result": "ok"}, current]
                self.assertTrue(advanced.manage_rule(args)["accepted"])
                request.assert_any_call("POST", "automation", "original", {"alias": "After"})
                self.assertEqual(len(list(Path(directory).glob("automation-*.json"))), 1)
                request.reset_mock()
                request.side_effect = [previous, current]
                self.assertEqual(advanced.manage_rule(args), {"quality": "stale_revision"})
                self.assertEqual(request.call_count, 2)
                check.return_value = {"valid": False}
                request.side_effect = [previous, previous, {"result": "ok"}, current,
                                       current, {"result": "ok"}, previous]
                self.assertEqual(advanced.manage_rule(args),
                                 {"quality": "config_validation_failed", "rolled_back": True})
                request.assert_any_call("POST", "automation", "original", previous)

    @patch.dict("os.environ", {"SUPERVISOR_TOKEN": "fixture"})
    @patch("advanced.HTTPConnection")
    def test_rule_core_http_contract(self, connect):
        conn = connect.return_value
        response = conn.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"name":"Sample","entities":{}}'
        self.assertEqual(advanced.rule_request("GET", "scene", "key")["name"], "Sample")
        self.assertEqual(conn.request.call_args.args,
                         ("GET", "/core/api/config/scene/config/key"))
        response.status = 403
        with self.assertRaises(PermissionError):
            advanced.rule_request("POST", "scene", "key", {"name": "Sample"})
        response.status = 404
        self.assertIsNone(advanced.rule_request("GET", "scene", "absent"))
        response.status = 400
        response.read.return_value = b'{"message":"private details"}'
        self.assertEqual(advanced.rule_request("POST", "scene", "key", {}),
                         {"quality": "core_rejected", "status": 400})

    @patch("advanced.write_yaml", side_effect=PermissionError(13, "private pathname"))
    def test_yaml_denial_returns_sanitized_reason(self, write):
        self.assertEqual(advanced.save_yaml({"path": "scenes.yaml"}),
                         {"quality": "access_denied", "category": "yaml_filesystem", "path": "scenes.yaml"})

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
