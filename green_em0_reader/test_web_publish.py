import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import advanced

class WebPublishTests(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {"HA_CONFIG_ROOT":root,"HOUSE_ADMIN":"1","HOUSE_ADVANCED":"1"}):
            a={"path":"index.html"}
            r=advanced.run("home_web_revision",a)
            self.assertFalse(r["exists"])
            first=advanced.run("home_web_upload",dict(a,content="first",expected_revision=r["revision"]))
            second=advanced.run("home_web_upload",dict(a,content="second",expected_revision=first["revision"]))
            self.assertEqual(second["backup_revision"],first["revision"])
            stale=advanced.run("home_web_upload",dict(a,content="bad",expected_revision=first["revision"]))
            self.assertEqual(stale["quality"],"stale_revision")
            restored=advanced.run("home_web_restore",dict(a,expected_revision=second["revision"],backup_revision=first["revision"]))
            self.assertEqual(restored["revision"],first["revision"])
            self.assertEqual((Path(root)/"www/casa-premium/index.html").read_text(),"first")
            self.assertFalse((Path(root)/"www/.casa-web-backups").exists())

    def test_restrictions(self):
        for path in ("../index.html","secrets.yaml","/index.html","a/b.js"):
            self.assertFalse(advanced.valid("home_web_revision",{"path":path}))
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {"HA_CONFIG_ROOT":root,"HOUSE_ADMIN":"1","HOUSE_ADVANCED":"1"}):
            (Path(root)/"www").symlink_to("/tmp",target_is_directory=True)
            with self.assertRaises(ValueError):
                advanced.run("home_web_revision",{"path":"index.html"})
        with patch.dict(os.environ, {"HOUSE_ADMIN":"0","HOUSE_ADVANCED":"1"}):
            with self.assertRaises(PermissionError):
                advanced.run("home_web_revision",{"path":"index.html"})

if __name__=="__main__":
    unittest.main()
