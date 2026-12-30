"""资料主题与来源记录的回归：错配不得复发，生成脚本不得打乱句序。"""
import copy
import json
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "src/lib/chronicle/data"
SCRIPTS = ROOT / "scripts/chronicle"
sys.path.insert(0, str(SCRIPTS))
from check_chronicle_data import check_lore, check_reviews, check_seeds, check_subjects, load_reviews, title_matches_place
from encyclopaedia_lore_seeds import ENCYCLOPAEDIA_LOCALITY_SEEDS, ENCYCLOPAEDIA_MAIN_NODE_SEEDS, ENCYCLOPAEDIA_PEOPLE_SEEDS
from provenance import check_provenance, describe_item
from source_links import DEITY_LINKS, FAUNA_LINKS, PEOPLE_WITHOUT_SOURCE, POLITY_RELATIONS, RELATIONS, shown


class ChronicleSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gaz = json.loads((DATA / "gazetteer.json").read_bytes())
        cls.shards = {lang: json.loads((DATA / "lore" / f"{lang}.json").read_bytes())
                      for lang in ("zh-CN", "ja", "en", "de", "fr")}
        cls.zh = cls.shards["zh-CN"]
        cls.node_ids = {n["id"] for n in cls.gaz["nodes"]}

    def codes(self, base):
        return {(i["code"], i["id"]) for i in check_subjects(self.gaz, base)}

    def test_committed_data_matches_reviewed_links(self):
        self.assertEqual(check_subjects(self.gaz, self.zh), [])
        self.assertEqual(check_reviews(load_reviews(), self.zh), [])

    def test_reported_mismatches_stay_fixed(self):
        items, links = self.zh["items"], self.zh["nodeItemIds"]
        # 镜像世界只作条目，原初世界用自己的总述
        self.assertIn("ak-33", links["hydaelyn"])
        for nid in ("hydaelyn", "ancient-world", "northern-empty", "sharlayan", "sea-of-stars"):
            self.assertEqual(self.zh["nodeOverviews"][nid], ENCYCLOPAEDIA_MAIN_NODE_SEEDS[nid], nid)
        for shard in self.shards.values():
            self.assertNotEqual(shard["polities"]["polity-tuliyollal"]["body"], shard["items"]["ak-146"]["body"])
            self.assertNotIn(shard["peopleOverviews"]["tural-shetona"],
                             [i["body"] for i in shard["items"].values() if i["kind"] == "sightseeing"])
        # 战狮从近东进口到萨纳兰
        self.assertIn("mount-32", links["near-east"])
        self.assertNotIn("mount-32", links["thanalan"])
        self.assertEqual(self.zh["peopleOverviews"]["kin-ancients"], ENCYCLOPAEDIA_PEOPLE_SEEDS["kin-ancients"])
        self.assertEqual(set(PEOPLE_WITHOUT_SOURCE) & self.zh["peopleOverviews"].keys(), set())
        self.assertEqual({k for k in items if k in ("lore-w-redmoon", "lore-w-sub")}, set())

    def test_castrum_meridianum_text_reaches_the_map_node(self):
        # 客户端有两个同名地名。正文曾写在地图不用的 260 上，页面改用了出击前的动员
        nid = "loc-zone-w1f5-333"
        self.assertNotIn("loc-zone-w1f5-260", self.node_ids | ENCYCLOPAEDIA_LOCALITY_SEEDS.keys())
        text = ENCYCLOPAEDIA_LOCALITY_SEEDS[nid]
        self.assertEqual(self.zh["nodeOverviews"][nid], [text])
        # 攻入、达成目标、撤军、没有完全占领是四件事，都要写到
        for fact in ("占领外围", "攻入", "破坏究极神兵", "撤军", "没有完全占领"):
            self.assertIn(fact, text)
        for lang, shard in self.shards.items():
            self.assertIn("cfc-15", shard["nodeItemIds"][nid], lang)
            if lang != "zh-CN":
                self.assertEqual(shard["nodeOverviews"][nid], [shard["items"]["cfc-15"]["body"]], lang)

    def test_seeds_must_point_to_existing_nodes(self):
        self.assertEqual(check_seeds(self.gaz), [])
        found = [i["detail"] for i in check_seeds(self.gaz, ["loc-zone-w1f5-260", "hydaelyn"], ["kin-unknown"])
                 if i["level"] == "error"]
        self.assertEqual(found, ["百科种子 -> loc-zone-w1f5-260", "百科种子 -> kin-unknown"])

    def test_ancients_keep_a_sourced_overview(self):
        pid = "kin-ancients"
        self.assertNotIn(pid, PEOPLE_WITHOUT_SOURCE)
        for lang, shard in self.shards.items():
            self.assertEqual(shard["peopleOverviews"][pid], ENCYCLOPAEDIA_PEOPLE_SEEDS[pid], lang)
        base = {"items": {}, "nodeOverviews": {}, "peopleOverviews": {pid: "x"}, "polities": {},
                "nodeItemIds": {}, "nodePolityIds": {}}
        record = {"contents": {}, "overviews": {}, "polities": {}, "links": [],
                  "peoples": {pid: {"sources": {}, "languages": ["zh-CN"]}}}
        self.assertIn(("missing-source", pid), [(i["code"], i["id"]) for i in check_provenance(record, base, {})])

    def test_retired_fate_stays_out(self):
        for lang, shard in self.shards.items():
            self.assertNotIn("fate-173", shard["items"], lang)
            self.assertFalse([nid for nid, ids in shard["nodeItemIds"].items() if "fate-173" in ids], lang)
        shards = copy.deepcopy(self.shards)
        for shard in shards.values():
            shard["items"]["fate-173"] = {"id": "fate-173", "kind": "fate", "name": "※β1不要：", "body": "※β1不要："}
        self.assertIn(("retired-record", "fate-173"), {(i["code"], i["id"]) for i in check_lore(self.gaz, shards)})

    def test_war_results_are_kept_by_number(self):
        """罗菲有两条战果记录，标题都是人名，讲的是当兵和逃亡两段经历。别的条目同类同名仍只留一条。"""
        for lang, shard in self.shards.items():
            items, links = shard["items"], shard["nodeItemIds"]
            self.assertEqual([i for i in links["valnain"] if i.startswith("myc-")], ["myc-22", "myc-13", "myc-37"], lang)
            self.assertEqual(items["myc-13"]["name"], items["myc-37"]["name"])
            self.assertNotEqual(items["myc-13"]["body"], items["myc-37"]["body"])
            self.assertEqual([node for node, ids in links.items() if "myc-37" in ids], ["valnain"])
        items = self.zh["items"]
        for node, ids in self.zh["nodeItemIds"].items():
            titles = [(items[i]["kind"], items[i]["name"]) for i in ids if items[i]["kind"] not in ("fate", "sightseeing") and not i.startswith("myc-")]
            self.assertEqual(len(titles), len(set(titles)), node)

    def test_checker_reports_each_mismatch(self):
        base = copy.deepcopy(self.zh)
        items = base["items"]
        base["nodeOverviews"]["hydaelyn"] = [items["ak-33"]["body"]]
        base["nodeOverviews"]["dravania"] = list(base["nodeOverviews"]["abalathia"])
        base["polities"]["polity-tuliyollal"]["body"] = items["ak-146"]["body"]
        base["polities"]["polity-doma"]["body"] = base["nodeOverviews"]["zone-f1t1"][0]
        sight = next(i for i in items.values() if i["kind"] == "sightseeing")
        base["peopleOverviews"]["tural-shetona"] = sight["body"]
        base["peopleOverviews"]["bt-14"] = base["nodeOverviews"]["zone-f1t1"][0]
        base["nodeItemIds"]["thanalan"].append("mount-32")
        base["nodePolityIds"]["aldenard"] = [*base["nodePolityIds"].get("aldenard", []), "deity-12"]
        found = self.codes(base)
        self.assertTrue({
            ("overview-subject", "hydaelyn"), ("overview-shared", "abalathia dravania"),
            ("polity-subject", "polity-tuliyollal"), ("polity-subject", "polity-doma"),
            ("people-subject", "tural-shetona"), ("people-subject", "bt-14"),
            ("fauna-link", "mount-32"), ("deity-link", "deity-12"),
        } <= found, found)

    def test_title_must_name_the_place(self):
        for title, place in (("人偶军事基地", "人偶军事基地"), ("神灵圣域放浪神古神殿", "放浪神古神殿"),
                             ("水晶塔 古代人迷宫", "水晶塔"), ("朱诺：第一巡行", "朱诺")):
            self.assertTrue(title_matches_place(title, place), (title, place))
        for title, place in (("镜像世界", "原初世界"), ("图拉尔威爪", "图拉尔"), ("复制工厂废墟", "人偶军事基地"), ("", "")):
            self.assertFalse(title_matches_place(title, place), (title, place))

    def test_link_tables_point_to_existing_places(self):
        for iid, (name, places) in FAUNA_LINKS.items():
            self.assertTrue(name and places, iid)
            self.assertTrue(places.keys() <= self.node_ids, iid)
        for places in (*DEITY_LINKS.values(), *POLITY_RELATIONS.values()):
            self.assertTrue(places.keys() <= self.node_ids)
            self.assertTrue(all(relation in RELATIONS for relation, _ in places.values()))
        self.assertEqual(DEITY_LINKS.keys(), {str(i) for i in range(1, 13)})
        for pid, places in POLITY_RELATIONS.items():
            linked = {nid for nid, ids in self.zh["nodePolityIds"].items() if pid in ids}
            self.assertTrue(places.keys() <= linked, pid)
        self.assertFalse(shown("mention") or shown("introduced"))
        self.assertTrue(shown("origin") and shown("historical"))

    def test_every_item_traces_to_a_source_row(self):
        seeds = {i.removeprefix("lore-"): {} for i in self.zh["items"] if i.startswith("lore-")}
        for iid in self.zh["items"]:
            self.assertIsNotNone(describe_item(iid, seeds), iid)
        self.assertEqual(describe_item("mount-32", {})[0], ["MountTransient:32"])
        self.assertEqual(describe_item("fish-2-6", {})[0], ["FishingSpot:2", "FishParameter:6"])
        self.assertEqual(describe_item("hunt-ctshnt60riskymobthavnair_00762-1", {})[0], ["custom/ctshnt60riskymobthavnair_00762"])
        self.assertIsNone(describe_item("lore-unknown", {}))
        self.assertIsNone(describe_item("mystery-1", {}))

    def test_missing_sources_and_hidden_relations_are_errors(self):
        base = {"items": {"mount-32": {}}, "nodeOverviews": {"a": ["x"]}, "peopleOverviews": {}, "polities": {},
                "nodeItemIds": {"a": ["mount-32"], "b": ["mount-32"]}, "nodePolityIds": {}}
        record = {"contents": {"mount-32": {"sources": []}}, "overviews": {"a": {"sources": ["AkatsukiNoteString:1"]}},
                  "peoples": {}, "polities": {}, "links": [{"node": "a", "id": "mount-32", "relation": "mention"}]}
        found = [(i["code"], i["id"]) for i in check_provenance(record, base, {})]
        self.assertEqual(sorted(found), [("hidden-relation", "mount-32"), ("missing-source", "mount-32"),
                                         ("missing-source", "mount-32")])

    def test_human_review_wins(self):
        base = self.zh
        entry = {"status": "rejected", "reviewer": "测试", "date": "2026-12-28"}
        codes = lambda reviews: [i["code"] for i in check_reviews(reviews, base)]  # noqa: E731
        self.assertEqual(codes({"near-east|mount-32": entry}), ["review-rejected"])
        self.assertEqual(codes({"thanalan|mount-32": entry}), [])
        self.assertEqual(codes({"people|tural-shetona": entry, "dravania|overview": entry}), ["review-rejected"] * 2)
        self.assertEqual(codes({"near-east|mount-32": {**entry, "status": "confirmed"}}), [])
        self.assertEqual(codes({"thanalan|mount-32": {**entry, "status": "confirmed"}}), ["review-stale"])
        self.assertEqual(codes({"near-east|mount-32": {"status": "maybe"}}), ["review-invalid"])

    def test_seed_text_keeps_sentence_order(self):
        for name in ("build-gazetteer-lore.py", "cultural_geography_extractor.py", "encyclopaedia_lore_seeds.py"):
            text = (SCRIPTS / name).read_text(encoding="utf-8")
            self.assertNotRegex(text, r"restructure_non_client_prose|hashlib|shuffle", name)
        overviews = self.zh["nodeOverviews"]
        for nid, text in ENCYCLOPAEDIA_LOCALITY_SEEDS.items():
            if nid in overviews and sorted(text) == sorted(overviews[nid][0]):
                self.assertEqual(overviews[nid][0], text, nid)
        shown_main = [t for nid, texts in ENCYCLOPAEDIA_MAIN_NODE_SEEDS.items() for t in texts if t in overviews.get(nid, [])]
        self.assertGreater(len(shown_main), 20)
        for pid, text in ENCYCLOPAEDIA_PEOPLE_SEEDS.items():
            self.assertEqual(self.zh["peopleOverviews"][pid], text, pid)
        # 打乱句序曾把后半句甩到开头
        broken = [i["id"] for i in self.zh["items"].values() if i["id"].startswith("lore-")
                  and re.match(r"(而|但|却|并|其中|由此|因此)", i["body"])]
        self.assertEqual(broken, [])

    def test_page_code_never_reads_internal_records(self):
        for path in (ROOT / "src").rglob("*"):
            if path.suffix in (".ts", ".vue", ".js"):
                text = path.read_text(encoding="utf-8")
                for word in ("provenance", "source_review", "source-review"):
                    if word in text and "chronicle" in path.as_posix():
                        self.fail(f"{path} 引用了内部来源记录 {word}")
        allowed = {"id", "kind", "name", "body", "lead", "zoneId", "xPct", "yPct"}
        for shard in self.shards.values():
            self.assertEqual({k for item in shard["items"].values() for k in item} - allowed, set())
            self.assertEqual({k for p in shard["polities"].values() for k in p}, {"id", "kind", "icon", "name", "body"})


if __name__ == "__main__":
    unittest.main()
