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
