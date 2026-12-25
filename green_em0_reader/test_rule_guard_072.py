import unittest
import advanced

class RuleGuardTests(unittest.TestCase):
    def test_create_requires_revision(self):
        base = {"kind":"script","action":"create","config":{"alias":"Test"}}
        self.assertFalse(advanced.rule_valid(base))
        self.assertTrue(advanced.rule_valid(dict(base, expected_revision="a"*64)))
        self.assertFalse(advanced.rule_valid(dict(base, expected_revision="a"*64, id="test")))
    def test_list_read_only_arguments(self):
        self.assertTrue(advanced.rule_valid({"kind":"script","action":"list"}))
        self.assertFalse(advanced.rule_valid({"kind":"script","action":"list","config":{}}))
    def test_secret_rejected(self):
        self.assertFalse(advanced.rule_valid({"kind":"script","action":"create","config":{"password":"test"},"expected_revision":"a"*64}))
