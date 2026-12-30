"""地图坐标的输入检查：索引或地图文件缺失、损坏时停止，坐标、地点、来源变了也要停止。"""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest import mock
import zlib

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/chronicle"))
import map_inputs
from map_inputs import PREVIEW, MapPlaces, compare, confirm_code, index_name, load_registry, map_links, path_hash, registry_text, review, write_registry

LORE = ROOT / "src/lib/chronicle/data/lore"
NORTH, SOUTH = "ex5/01_abc_x6/fld/x6f1/level", "ffxiv/sea_s1/fld/s1f1/level"
FOLDERS = {NORTH: ("north", "7"), SOUTH: ("south", "9")}
NAMES = {"north": "北地", "south": "南地", "town": "小镇", "fate-1": "讨伐", "fate-2": "护送", "fate-4": "旧活动", "dynev-3": "决战"}


def layer(objects):
    """两层，实例平分在两层里，与真文件的结构相同。"""
    groups = [objects[::2], objects[1::2]]
    body = b""
    starts = []
    for group in groups:
        starts.append(8 + len(body))
        items = b"".join(struct.pack("<IIIfff", 49, number, 0, x, 5.0, z) for number, x, z in group)
        body += struct.pack("<4I", 1, 0, 16, len(group)) + b"".join(struct.pack("<I", 4 * len(group) + 24 * i) for i in range(len(group))) + items
    data = struct.pack("<4sIIII", b"LGP1", 0, 0, 0, 16) + struct.pack("<I", len(groups)) + b"".join(struct.pack("<I", s) for s in starts) + body
    return struct.pack("<4sII", b"LGB1", 12 + len(data), 1) + data


def packed(raw):
    blocks = [raw[i:i + 60] for i in range(0, len(raw), 60)]
    body = info = b""
    for i, block in enumerate(blocks):
        z = zlib.compressobj(9, zlib.DEFLATED, -15)
        data = z.compress(block) + z.flush() if i % 2 == 0 else block
        info += struct.pack("<IHH", len(body), len(data) + 16, len(block))
        body += struct.pack("<4I", 16, 0, len(data) if i % 2 == 0 else 32000, len(block)) + data
    return struct.pack("<6I", 24 + len(info), 2, len(raw), 0, 0, len(blocks)) + info + body


class Client:
    """临时客户端：每个索引一份数据文件。"""

    def __init__(self, folder):
        self.root = Path(folder)
        self.files = {
            f"bg/{NORTH}/planevent.lgb": layer([(11, 0.0, 0.0), (12, 100.0, -200.0), (13, 1.0, 1.0)]),
            f"bg/{NORTH}/planmap.lgb": layer([(31, 40.0, 60.0)]),
            f"bg/{NORTH}/planlive.lgb": layer([]),
            f"bg/{SOUTH}/planevent.lgb": layer([(21, 300.0, 300.0)]),
            f"bg/{SOUTH}/planmap.lgb": layer([]),
        }
        self.save()

    def index(self, folder):
        return self.root / index_name(folder)

    def save(self):
        for folder in FOLDERS:
            entries, data = [], bytearray(128)
            for path, raw in self.files.items():
                if folder in path:
                    entries.append(struct.pack("<QII", path_hash(path), len(data) >> 3, 0))
                    data += packed(raw)
                    data += bytes(-len(data) % 128)
            body = b"".join(entries)
            head = struct.pack("<II20s", 2048, len(body), hashlib.sha1(body).digest())
            path = self.index(folder)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((b"SqPack\0\0" + struct.pack("<II", 0, 1024)).ljust(1024 + 8, b"\0") + head.ljust(1016, b"\0") + body)
            path.with_suffix(".dat0").write_bytes(data)


def percent(map_id, x, z):
    return None if map_id not in ("7", "9") else (round(50 + x / 10, 2), round(50 + z / 10, 2))


class MapCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.client = Client(Path(folder.name) / "sqpack")
        patch = mock.patch.object(map_inputs, "REGISTRY", Path(folder.name) / "map_inputs.json")
        patch.start()
        self.addCleanup(patch.stop)
        self.links = {"north": ["fate-1", "dynev-3"], "town": ["fate-1"], "south": ["fate-2"]}
        self.fates = [["1", "讨伐", "11"], ["2", "护送", "21"], ["4", "旧活动", "99"], ["5", "旧活动", "0"], ["6", "旧活动", "98"]]
        write_registry(self.scan())

    def scan(self, folders=FOLDERS):
        self.places = MapPlaces(self.client.root, folders, percent)
        items = {}
        found = {f"fate-{row[0]}": self.places.find(f"fate-{row[0]}", "Fate", row, (2,)) for row in self.fates}
        found["dynev-3"] = self.places.find("dynev-3", "DynamicEvent", ["3", "31", "0"], (2, 1))
        for key, place in found.items():
            if place:
                items[key] = {"kind": "fate", "zoneId": place[0], "xPct": place[1], "yPct": place[2]}
        items["note-1"] = {"kind": "vista", "zoneId": "north", "xPct": 1, "yPct": 1}
        return map_links(self.places, items, self.links, NAMES)

    def changes(self):
        now = self.scan()
        self.assertEqual(self.places.issues, [])
        return [(i["code"], i["id"]) for i in compare(now, load_registry(), NAMES)]

    def broken(self):
        self.scan()
        return [(i["code"], i["id"]) for i in self.places.issues]

    def edit(self, path, *objects):
        self.client.files[path] = layer(objects)
        self.client.save()


class NormalInput(MapCase):
    def test_same_client_has_no_difference(self):
        self.assertEqual(self.changes(), [])

    def test_coordinates_and_sources(self):
        entry = load_registry()["entries"]
        self.assertEqual(entry["fate-1"], {"name": "讨伐", "from": "Fate 第 2 列 11", "file": f"bg/{NORTH}/planevent.lgb", "map": "7", "zone": "north", "x": 50.0, "y": 50.0, "nodes": ["north", "town"]})
        self.assertEqual(entry["dynev-3"]["from"], "DynamicEvent 第 1 列 31")
        self.assertNotIn("note-1", entry)

    def test_entries_without_place_are_listed_as_ranges(self):
        self.assertEqual(load_registry()["unplaced"], {"Fate": "4-6"})

    def test_absent_layer_is_registered(self):
        self.assertTrue(load_registry()["files"][f"bg/{SOUTH}/planlive.lgb"]["missing"])

    def test_index_name(self):
        self.assertEqual(index_name("ffxiv/sea_s1/fld/s1f1/level"), "ffxiv/020000.win32.index")
        self.assertEqual(index_name("ex3/01_nvt_n4/btl/n4b4/level"), "ex3/020301.win32.index")
        with self.assertRaises(map_inputs.MapFileError):
            index_name("somewhere/else")


