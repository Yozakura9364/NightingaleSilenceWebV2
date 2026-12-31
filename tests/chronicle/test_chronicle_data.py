"""仅用本地目录、五语风物和生成规则做回归，不启动提取。"""
import contextlib
import copy
import io
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "src/lib/chronicle/data"
sys.path.insert(0, str(ROOT / "scripts/chronicle"))
from check_chronicle_data import check_aliases, check_gazetteer, check_lore, check_quests, is_retired_text, load_shards, require_clean
from chronology_seed import CHRONOLOGY_SEEDS
from cultural_geography_extractor import is_excluded_gathered_produce


class ChronicleDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        catalog = json.loads((DATA / "gazetteer.json").read_bytes())
        cls.catalog = catalog
        cls.nodes = {n["id"]: n for n in catalog["nodes"]}
        cls.shards = {lang: json.loads((DATA / "lore" / f"{lang}.json").read_bytes())
                      for lang in ("zh-CN", "ja", "en", "de", "fr")}
        cls.zh = cls.shards["zh-CN"]

    def test_place_aliases_point_to_existing_nodes(self):
        aliases = json.loads((DATA / "place-aliases.json").read_bytes())
        self.assertEqual(check_aliases(self.catalog, aliases), [])
        broken = check_aliases(self.catalog, {"森都": ["zone-f1t1", "no-such-node"], "空": []})
        self.assertEqual([i["code"] for i in broken], ["alias-node-missing", "alias-empty"])

    def test_local_people_require_explicit_links(self):
        humanoids = [p for p in self.catalog["peoples"] if p["kind"] != "allied"]
        allied = [p for p in self.catalog["peoples"] if p["kind"] == "allied"]
        humanoid_ids = {p["id"] for p in humanoids}
        self.assertEqual(len(self.catalog["peoples"]), 76)
        self.assertEqual(len(humanoids), 41)
        self.assertEqual(len(allied), 35)
        self.assertEqual([p["id"] for p in humanoids if p["id"].startswith("bt-")], ["bt-14"])
        self.assertEqual([p["id"] for p in humanoids if p["id"].startswith("kin-")], ["kin-ancients"])
        bt14 = next(p for p in humanoids if p["id"] == "bt-14")
        self.assertEqual((bt14["kind"], bt14["names"]["zh-CN"], bt14["names"]["en"]), ("race", "矮人族", "Dwarves"))
        self.assertNotIn("icon", bt14)

        bt_allied = [p for p in allied if p["id"].startswith("bt-")]
        tier_b_allied = [p for p in allied if p["id"].startswith("allied-")]
        self.assertEqual((len(bt_allied), len(tier_b_allied)), (19, 16))
        self.assertTrue(all(p.get("icon", "").startswith("ui/icon/065000/") for p in bt_allied))
        for lang, shard in self.shards.items():
            self.assertEqual(set(shard["peopleOverviews"].keys()), {p["id"] for p in self.catalog["peoples"]}, lang)

        def humanoids_of(nid: str) -> list[str]:
            return [pid for pid in self.nodes[nid]["peoples"] if pid in humanoid_ids]

        self.assertEqual(humanoids_of("kholusia"), ["first-hume", "bt-14", "first-mystel"])
        self.assertEqual(self.nodes["kholusia"]["peoples"], ["first-hume", "bt-14", "first-mystel", "allied-hobgoblins"])
        self.assertEqual(self.nodes["loc-kholusia-3105"]["peoples"], ["bt-14"])
        self.assertEqual(self.nodes["loc-kholusia-3073"]["peoples"], ["bt-14"])
        self.assertEqual(humanoids_of("zone-m5f1"), ["race-1", "race-6"])
        self.assertIn("bt-15", self.nodes["zone-m5f1"]["peoples"])
        self.assertEqual(self.nodes["zone-m5f2"]["peoples"], ["garlean"])
        self.assertEqual(self.nodes["zone-n5f1"]["peoples"], ["kin-ancients"])
        self.assertEqual(humanoids_of("hingashi"), ["race-1", "race-5", "tribe-11"])
        self.assertIn("allied-tengu", self.nodes["hingashi"]["peoples"])
        for nid in (
            "oghomoro", "xelphatol", "il-mheg", "tempest",
            "yugram-river", "loc-zone-w1f3-308", "loc-tempest-3194", "zone-w1f4-01",
            "isle-of-val", "eureka-anemos", "sharlayan", "unnamed-island",
        ):
            self.assertEqual(humanoids_of(nid), [], nid)
        for nid in ("yugram-river", "loc-zone-w1f3-308", "loc-tempest-3194", "isle-of-val", "eureka-anemos", "sharlayan", "unnamed-island"):
            self.assertEqual(self.nodes[nid]["peoples"], [], nid)
        for tier, count in (("locality", 15), ("zone", 29)):
            self.assertEqual(sum(n["tier"] == tier and bool(humanoids_of(n["id"])) for n in self.nodes.values()), count)
        for nid in (
            "zone-w1f4-01", "zone-f1f2", "loc-zone-f1f2-77", "zone-f1f4", "loc-zone-r1f1-393",
            "outer-la-noscea", "upper-la-noscea", "western-la-noscea", "loc-western-la-noscea-363",
            "zone-d2f2", "zone-a2f1", "zone-d2f1", "zone-d2f3",
            "ruby-sea", "zone-g3f1", "zone-g3f2", "yanxia", "azim-steppe",
            "il-mheg", "raktika", "amh-araeng", "tempest",
            "zone-u5f1", "zone-u5f2", "zone-y6t1", "zone-y6f1", "zone-y6f2", "zone-y6f3",
        ):
            expected_min = 1 if nid.startswith("loc-") else (3 if nid == "yanxia" else 2)
            self.assertGreaterEqual(len(self.zh["nodeOverviews"].get(nid, [])), expected_min, nid)

    def test_chronology_preserves_seed_order_and_links(self):
        self.assertEqual(len(CHRONOLOGY_SEEDS), 67)
        reverse = {}
        for cid, _, _, _, _, _, targets in CHRONOLOGY_SEEDS:
            self.assertTrue(set(targets) <= self.nodes.keys())
            for nid in targets:
                reverse.setdefault(nid, []).append(cid)
        self.assertEqual(sum(map(len, reverse.values())), 239)
        for lang, shard in self.shards.items():
            self.assertEqual(len(shard["chronology"]), 67)
            for pos, (entry, seed) in enumerate(zip(shard["chronology"], CHRONOLOGY_SEEDS), 1):
                self.assertEqual((entry["id"], entry["order"], entry["eraGroup"], entry["nodeIds"]),
                                 (seed[0], pos, seed[1], seed[6]))
                self.assertTrue(entry["body"] == seed[5], (lang, seed[0]))
            self.assertEqual(shard["nodeChronologyIds"], reverse)

    def test_southern_thanalan_and_empty_entries(self):
        self.assertTrue(all(any(s.strip() for s in n["names"].values()) for n in self.nodes.values()))
        for shard in self.shards.values():
            ids = shard["nodePolityIds"]
            self.assertTrue(ids.keys() <= self.nodes.keys())
            self.assertTrue({"deity-09", "polity-immortal-flames"} <= set(ids["zone-w1f4-01"]))
            self.assertTrue(set(ids["zone-w1f4-01"]) <= shard["polities"].keys())
            self.assertNotIn("vvd-0", shard["items"])
            links = shard["nodeItemIds"]
            self.assertIn("fate-575", links["western-la-noscea"])
            self.assertTrue(links.keys() <= self.nodes.keys())
            self.assertTrue({k for group in links.values() for k in group} == shard["items"].keys())
            self.assertTrue(links == self.zh["nodeItemIds"])

    def test_produce_excludes_restoration_collectable_and_custom_delivery_items(self):
        prods = [v for k, v in self.zh["items"].items() if v["kind"] == "produce" and k.startswith("prod-")]
        self.assertGreaterEqual(len(prods), 70)
        forbidden = (
            "重建用的", "伊修加德重建", "收藏用", "面向收藏家", "不定性", "收藏品采集时",
            "收藏品交易专用", "鲁什芒德纪念医院", "奇珍异宝的", "城市房屋净化用品",
            "魔法大学的留学生", "不会记录在采集笔记中",
        )
        for item in prods:
            text = f"{item['name']}\n{item['body']}"
            for bad in forbidden:
                self.assertNotIn(bad, text, item["id"])
        self.assertTrue(
            is_excluded_gathered_produce(
                item_id="28765",
                zh_name="重建用的紫杉原木",
                zh_desc="可以在东部林区采集到的用来重建伊修加德的资材。\n伊修加德重建工程专用",
                search_category="49",
                is_collectable=False,
                always_collectable=False,
                excluded_supply_ids=set(),
                collectables_shop_ids=set(),
            )
        )
        self.assertTrue(
            is_excluded_gathered_produce(
                item_id="33232",
                zh_name="茶会用品的素材",
                zh_desc="为鲁什芒德纪念医院的住院患者准备的茶会用品的素材。",
                search_category="0",
                is_collectable=True,
                always_collectable=False,
                excluded_supply_ids={"33232"},
                collectables_shop_ids=set(),
            )
        )
        self.assertFalse(
            is_excluded_gathered_produce(
                item_id="12889",
                zh_name="伊修加德柠檬",
                zh_desc="味道温和的柠檬。",
                search_category="44",
                is_collectable=False,
                always_collectable=False,
                excluded_supply_ids=set(),
                collectables_shop_ids={"12889"},
            )
        )

    def test_hingashi_excludes_dalmasca_ivalice_quests_and_includes_rokkon(self):
        for hub_id in ("hingashi", "kugane"):
            qids = set(self.nodes[hub_id]["questIds"])
            self.assertTrue(qids.isdisjoint({68628, 68723, 68629, 68727}), hub_id)
        for dal_id in ("dalmasca", "rabanastre", "ridorana"):
            self.assertTrue({68628, 68723} <= set(self.nodes[dal_id]["questIds"]), dal_id)
        for rokkon_id in ("hingashi", "shishu", "mount-rokkon"):
            self.assertIn(70269, self.nodes[rokkon_id]["questIds"], rokkon_id)
        self.assertNotIn(70269, self.nodes["zone-k5t1"]["questIds"])

    def errors(self, issues):
        return {(i["code"], i["id"]) for i in issues if i["level"] == "error"}

    def test_committed_data_has_no_errors(self):
        issues = [*check_gazetteer(self.catalog), *check_lore(self.catalog, self.shards),
                  *check_quests(self.catalog, load_shards(DATA / "quests"))]
        self.assertEqual(self.errors(issues), set())
        self.assertNotIn("fate-173", self.zh["items"])

    def test_checker_reports_each_broken_gazetteer_record(self):
        gaz = copy.deepcopy(self.catalog)
        nodes = {n["id"]: n for n in gaz["nodes"]}
        nodes["zone-f1t1"]["names"]["ja"] = " "
        nodes["zone-m5f1"]["peoples"] = ["bt-999"]
        nodes["tempest"]["questIds"] = [1]
        nodes["zone-f1t1"]["mapLinks"][0]["targetNodeId"] = "nowhere"
        nodes["yugram-river"]["id"] = "loc-zone-0"
        next(p for p in gaz["peoples"] if p["id"] == "tribe-3")["raceId"] = "race-99"
        found = self.errors(check_gazetteer(gaz))
        self.assertTrue({("empty-name", "zone-f1t1"), ("broken-link", "zone-m5f1"), ("broken-link", "tempest"),
                         ("broken-link", "zone-f1t1"), ("placeholder-id", "loc-zone-0"),
                         ("broken-link", "tribe-3")} <= found)

    def test_checker_reports_each_broken_lore_record(self):
        shards = copy.deepcopy(self.shards)
        ja = shards["ja"]
        ja["items"]["ak-30"]["body"] = ""
        del ja["items"]["ak-126"]
        ja["items"]["ak-33"]["body"] = "※β1不要："
        ja["polities"]["polity-tuliyollal"]["name"] = ""
        for links in ja["nodeItemIds"].values():
            if "mount-32" in links:
                links.remove("mount-32")
        issues = check_lore(self.catalog, shards)
        found = self.errors(issues)
        self.assertTrue({("empty-body", "ak-30"), ("locale-mismatch", "ak-126"), ("retired-record", "ak-33"),
                         ("empty-name", "polity-tuliyollal"), ("unused-record", "mount-32")} <= found)
        self.assertIn("broken-link", {code for code, _ in found})
        gaps = {(i["id"], i["detail"]) for i in issues if i["code"] == "untranslated"}
        self.assertIn(("leve-832", "leve zh-CN"), gaps)
        del shards["fr"]
        self.assertIn(("missing-locale", "fr"), self.errors(check_lore(self.catalog, shards)))

    def test_generators_stop_on_errors_only(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            require_clean("只有提醒", [{"level": "warning", "code": "untranslated", "id": "x", "detail": "leve ja"}])
            with self.assertRaises(SystemExit):
                require_clean("有错误", [{"level": "error", "code": "empty-name", "id": "x", "detail": ""}])
        self.assertTrue(all(map(is_retired_text, ("※β1不要：", "未使用", "UNUSED"))))
        self.assertFalse(any(map(is_retired_text, ("if you are unused to it", "不要靠近这里"))))


if __name__ == "__main__":
    unittest.main()
