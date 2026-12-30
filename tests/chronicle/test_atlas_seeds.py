"""百科种子的输入检查：缺一条、坏一条、多一条都要在写文件前停下。"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts/chronicle"
DATA = ROOT / "src/lib/chronicle/data"
SEED = Path("local-assets/chronicle/seed/eorzea-atlas-ready.jsonl")
sys.path.insert(0, str(SCRIPTS))
from atlas_seeds import HASH, PREVIEW, SHOWN, USES, check_links, check_registered, confirm_code, describe, digest, load_registry, parse_seeds, read_registered, read_seed_bytes, review, seed_links, write_registered


def seed(seed_id, **changes):
    return {"id": seed_id, "section": "地理", "name_zh": f"地点{seed_id}", "summary_zh": f"{seed_id}的介绍。",
            "region_path": ["原初世界"], **changes}


def register(rows, uses):
    """uses 是 {编号: (用途, 其余字段)}。"""
    return {"sha256": digest(rows), "seeds": {r["id"]: {"name": r["name_zh"], "hash": digest(r)[:HASH], "use": uses[r["id"]][0], **uses[r["id"]][1]} for r in rows}}


def encode(rows):
    return "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows).encode("utf-8")


class SeedFileTests(unittest.TestCase):
    def setUp(self):
        self.rows = [seed("g-1"), seed("w-2"), seed("p-3", section="人群"), seed("v-4")]
        self.registry = register(self.rows, {"g-1": ("overview", {"nodes": ["a"]}), "w-2": ("item", {"item": "lore-w-2", "nodes": ["a"]}),
                                             "p-3": ("item", {"item": "lore-p-3", "nodes": ["b"], "peoples": ["race-1"]}), "v-4": ("client", {})})

    def codes(self, raw):
        rows, issues = parse_seeds(raw)
        return [(i["code"], i["id"]) for i in issues or check_registered(rows, self.registry)]

    def test_complete_file_passes(self):
        raw = encode(self.rows)
        self.assertEqual(self.codes(raw), [])
        self.assertEqual(parse_seeds(raw)[0], self.rows)
        # 换行符、结尾空行和 BOM 不影响内容
        for same in (raw.replace(b"\n", b"\r\n"), raw + b"\n\n", raw.rstrip(b"\n"), b"\xef\xbb\xbf" + raw):
            self.assertEqual(self.codes(same), [])

    def test_missing_or_empty_file_stops(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(read_seed_bytes(Path(folder) / "none.jsonl"), b"")
            self.assertEqual(read_seed_bytes(Path(folder), str(Path(folder) / "none.zip")), b"")
            broken = Path(folder) / "broken.zip"
            broken.write_bytes(b"not a zip")
            self.assertEqual(read_seed_bytes(Path(folder), str(broken)), b"")
            with zipfile.ZipFile(Path(folder) / "other.zip", "w") as pack:
                pack.writestr("other.txt", "x")
            self.assertEqual(read_seed_bytes(Path(folder), str(Path(folder) / "other.zip")), b"")
        for raw in (b"", b"\n \n"):
            self.assertEqual(self.codes(raw), [("seed-empty", "ready.jsonl")])

    def test_truncation_at_every_byte_stops(self):
        raw = encode(self.rows)
        for size in range(1, len(raw) - 1):
            self.assertTrue(self.codes(raw[:size]), size)
        self.assertEqual(self.codes(raw[:-20]), [("seed-broken", "第 4 行")])
        # 正好断在行尾时每一行都完整，靠登记表发现
        self.assertEqual(self.codes(encode(self.rows[:2])), [("seed-missing", "p-3"), ("seed-missing", "v-4")])

    def test_key_ids_are_named(self):
        issues = check_registered([self.rows[0], self.rows[1]], self.registry)
        self.assertIn("关键编号", issues[0]["detail"])
        self.assertIn("族群简介", issues[0]["detail"])
        self.assertNotIn("关键编号", issues[1]["detail"])

    def test_duplicate_extra_and_changed_rows_stop(self):
        self.assertEqual(self.codes(encode([*self.rows, self.rows[1]])), [("seed-duplicate", "w-2")])
        self.assertEqual(self.codes(encode([*self.rows, seed("x-9")])), [("seed-unregistered", "x-9")])
        self.assertEqual(self.codes(encode([*self.rows[:3], seed("v-4", summary_zh="改过。")])), [("seed-changed", "v-4")])
        self.assertEqual(self.codes(encode(self.rows[::-1])), [("seed-order", "ready.jsonl")])

    def test_dropping_must_be_spelled_out(self):
        issues = lambda dropped: [(i["code"], i["id"]) for i in check_registered(self.rows[:2], self.registry, dropped)]  # noqa: E731
        self.assertEqual(issues(["p-3"]), [("seed-dropped", "p-3"), ("seed-missing", "v-4")])
        self.assertEqual(issues(["p-3", "v-4"]), [("seed-dropped", "p-3"), ("seed-dropped", "v-4")])
        # 写了还在的、或从未登记的编号，说明看错了
        self.assertEqual(issues(["p-3", "v-4", "w-2", "zz"])[:2], [("seed-drop", "w-2"), ("seed-drop", "zz")])

    def test_incomplete_rows_stop(self):
        for changes in ({"summary_zh": " "}, {"name_zh": None}, {"region_path": []}, {"section": 3}):
            self.assertEqual(self.codes(encode([*self.rows[:3], seed("v-4", **changes)])), [("seed-field", "v-4")])
        self.assertEqual(self.codes(encode(self.rows[:3]) + b'{"name_zh": "x"}\n[1]\n'), [("seed-field", "第 4 行"), ("seed-broken", "第 5 行")])


class SeedLinkTests(unittest.TestCase):
    def setUp(self):
        self.rows = [seed(i) for i in ("g-1", "w-2", "p-3", "i-4", "v-5", "w-6", "w-7", "g-8", "w-9")]
        self.placed = {"g-1": ("overview", ""), "w-2": ("item", "lore-w-2"), "p-3": ("item", "lore-p-3"), "i-4": ("fish", "fish-7"), "v-5": ("client", ""),
                       "w-6": ("offmap", ""), "w-7": ("item", "lore-w-7"), "g-8": ("overview", ""), "w-9": ("item", "lore-w-9")}
        self.items = {"zone-a": ["lore-w-2", "fish-7", "lore-w-9"], "zone-b": ["lore-p-3"], "zone-c": ["lore-w-9"]}
        self.overviews = {"zone-a": ["ready.jsonl:g-1"], "zone-b": ["ready.jsonl:g-1"]}
        self.peoples = {"tribe-1": {"zh-CN": "ready.jsonl:p-3"}, "tribe-2": {"zh-CN": "Adventure:1"}}
        self.registry = {"sha256": digest(self.rows), "seeds": self.links()}

    def links(self):
        return seed_links(self.rows, self.placed, self.items, self.overviews, self.peoples)

    def codes(self):
        return [(i["code"], i["id"]) for i in check_links(self.links(), self.registry, {"zone-a": "甲地", "zone-b": "乙地"})]

    def details(self):
        return [i["detail"] for i in check_links(self.links(), self.registry, {"zone-a": "甲地", "zone-b": "乙地", "zone-c": "丙地", "tribe-1": "甲族", "tribe-2": "乙族"})]

    def test_links_come_from_the_final_result(self):
        rest = {k: {f: v for f, v in e.items() if f not in ("name", "hash")} for k, e in self.links().items()}
        self.assertEqual(rest, {
            "g-1": {"use": "overview", "nodes": ["zone-a", "zone-b"]}, "w-2": {"use": "item", "item": "lore-w-2", "nodes": ["zone-a"]},
            "p-3": {"use": "item", "item": "lore-p-3", "nodes": ["zone-b"], "peoples": ["tribe-1"]}, "i-4": {"use": "fish", "item": "fish-7", "nodes": ["zone-a"]},
            "v-5": {"use": "client"}, "w-6": {"use": "offmap"}, "w-7": {"use": "duplicate"}, "g-8": {"use": "duplicate"},
            "w-9": {"use": "item", "item": "lore-w-9", "nodes": ["zone-a", "zone-c"]}})
        self.assertEqual(self.codes(), [])

    def test_wrong_place(self):
        self.items = {"zone-a": ["fish-7", "lore-w-9"], "zone-b": ["lore-p-3", "lore-w-2"], "zone-c": ["lore-w-9"]}
        self.assertEqual(self.codes(), [("seed-relinked", "w-2")])
        self.assertEqual(self.details(), ["地点w-2，地点错挂：甲地（zone-a） → 乙地（zone-b）"])

    def test_missing_place(self):
        self.items["zone-c"] = []
        self.overviews.pop("zone-b")
        self.assertEqual(self.codes(), [("seed-unlinked", "g-1"), ("seed-unlinked", "w-9")])
        self.assertEqual(self.details()[1], "地点w-9，地点少挂：丙地（zone-c）")

    def test_extra_place(self):
        self.items["zone-b"].append("fish-7")
        self.overviews["zone-c"] = ["ready.jsonl:g-1"]
        self.assertEqual(self.codes(), [("seed-overlinked", "g-1"), ("seed-overlinked", "i-4")])

    def test_swapping_two_seeds_of_the_same_use(self):
        # 用途和各地点的条数都没变，只是两条互换
        self.items = {"zone-a": ["lore-p-3", "fish-7", "lore-w-9"], "zone-b": ["lore-w-2"], "zone-c": ["lore-w-9"]}
        self.assertEqual(self.codes(), [("seed-relinked", "w-2"), ("seed-relinked", "p-3")])
        # 两条鱼类种子互换正文编号，地点不变
        self.setUp()
        self.items["zone-a"].append("fish-8")
        self.placed["i-4"] = ("fish", "fish-8")
        self.assertEqual(self.codes(), [("seed-item", "i-4")])

    def test_people_links(self):
        self.peoples = {"tribe-2": {"zh-CN": "ready.jsonl:p-3"}}
        self.assertEqual(self.details(), ["地点p-3，族群错挂：甲族（tribe-1） → 乙族（tribe-2）"])
        self.peoples["tribe-1"] = {"zh-CN": "ready.jsonl:p-3"}
        self.assertEqual(self.codes(), [("seed-overlinked", "p-3")])
        self.peoples = {}
        self.assertEqual(self.codes(), [("seed-unlinked", "p-3")])

    def test_changed_use(self):
        self.placed["w-2"] = ("offmap", "")
        self.assertEqual(self.codes(), [("seed-use", "w-2"), ("seed-item", "w-2"), ("seed-unlinked", "w-2")])
        self.assertIn("风物条目 → 地图上没有对应地点", self.details()[0])

    def test_registering_again_needs_the_code(self):
        self.rows.append(seed("n-1"))
        self.placed["n-1"] = ("item", "lore-n-1")
        self.items["zone-b"].append("lore-n-1")
        changes = check_links(self.links(), self.registry, {"zone-b": "乙地"})
        self.assertEqual([c["detail"] for c in changes], ["地点n-1，将登记为风物条目，挂到 乙地（zone-b）"])
        code = confirm_code(changes, self.rows, self.links())
        with self.assertRaisesRegex(SystemExit, f"这是预览，未写入任何文件.*--accept-seeds {code}"):
            self.ask(changes, PREVIEW)
        with self.assertRaisesRegex(SystemExit, "确认码 12345678 不对应"):
            self.ask(changes, "12345678")
        self.ask(changes, code)
        # 又少挂了一处，原来的确认码失效
        self.items["zone-c"] = []
        with self.assertRaisesRegex(SystemExit, "不对应"):
            self.ask(check_links(self.links(), self.registry, {}), code)
        with self.assertRaisesRegex(SystemExit, "不需要重新登记"):
            self.ask([], code)

    def ask(self, changes, confirm, dropped=()):
        review(changes, confirm, self.rows, self.links(), [], self.registry, dropped)

    def test_code_covers_everything_to_be_registered(self):
        """实测过的漏洞：差异文字相同，正文不同，确认码却一样。"""
        same = [{"level": "error", "code": "seed-changed", "id": "w-2", "detail": "地点w-2，内容与登记时不同"}]
        code = lambda dropped=(): confirm_code(same, self.rows, self.links(), dropped)  # noqa: E731
        seen = {code()}
        for text in ("第一份正文。", "第二份正文。", "第二份正文。 "):
            self.rows[1]["summary_zh"] = text
            seen.add(code())
        self.rows[1]["source_url"] = ["https://example.com/"]
        seen.add(code())
        self.rows[2], self.rows[3] = self.rows[3], self.rows[2]
        seen.add(code())
        self.items["zone-b"].append("lore-w-9")
        seen.add(code())
        self.peoples["tribe-2"] = {"zh-CN": "ready.jsonl:g-1"}
        seen.add(code())
        seen |= {code(["x-1"]), code(["x-1", "x-2"])}
        self.assertEqual(len(seen), 10)
        self.assertEqual(code(["x-2", "x-1"]), code(["x-1", "x-2"]))


class SeedPreviewTests(unittest.TestCase):
    """预览要能看清改了什么。"""

    def setUp(self):
        self.old = [seed(i, reference="") for i in ("a-1", "b-2", "c-3", "d-4")]
        self.registry = register(self.old, {r["id"]: ("offmap", {}) for r in self.old})

    def show(self, rows, registered=None):
        return describe(rows, self.old if registered is None else registered, self.registry)

    def test_unchanged(self):
        self.assertEqual(self.show(self.old), [])
        self.assertEqual(self.show(self.old, []), [])

    def test_changed_fields_show_both_versions(self):
        rows = [dict(r) for r in self.old]
        rows[1] |= {"summary_zh": "新的介绍。", "region_path": ["原初世界", "南方大陆"], "period": "古代"}
        del rows[1]["reference"]
        self.assertEqual(self.show(rows), [
            "  改动 b-2", "    summary_zh 原：b-2的介绍。", "    summary_zh 现：新的介绍。", '    region_path 原：["原初世界"]', '    region_path 现：["原初世界", "南方大陆"]',
            "    reference 原：", "    reference 现：（没有这一项）", "    period 原：（没有这一项）", "    period 现：古代"])

    def test_without_the_registered_copy(self):
        rows = [dict(r) for r in self.old]
        rows[1]["summary_zh"] = "新的介绍。"
        shown = self.show(rows, [])
        self.assertIn("只能列出现在的全文", shown[0])
        self.assertIn("    summary_zh：新的介绍。", shown)
        self.assertEqual(self.show(rows[1:], [])[-2:], ["  删除 a-1", "    本机没有登记时的原文"])

    def test_added_removed_and_moved(self):
        rows = [self.old[3], *self.old[1:3], seed("e-5")]
        self.assertEqual(self.show(rows), ["  新增 e-5", "    id：e-5", "    section：地理", "    name_zh：地点e-5", "    summary_zh：e-5的介绍。", '    region_path：["原初世界"]',
                                           "  删除 a-1", "    id：a-1", "    section：地理", "    name_zh：地点a-1", "    summary_zh：a-1的介绍。", '    region_path：["原初世界"]',
                                           "  移动 d-4，从第 4 条到第 1 条"])

    def test_registered_copy_must_match_the_registry(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "registered.jsonl"
            self.assertEqual(read_registered(path, self.registry), [])
            write_registered(path, self.old)
            self.assertEqual(read_registered(path, self.registry), self.old)
            stamp = path.stat().st_mtime_ns
            write_registered(path, self.old)
            self.assertEqual(path.stat().st_mtime_ns, stamp)
            for damaged in (path.read_bytes()[:-9], b"", path.read_bytes().replace("b-2的".encode(), "b-9的".encode())):
                path.write_bytes(damaged)
                self.assertEqual(read_registered(path, self.registry), [])


class SeedRegistryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = load_registry()
        cls.seeds = cls.registry["seeds"]
        cls.gaz = json.loads((DATA / "gazetteer.json").read_bytes())
        cls.names = {e["id"]: e["names"]["zh-CN"] for e in (*cls.gaz["nodes"], *cls.gaz["peoples"])}
        cls.shards = {p.stem: json.loads(p.read_bytes()) for p in (DATA / "lore").glob("*.json")}

    def relink(self, items):
        """用成品数据里的挂接关系重新核对。总述和族群的来源不在成品里，沿用登记。"""
        entries = {k: v for k, v in self.seeds.items() if v["use"] in ("item", "fish")}
        rows = [{"id": k, "name_zh": v["name"]} for k, v in entries.items()]
        peoples = {p: {"zh-CN": f"ready.jsonl:{k}"} for k, v in entries.items() for p in v.get("peoples", [])}
        return check_links(seed_links(rows, {k: (v["use"], v["item"]) for k, v in entries.items()}, items, {}, peoples), self.registry, self.names)

    def test_registry_is_complete(self):
        self.assertEqual({v["use"] for v in self.seeds.values()}, set(USES))
        for seed_id, entry in self.seeds.items():
            self.assertEqual("nodes" in entry, entry["use"] in SHOWN, seed_id)
            self.assertEqual("item" in entry, entry["use"] in ("item", "fish"), seed_id)
            self.assertLessEqual({*entry.get("nodes", []), *entry.get("peoples", [])}, self.names.keys(), seed_id)

    def test_registry_matches_the_committed_data(self):
        for lang, shard in self.shards.items():
            self.assertEqual(self.relink(shard["nodeItemIds"]), [], lang)
            shown = {i for ids in shard["nodeItemIds"].values() for i in ids if i.startswith("lore-")}
            self.assertEqual(shown, {v["item"] for v in self.seeds.values() if v["use"] == "item"}, lang)
            for seed_id, entry in self.seeds.items():
                self.assertLessEqual(set(entry.get("peoples", [])), shard["peopleOverviews"].keys(), seed_id)
                if entry["use"] == "overview":
                    self.assertLessEqual(set(entry["nodes"]), shard["nodeOverviews"].keys(), seed_id)

    def test_starlight_festival_moved_to_northern_thanalan(self):
        """实测过的漏洞：星芒节从阿尔迪纳德次大陆错挂到北萨纳兰，用途没变，旧检查报告零变化。"""
        items = {node: list(ids) for node, ids in self.shards["zh-CN"]["nodeItemIds"].items()}
        target = next(n["id"] for n in self.gaz["nodes"] if n["names"]["zh-CN"] == "北萨纳兰")
        items["aldenard"].remove("lore-c-star")
        items[target].append("lore-c-star")
        self.assertEqual([(i["code"], i["id"], i["detail"]) for i in self.relink(items)],
                         [("seed-relinked", "c-star", f"星芒节，地点错挂：阿尔迪纳德次大陆（aldenard） → 北萨纳兰（{target}）")])

    def test_generator_stops_before_writing(self):
        local = ROOT / SEED
        raw = local.read_bytes() if local.is_file() else b""
        cases = {"缺失": None, "空文件": b""}
        if raw:
            rows, issues = parse_seeds(raw)
            self.assertEqual(issues or check_registered(rows, self.registry), [])
            key = next(k for k, v in self.seeds.items() if v["use"] == "overview")
            lines = raw.splitlines(keepends=True)
            cases |= {"截断": raw[: len(raw) // 2], "重复": raw + lines[0],
                      "缺关键编号": b"".join(x for x in lines if json.loads(x)["id"] != key)}
        with tempfile.TemporaryDirectory() as folder:
            repo = Path(folder)
            shutil.copytree(SCRIPTS, repo / "scripts/chronicle", ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copytree(DATA, repo / "src/lib/chronicle/data")
            target = repo / SEED
            target.parent.mkdir(parents=True)

            def snapshot():
                return {p.relative_to(repo).as_posix(): p.read_bytes() for p in repo.rglob("*") if p.is_file() and "__pycache__" not in p.parts}

            pack = repo / "atlas.zip"
            for name, content in cases.items():
                target.unlink(missing_ok=True)
                if content is not None:
                    target.write_bytes(content)
                with zipfile.ZipFile(pack, "w") as fp:
                    fp.writestr("ready.jsonl", content or b"")
                runs = [[], ["--accept-seeds"], ["--accept-seeds", "0123abcd"]]
                before = snapshot()
                if raw:
                    # 坏的资料包不能盖掉本地好的种子
                    runs.append(["--atlas-zip", str(pack)])
                for extra in runs:
                    if "--atlas-zip" in extra:
                        target.write_bytes(raw)
                        before = snapshot()
                    run = subprocess.run([sys.executable, "-W", "ignore", "scripts/chronicle/build-gazetteer-lore.py", *extra], cwd=repo,
                                         capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
                    self.assertNotEqual(run.returncode, 0, name)
                    self.assertIn("百科种子 有", run.stderr, name)
                    self.assertEqual(snapshot(), before, (name, extra))


if __name__ == "__main__":
    unittest.main()