class BrokenClient(MapCase):
    """客户端不完整时，确认码也不能放行，所以都记在 issues 里。"""

    def test_missing_index_names_the_places(self):
        self.client.index(NORTH).unlink()
        self.scan()
        self.assertEqual([(i["code"], i["id"]) for i in self.places.issues], [("map-index", "ex5/020501.win32.index")])
        self.assertIn("north", self.places.issues[0]["detail"])

    def test_all_indexes_missing(self):
        for folder in FOLDERS:
            self.client.index(folder).unlink()
        self.assertEqual(self.broken(), [("map-index", "ex5/020501.win32.index"), ("map-index", "ffxiv/020000.win32.index")])

    def test_damaged_index(self):
        path = self.client.index(NORTH)
        raw = path.read_bytes()
        flipped = bytearray(raw)
        flipped[2048 + 8] ^= 8
        for damaged in (b"", raw[:20], raw[:1500], raw[:-16], raw[:-1], bytes(flipped), b"x" + raw[1:], bytes(len(raw))):
            with self.subTest(size=len(damaged)):
                path.write_bytes(damaged)
                self.assertEqual(self.broken(), [("map-index", "ex5/020501.win32.index")])

    def test_unreadable_folder_names_itself_and_its_place(self):
        """目录看不懂时只报这个目录和它的地点。放在最前面会找不到变量，放在中间会算到前一个索引头上。"""
        bad = lambda folder, zone: {"level": "error", "code": "map-folder", "id": folder, "detail": f"看不出 {folder} 属于哪个索引，地点 {zone} 读不到坐标"}  # noqa: E731
        first, middle = {"zz/ex5/fld/level": ("town", "7")}, {"exx/01_abc_x6/fld/level": ("west", "7")}
        (north, south) = ({folder: FOLDERS[folder]} for folder in (NORTH, SOUTH))
        for folders, expected in ((first | north | south, [bad("zz/ex5/fld/level", "town")]),
                                  (north | middle | south, [bad("exx/01_abc_x6/fld/level", "west")]),
                                  (north | south | middle, [bad("exx/01_abc_x6/fld/level", "west")]),
                                  (first | north | middle | south, [bad("zz/ex5/fld/level", "town"), bad("exx/01_abc_x6/fld/level", "west")])):
            found = self.scan(folders)
            self.assertEqual(self.places.issues, expected)
            # 其余地点照常读取
            self.assertEqual(found["entries"], load_registry()["entries"])

    def test_unreadable_folder_beside_a_missing_index(self):
        self.client.index(NORTH).unlink()
        self.scan({NORTH: FOLDERS[NORTH], "ex5/zz/fld/level": ("town", "7"), SOUTH: FOLDERS[SOUTH]})
        self.assertEqual([(i["code"], i["id"]) for i in self.places.issues], [("map-folder", "ex5/zz/fld/level"), ("map-index", index_name(NORTH))])
        self.assertEqual(self.places.issues[1]["detail"], "缺少索引文件，1 个地点读不到坐标：north")

    def test_missing_or_damaged_data(self):
        path = self.client.index(NORTH).with_suffix(".dat0")
        raw = path.read_bytes()
        for damaged in (None, b"", raw[:200], raw[:128] + bytes(len(raw) - 128)):
            with self.subTest(size=damaged and len(damaged)):
                path.unlink() if damaged is None else path.write_bytes(damaged)
                self.assertIn(("map-file", f"bg/{NORTH}/planmap.lgb"), self.broken())
                path.write_bytes(raw)

    def test_unreadable_layer(self):
        path = f"bg/{NORTH}/planevent.lgb"
        raw = self.client.files[path]
        many = bytearray(raw)
        struct.pack_into("<I", many, 32, 9999)
        nan = layer([(11, float("nan"), 0.0)])
        for damaged in (b"", raw[:-4], b"LGB2" + raw[4:], bytes(many), nan):
            with self.subTest(size=len(damaged)):
                self.client.files[path] = damaged
                self.client.save()
                self.assertEqual(self.broken(), [("map-file", path)])

    def test_unknown_map_number(self):
        self.places = MapPlaces(self.client.root, {NORTH: ("north", "404")}, percent)
        self.assertEqual({i["code"] for i in self.places.issues}, {"map-number"})

    def test_instance_in_two_places(self):
        self.edit(f"bg/{SOUTH}/planmap.lgb", (11, 9.0, 9.0))
        self.assertEqual(self.broken(), [("map-ambiguous", "fate-1")])

    def test_unused_repeated_instance_is_harmless(self):
        self.edit(f"bg/{SOUTH}/planmap.lgb", (13, 9.0, 9.0))
        self.assertEqual(self.changes(), [])


class Differences(MapCase):
    def test_moved(self):
        self.edit(f"bg/{NORTH}/planevent.lgb", (11, 0.0, 30.0), (12, 100.0, -200.0), (13, 1.0, 1.0))
        self.assertEqual(self.changes(), [("map-moved", "fate-1")])

    def test_same_count_wrong_place(self):
        self.edit(f"bg/{NORTH}/planevent.lgb", (21, 0.0, 0.0), (12, 100.0, -200.0), (13, 1.0, 1.0))
        self.edit(f"bg/{SOUTH}/planevent.lgb", (11, 300.0, 300.0))
        changes = self.changes()
        for key in ("fate-1", "fate-2"):
            for code in ("map-source", "map-relinked", "map-moved"):
                self.assertIn((code, key), changes)

    def test_same_place_from_another_instance(self):
        self.fates[0][2] = "13"
        self.edit(f"bg/{NORTH}/planevent.lgb", (11, 0.0, 0.0), (12, 100.0, -200.0), (13, 0.0, 0.0))
        self.assertEqual(self.changes(), [("map-source", "fate-1")])

    def test_lost_and_new(self):
        self.fates[0][2], self.fates[2][2] = "97", "12"
        self.assertEqual(self.changes(), [("map-lost", "fate-1"), ("map-new", "fate-4"), ("map-unplaced", "Fate.csv")])

    def test_link_changes(self):
        for links in (["north"], ["north", "south", "town"], []):
            with self.subTest(links=links):
                self.links = {"north": ["dynev-3"], "south": ["fate-2"], "town": []}
                for node in links:
                    self.links[node].append("fate-1")
                self.assertEqual(self.changes(), [("map-relinked", "fate-1")])

    def test_layer_disappears_from_a_valid_index(self):
        del self.client.files[f"bg/{NORTH}/planmap.lgb"]
        self.client.save()
        self.assertEqual(self.changes(), [("map-lost", "dynev-3"), ("map-files", f"bg/{NORTH}/planmap.lgb"), ("map-unplaced", "DynamicEvent.csv")])

    def test_folder_set_changes(self):
        now = self.scan({NORTH: FOLDERS[NORTH]})
        self.assertIn(("map-files", f"bg/{SOUTH}/planevent.lgb"), [(i["code"], i["id"]) for i in compare(now, load_registry(), NAMES)])


