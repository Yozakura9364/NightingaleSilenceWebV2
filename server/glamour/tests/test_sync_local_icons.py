import json
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from server.glamour.tools.sync_local_icons import (
    VERSION_DIR_RE,
    list_version_dirs,
    load_config,
    newest_version_dir,
)


class VersionDirTest(unittest.TestCase):
    def test_matches_timestamp_layout(self):
        self.assertTrue(VERSION_DIR_RE.match("2026.09.15.0000.0000"))
        self.assertFalse(VERSION_DIR_RE.match("2026-09-15"))
        self.assertFalse(VERSION_DIR_RE.match("ui"))

    def test_picks_newest_by_mtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            older = root / "2026.09.15.0000.0000"
            newer = root / "2026.10.08.0000.0000"
            older.mkdir()
            newer.mkdir()
            (root / "Definitions").mkdir()
            self.assertEqual({p.name for p in list_version_dirs(root)}, {older.name, newer.name})
            self.assertEqual(newest_version_dir(root), newer)

    def test_raises_when_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                newest_version_dir(Path(tmp))


class LoadConfigTest(unittest.TestCase):
    def test_requires_all_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "no-such-config.json"
            with self.assertRaises(ValueError):
                load_config({"cmdDir": "x"}, config_path=missing)


if __name__ == "__main__":
    unittest.main()
