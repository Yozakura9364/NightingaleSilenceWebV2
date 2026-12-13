import json
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from server.glamour.tools.sync_kr_item_icons import (
    find_placeholder_ids,
    icon_relative_path,
    is_placeholder_png,
    load_config,
    parse_csv_icon_ids,
    purge_icon_cache,
    scan_baseline_ids,
    source_url_for,
    write_all_targets,
)

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False


ITEM_CSV_TEXT = """key,0,1
#,Singular,Icon
int32,str,Image
1,Alpha,39931
2,Beta,57949
3,Gamma,0
4,Delta,
5,Epsilon,not-a-number
6,Zeta,57949
7,Theta,-5
8,Iota,1234567
"""


class ParseCsvIconIdsTest(unittest.TestCase):
    def test_extracts_unique_positive_ids(self):
        ids = parse_csv_icon_ids(ITEM_CSV_TEXT)
        self.assertEqual(ids, {39931, 57949})

    def test_handles_bom(self):
        ids = parse_csv_icon_ids("﻿" + ITEM_CSV_TEXT)
        self.assertEqual(ids, {39931, 57949})

    def test_rejects_short_content(self):
        with self.assertRaises(ValueError):
            parse_csv_icon_ids("key,Icon\n1,2")

    def test_rejects_missing_icon_column(self):
        with self.assertRaises(ValueError):
            parse_csv_icon_ids("key,0\n#,Name\nint32,str\n1,x\n")


class IconPathTest(unittest.TestCase):
    def test_relative_path_rule(self):
        self.assertEqual(icon_relative_path(200709), "200000/200709_hd.png")
        self.assertEqual(icon_relative_path(39931), "039000/039931_hd.png")
        self.assertEqual(icon_relative_path(1), "000000/000001_hd.png")

    def test_source_url_rule(self):
        template = "https://image.ff14.co.kr/guide/resources/images/GV7.5/{folder}/{id}.png"
        self.assertEqual(
            source_url_for(template, 200709),
            "https://image.ff14.co.kr/guide/resources/images/GV7.5/200000/200709.png",
        )


class ScanBaselineIdsTest(unittest.TestCase):
    def test_scans_valid_hd_files_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "039000").mkdir()
            (root / "039000" / "039931_hd.png").write_bytes(b"x")
            (root / "200000").mkdir()
            (root / "200000" / "200709_hd.png").write_bytes(b"x")
            (root / "200000" / "200709_hr1.png").write_bytes(b"x")
            (root / "200000" / "notes.txt").write_bytes(b"x")
            ids = scan_baseline_ids(root)
            self.assertEqual(ids, {39931, 200709})

    def test_missing_dir_raises(self):
        with self.assertRaises(ValueError):
            scan_baseline_ids(Path("Z:/definitely/not/here"))


class LoadConfigTest(unittest.TestCase):
    def test_missing_required_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "config.json"
            with self.assertRaises(ValueError):
                load_config({}, config_path=config_path)

    def test_overrides_and_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "config.json"
            config_path.write_text(json.dumps({
                "csvPath": "a.csv", "baselineDir": "base", "mirrorDir": "mirror",
                "workers": 7,
            }), encoding="utf-8")
            config = load_config({"workers": 2, "stagingDir": "stage"}, config_path=config_path)
            self.assertEqual(config["workers"], 2)
            self.assertEqual(config["stagingDir"], "stage")
            self.assertEqual(config["maxRetries"], 3)
            self.assertIn("sourceTemplate", config)

    def test_config_file_values_kept_without_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "config.json"
            config_path.write_text(json.dumps({
                "csvPath": "a.csv", "baselineDir": "base", "mirrorDir": "mirror",
            }), encoding="utf-8")
            config = load_config({"workers": None}, config_path=config_path)
            self.assertEqual(config["workers"], 4)


class WriteAllTargetsTest(unittest.TestCase):
    def test_does_not_overwrite_by_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "057000" / "057387_hd.png"
            target.parent.mkdir()
            target.write_bytes(b"old")
            write_all_targets(b"new", "057000/057387_hd.png", [root])
            self.assertEqual(target.read_bytes(), b"old")

    def test_overwrite_flag_replaces_existing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "057000" / "057387_hd.png"
            target.parent.mkdir()
            target.write_bytes(b"old")
            write_all_targets(b"new", "057000/057387_hd.png", [root], overwrite=True)
            self.assertEqual(target.read_bytes(), b"new")


@unittest.skipUnless(HAS_PIL, "Pillow 未安装，跳过占位图检测测试")
class PlaceholderDetectionTest(unittest.TestCase):
    def _make_png(self, path: Path, kind: str):
        image = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
        pixels = image.load()
        for y in range(128):
            for x in range(128):
                if kind == "placeholder":
                    # 灰底 + 大块白字：模拟 "X.Y" 版本占位图（白占比约 19%，贴近真实占位）
                    if 30 < x < 98 and 30 < y < 98 and (x + y) % 3 != 0:
                        pixels[x, y] = (255, 255, 255, 255)
                    else:
                        pixels[x, y] = (90, 90, 95, 255)
                else:
                    # 彩色真实图标
                    pixels[x, y] = ((x * 2) % 256, (y * 3) % 256, (x + y) % 256, 255)
        image.save(path)

    def test_flags_placeholder_but_not_real_icon(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "057000"
            folder.mkdir()
            placeholder = folder / "057385_hd.png"
            real = folder / "057386_hd.png"
            self._make_png(placeholder, "placeholder")
            self._make_png(real, "real")
            self.assertTrue(is_placeholder_png(placeholder))
            self.assertFalse(is_placeholder_png(real))
            self.assertEqual(find_placeholder_ids(root), [57385])


class PurgeIconCacheTest(unittest.TestCase):
    def test_purges_matching_hd_and_hr1_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "057000"
            folder.mkdir(parents=True)
            for name in ("057385_hd.png", "057385_hr1.png", "057386_hd.png"):
                (folder / name).write_bytes(b"x")
            purged = purge_icon_cache([57385], {"iconCacheDir": root})
            self.assertEqual(purged, 2)
            self.assertTrue((folder / "057386_hd.png").is_file())

    def test_purges_via_env_cache_dir(self):
        import os
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "057000"
            folder.mkdir(parents=True)
            for name in ("057385_hd.png", "057385_hr1.png", "057386_hd.png"):
                (folder / name).write_bytes(b"x")
            old = os.environ.get("NSGLAMOUR_ICON_CACHE_DIR")
            os.environ["NSGLAMOUR_ICON_CACHE_DIR"] = str(root)
            try:
                purged = purge_icon_cache([57385])
            finally:
                if old is None:
                    os.environ.pop("NSGLAMOUR_ICON_CACHE_DIR", None)
                else:
                    os.environ["NSGLAMOUR_ICON_CACHE_DIR"] = old
            self.assertEqual(purged, 2)
            self.assertTrue((folder / "057386_hd.png").is_file())


if __name__ == "__main__":
    unittest.main()