class Accept(MapCase):
    def ask(self, confirm):
        now = self.scan()
        changes = compare(now, load_registry(), NAMES)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            try:
                review(changes, now, confirm)
            except SystemExit as stop:
                return out.getvalue(), str(stop)
        write_registry(now)
        return out.getvalue(), ""

    def test_preview_lists_everything_then_code_registers(self):
        before = map_inputs.REGISTRY.read_bytes()
        self.edit(f"bg/{NORTH}/planevent.lgb", (11, 0.0, 30.0), (12, 100.0, -200.0), (13, 1.0, 1.0))
        shown, stop = self.ask(PREVIEW)
        self.assertIn("坐标 50.0, 50.0 → 50.0, 53.0", shown)
        self.assertEqual(map_inputs.REGISTRY.read_bytes(), before)
        code = confirm_code(self.scan())
        self.assertIn(code, stop)
        self.assertEqual(self.ask(code)[1], "")
        self.assertEqual(self.changes(), [])

    def test_code_expires_when_input_changes_again(self):
        self.edit(f"bg/{NORTH}/planevent.lgb", (11, 0.0, 30.0), (12, 100.0, -200.0), (13, 1.0, 1.0))
        code = confirm_code(self.scan())
        self.edit(f"bg/{NORTH}/planevent.lgb", (11, 0.0, 31.0), (12, 100.0, -200.0), (13, 1.0, 1.0))
        self.assertIn(f"确认码 {code} 不对应现在的内容", self.ask(code)[1])

    def test_nothing_to_accept(self):
        self.assertIn("不需要重新登记", self.ask(PREVIEW)[1])

    def test_no_registry_means_everything_is_new(self):
        map_inputs.REGISTRY.unlink()
        self.assertEqual({code for code, _ in self.changes()}, {"map-new", "map-files", "map-unplaced"})

    def test_registry_text_does_not_depend_on_order(self):
        now = self.scan()
        text = registry_text(now)
        for group in now.values():
            for key in sorted(group, reverse=True):
                group[key] = group.pop(key)
        self.assertEqual(registry_text(now), text)


class CommittedData(unittest.TestCase):
    """已提交的五语数据必须与登记表逐条一致。"""

    def test_shards_match_registry(self):
        entries = load_registry()["entries"]
        for path in sorted(LORE.glob("*.json")):
            shard = json.loads(path.read_text(encoding="utf-8"))
            nodes = {}
            for node, ids in shard["nodeItemIds"].items():
                for key in ids:
                    nodes.setdefault(key, set()).add(node)
            with self.subTest(path.stem):
                self.assertEqual(
                    {key: (item["zoneId"], item["xPct"], item["yPct"], nodes[key]) for key, item in shard["items"].items() if item["kind"] == "fate"},
                    {key: (entry["zone"], entry["x"], entry["y"], set(entry["nodes"])) for key, entry in entries.items()},
                )

    def test_sources_point_to_registered_files(self):
        registry = load_registry()
        for key, entry in registry["entries"].items():
            file = registry["files"][entry["file"]]
            self.assertEqual((file["zone"], file["map"]), (entry["zone"], entry["map"]), key)
            self.assertRegex(entry["from"], r"^(Fate|DynamicEvent) 第 \d+ 列 \d+$")


if __name__ == "__main__":
    unittest.main()
