"""狩猎传闻的回归：正文只按剧本分支取，怪物和地点只按客户端编号认，对不上就停。

hunt_rumours.json 是逐条核查时另外解析客户端得到的基准，不由生成脚本产生。
"""
import copy
from importlib.machinery import SourceFileLoader
import json
from pathlib import Path
import struct
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "src/lib/chronicle/data"
SCRIPTS = ROOT / "scripts/chronicle"
sys.path.insert(0, str(SCRIPTS))
import hunt_rumours
from check_chronicle_data import check_hunts, is_retired_text
from hunt_rumours import LANGS, LUA_HEADER, OPCODES, Branch, HuntSourceError, HuntTables, load_chunk, read_rumours, run_dialogue
from provenance import check_provenance

EXPECTED = json.loads((Path(__file__).parent / "hunt_rumours.json").read_bytes())
ROBOT, INCARNATION = (f"hunt-ctshnt70riskymoblivingmemory_00903-{n}" for n in (5, 6))


class HuntDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gaz = json.loads((DATA / "gazetteer.json").read_bytes())
        cls.shards = {lang: json.loads((DATA / "lore" / f"{lang}.json").read_bytes()) for lang in LANGS}

    def test_every_language_has_the_same_204_verified_rumours(self):
        self.assertEqual(len(EXPECTED), 204)
        self.assertEqual(len({row["monster"] for row in EXPECTED.values()}), 204)
        self.assertEqual(check_hunts(self.gaz, self.shards), [])
        zones = {n["id"] for n in self.gaz["nodes"] if n["tier"] == "zone"}
        for lang, shard in self.shards.items():
            hunts = {k: v for k, v in shard["items"].items() if v["kind"] == "hunt"}
            self.assertEqual(hunts.keys(), EXPECTED.keys(), lang)
            for key, item in hunts.items():
                row = EXPECTED[key]
                self.assertIn(row["names"][lang], item["name"], (lang, key))
                self.assertGreater(len(item["body"]), 30, (lang, key))
                self.assertFalse(is_retired_text(item["name"]) or is_retired_text(item["body"]), (lang, key))
                self.assertEqual([z for z in zones if key in shard["nodeItemIds"].get(z, [])], [row["place"]], (lang, key))

    def test_forecast_robot_and_incarnation_are_separate(self):
        self.assertEqual((EXPECTED[ROBOT]["monster"], EXPECTED[INCARNATION]["monster"]), ("13437", "13406"))
        for lang, shard in self.shards.items():
            robot, incarnation = shard["items"][ROBOT]["body"], shard["items"][INCARNATION]["body"]
            self.assertNotIn(incarnation[:20], robot, lang)
            self.assertNotIn(robot[:20], incarnation, lang)

    def test_checker_reports_broken_hunts(self):
        first = next(iter(EXPECTED))
        cases = {
            "merged-hunt": lambda s: s["items"][ROBOT].update(body=s["items"][ROBOT]["body"] + "\n" + s["items"][INCARNATION]["body"]),
            "duplicate-hunt": lambda s: s["items"][ROBOT].update(name=s["items"][INCARNATION]["name"]),
            "hunt-rank": lambda s: s["items"][first].update(name=s["items"][first]["name"].replace("rank B", "rank S")),
            "hunt-place": lambda s: s["nodeItemIds"]["il-mheg"].append(first),
        }
        for code, damage in cases.items():
            shards = {**self.shards, "en": copy.deepcopy(self.shards["en"])}
            damage(shards["en"])
            self.assertIn(code, {i["code"] for i in check_hunts(self.gaz, shards)}, code)

    def test_rumours_need_a_script_record(self):
        base = {"items": {ROBOT: {"kind": "hunt"}}, "nodeOverviews": {}, "peopleOverviews": {}, "polities": {},
                "nodeItemIds": {}, "nodePolityIds": {}}
        record = {"contents": {ROBOT: {"sources": ["custom/x"]}}, "overviews": {}, "peoples": {}, "polities": {}, "links": []}
        self.assertEqual([i["code"] for i in check_provenance(record, base, {})], ["missing-source"])
        record["contents"][ROBOT]["hunt"] = {"monster": "13437"}
        self.assertEqual(check_provenance(record, base, {}), [])


