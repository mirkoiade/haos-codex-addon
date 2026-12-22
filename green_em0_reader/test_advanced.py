import unittest
from unittest.mock import patch
import advanced
import server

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
