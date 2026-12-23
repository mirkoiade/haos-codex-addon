import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import launch

class WebPermissionsTests(unittest.TestCase):
    def test_scoped_permissions(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"www").mkdir()
            with patch("launch.os.chown") as chown:
                launch.prepare_web_dirs(root)
                self.assertEqual(chown.call_count,2)
                self.assertEqual({c.args[0] for c in chown.call_args_list},{root/"www/casa-premium",root/".casa-web-backups"})
            self.assertEqual((root/"www/casa-premium").stat().st_mode & 0o777,0o755)
            self.assertEqual((root/".casa-web-backups").stat().st_mode & 0o777,0o700)

    def test_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"www").symlink_to("/tmp",target_is_directory=True)
            with self.assertRaises(ValueError):
                launch.prepare_web_dirs(root)