def assemble(protos: list[tuple[list[tuple], list]]) -> bytes:
    """按 Lua 5.1 的格式拼一段字节码。第一个函数是主程序，其余是它的子函数。"""
    def constant(value) -> bytes:
        if isinstance(value, str):
            raw = value.encode() + b"\0"
            return b"\x04" + struct.pack("<I", len(raw)) + raw
        return b"\x03" + struct.pack("<d", value)

    def word(op: str, a: int, b: int, c: int | None = None) -> int:
        low = OPCODES.index(op) | a << 6
        return low | b << 14 if c is None else low | c << 14 | b << 23

    def function(at: int) -> bytes:
        code, consts = protos[at]
        children = range(1, len(protos)) if at == 0 else ()
        return (struct.pack("<III4B", 0, 0, 0, 0, 3, 0, 20)
                + struct.pack("<I", len(code)) + b"".join(struct.pack("<I", word(*line)) for line in code)
                + struct.pack("<I", len(consts)) + b"".join(map(constant, consts))
                + struct.pack("<I", len(children)) + b"".join(map(function, children))
                + struct.pack("<III", 0, 0, 0))

    return LUA_HEADER + function(0)


MAIN = ([("GETGLOBAL", 0, 0), ("CLOSURE", 1, 0), ("SETTABLE", 0, 257, 1), ("RETURN", 0, 1, 0)], ["Demo", "OnScene00000"])
K = 256  # 操作数加 256 表示常量表
# 选第一项播 010、011；选第二项播 012、020。行号相邻的 011 和 012 属于不同选项。
SCENE = (
    [
        ("SELF", 3, 0, K), ("GETTABLE", 5, 0, K + 1), ("GETTABLE", 6, 0, K + 2), ("GETTABLE", 7, 0, K + 3), ("CALL", 3, 5, 2),
        ("EQ", 0, 3, K + 4), ("JMP", 0, 131071 + 5),
        ("SELF", 4, 0, K + 5), ("GETTABLE", 6, 0, K + 6), ("GETTABLE", 7, 0, K + 7), ("CALL", 4, 4, 1), ("RETURN", 0, 1, 0),
        ("SELF", 4, 0, K + 5), ("GETTABLE", 6, 0, K + 8), ("GETTABLE", 7, 0, K + 9), ("CALL", 4, 4, 1), ("RETURN", 0, 1, 0),
    ],
    ["Menu", "TEXT_Q1_000_000", "TEXT_A1_000_001", "TEXT_A1_000_002", 1.0, "Talk",
     "TEXT_000_010", "TEXT_000_011", "TEXT_000_012", "TEXT_000_020"],
)


class HuntScriptTests(unittest.TestCase):
    def test_lines_follow_the_branch_not_their_numbers(self):
        self.assertEqual(run_dialogue(load_chunk(assemble([MAIN, SCENE])), "Demo"), [
            Branch("TEXT_Q1_000_000", "TEXT_A1_000_001", ("TEXT_000_010", "TEXT_000_011")),
            Branch("TEXT_Q1_000_000", "TEXT_A1_000_002", ("TEXT_000_012", "TEXT_000_020")),
        ])

    def test_unknown_script_features_stop(self):
        code, consts = SCENE
        broken = {
            "指令": ([("CONCAT", 3, 0, 1), *code], consts),
            "函数": (code, ["Shuffle", *consts[1:]]),
            "全局变量": ([("GETGLOBAL", 3, 0), *code], ["Mystery", *consts[1:]]),
            "没有结束": ([("JMP", 0, 131071 - 1), *code], consts),
        }
        for reason, scene in broken.items():
            with self.assertRaisesRegex(HuntSourceError, reason):
                run_dialogue(load_chunk(assemble([MAIN, scene])), "Demo")
        with self.assertRaisesRegex(HuntSourceError, "脚本格式"):
            load_chunk(b"\x1bLua\x53" + bytes(20))


class HuntRuleTests(unittest.TestCase):
    """两张地图：甲地有怪物 10、11、30，乙地有 20、30。30 在两地都出现。"""

    def setUp(self):
        self.marks = {"1": ["1", "", "1", "10"], "2": ["2", "", "2", "11"], "3": ["3", "", "3", "30"], "4": ["4", "", "1", "20"],
                      "5": ["5", "", "1", "99"]}
        self.names = {"10": "Alpha", "11": "Beta", "20": "Gamma", "30": "Delta", "99": "Minion"}
        self.targets = {"1": ["1", "10", "", "", "map-a"]}
        self.ranks = {"10": "B", "11": "A", "20": "B", "30": "S"}
        self.scripts = {
            "Foo_00001": [self.branch("Q1", 1, "10", 10), self.branch("Q1", 2, "11", 20), self.branch("Q1", 3, "30", 22),
                          Branch("Q1", "ask", ("x_000_001",))],
            "Bar_00002": [self.branch("Q1", 1, "20", 10)],
        }
        self.global_scripts = self.scripts
        self.spelling = {}

    @staticmethod
    def branch(menu, number, monster, line):
        return Branch(menu, f"{monster}_A1_000_{number:03}", (f"{monster}_000_{line:03}", f"{monster}_000_{line + 1:03}"))

    def titles(self, _script, option):
        if option == "ask":
            return dict.fromkeys(LANGS, "你是做什么的？")
        monster = option.split("_")[0]
        forms = {"zh-CN": "关于{}级怪物：某某——{}", "ja": "ランク{}：某々「{}」について", "en": "Tell me about the rank {} elite mark. ({})",
                 "de": "Erzähl mir mehr über das Hochwild vom Rang {}. ({})", "fr": "La cible de rang {} “{}”"}
        return {loc: form.format(self.ranks[monster], self.spelling.get((loc, monster), self.names[monster]))
                for loc, form in forms.items()}

    def read(self):
        territory = lambda tid, group: [tid, *[""] * 6, f"map-{tid}", *[""] * 36, group]  # noqa: E731
        sheets = {
            "NotoriousMonster": self.marks,
            # 99 在甲地列出三只，是随从
            "NotoriousMonsterTerritory": {"0": ["0"], "7": ["7", "1", "2", "3", "5", "5", "5", "0"], "8": ["8", "4", "3", "0"]},
            "TerritoryType": {"a": territory("a", "7"), "b": territory("b", "8"), "c": territory("c", "0")},
            "BNpcName": {k: [k, v] for k, v in self.names.items()},
            "MobHuntTarget": self.targets,
        }
        with mock.patch.object(hunt_rumours, "script_branches", lambda pack, script: pack[script]):
            return read_rumours(list(self.scripts), self.scripts, self.global_scripts,
                                HuntTables(lambda sheet, _loc: sheets[sheet]), self.titles)

    def assertStops(self, reason):
        with self.assertRaisesRegex(HuntSourceError, reason):
            self.read()

    def test_monsters_places_and_numbers(self):
        found = {r.id: (r.monster.id, r.map) for rows in self.read().values() for r in rows}
        # 30 和 11 的首行同在 2x 段，后一条用菜单序号；30 只归讲述它的甲地；随从和普通问答不算传闻
        self.assertEqual(found, {"hunt-foo_00001-1": ("10", "map-a"), "hunt-foo_00001-2": ("11", "map-a"),
                                 "hunt-foo_00001-3": ("30", "map-a"), "hunt-bar_00002-1": ("20", "map-b")})

    def test_client_differences_stop(self):
        self.global_scripts = {**self.scripts, "Bar_00002": [self.branch("Q1", 1, "20", 12)]}
        self.assertStops("国服和国际服的对话分支不同")

    def test_one_language_pointing_elsewhere_stops(self):
        for name in ("Beta", "Alpah", "Alph"):
            for loc in LANGS:
                self.spelling = {(loc, "10"): name}
                self.assertStops("没有指向同一只怪物")

    def test_wrong_rank_stops(self):
        self.ranks["10"] = "S"
        self.assertStops("等级不符")

    def test_shared_or_repeated_text_stops(self):
        foo = self.scripts["Foo_00001"]
        self.scripts["Foo_00001"] = [*foo[:2], Branch("Q1", foo[2].option, foo[1].lines), foo[3]]
        self.assertStops("共用正文行")
        self.scripts["Foo_00001"] = [*foo, Branch("Q1", foo[0].option, ("x_000_090",))]
        self.assertStops("同一选项会播放不同正文")

    def test_missing_or_repeated_monsters_stop(self):
        foo = self.scripts["Foo_00001"]
        self.scripts["Foo_00001"] = foo[1:]
        self.assertStops("1 只精英怪物没有传闻：.*Alpha")
        self.scripts["Foo_00001"] = [*foo, self.branch("Q1", 9, "10", 90)]
        self.assertStops("怪物 10 有两条传闻")

    def test_places_need_one_shared_map(self):
        self.scripts["Bar_00002"].append(self.branch("Q1", 2, "10", 30))
        self.assertStops("没有唯一的共同地图")

    def test_hunt_target_map_must_agree(self):
        self.targets["1"][4] = "map-b"
        self.assertStops("与狩猎目标表 map-b 不同")


class HuntClientTests(unittest.TestCase):
    """本机有客户端时，用生成脚本重新解析一遍，与基准逐行对照。"""

    def test_client_still_matches_the_verified_list(self):
        tools = SourceFileLoader("_local_assets", str(SCRIPTS / "extract-local-assets.py")).load_module()
        try:
            cn, gl, csv_root, _ = tools.discover_paths(ROOT)
        except (OSError, StopIteration):
            self.skipTest("本机没有客户端资料")
        if not gl or not cn.is_dir() or not csv_root.is_dir():
            self.skipTest("本机没有客户端资料")
        from csv_inputs import read_csv_table
        from cultural_geography_extractor import read_custom_exd_lines
        from quest_lore_matcher import FastExdSqPack, decode_sestring_bytes

        rows = read_csv_table(csv_root / "chs/CustomTalk.csv")[1]
        scripts = sorted({c for r in rows.values() for c in r[1:] if "_" in c and ("NotoriousMonsterHint" in c or c.startswith("CtsHnt"))})
        cn_text, gl_text = FastExdSqPack(cn), FastExdSqPack(gl)
        try:
            text = {s: {loc: dict(read_custom_exd_lines(cn_text if loc == "zh-CN" else gl_text, decode_sestring_bytes, s, sfx))
                        for loc, sfx in LANGS.items()} for s in scripts}
        finally:
            cn_text.close()
            gl_text.close()
        found = read_rumours(
            scripts, hunt_rumours.ScriptPack(cn), hunt_rumours.ScriptPack(gl),
            HuntTables(lambda sheet, loc: read_csv_table(csv_root / LANGS[loc] / f"{sheet}.csv")[1]),
            lambda script, key: {loc: text[script][loc].get(key, "") for loc in LANGS},
        )
        rumours = {r.id: r for rows in found.values() for r in rows}
        for key, row in EXPECTED.items():
            branch = rumours[key].branch
            self.assertEqual((rumours[key].monster.id, rumours[key].monster.rank), (row["monster"], row["rank"]), key)
            self.assertTrue(branch.option.endswith("_" + row["option"]), key)
            self.assertEqual(len(branch.lines), len(row["lines"]), key)
            self.assertTrue(all(full.endswith("_" + short) for full, short in zip(branch.lines, row["lines"])), key)


if __name__ == "__main__":
    unittest.main()
