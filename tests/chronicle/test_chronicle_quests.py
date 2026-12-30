"""任务数据专项回归：核对表挂接、真实客户端回归样本（68815/68816/70863）、消失任务恢复、20 条说话人真实身份与五语 SeString 原文完整性。"""
import copy
from importlib.machinery import SourceFileLoader
import json
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "src/lib/chronicle/data"
SCRIPTS = ROOT / "scripts/chronicle"
sys.path.insert(0, str(SCRIPTS))
from check_chronicle_data import LEFT_TAG, RAW_TEXT, check_quest_links, check_quests
from csv_inputs import QUEST_TAIL_COLUMNS, load_tables
from quest_lore_matcher import GENERIC_SHORT_NAMES, shared_settlement_names
from source_links import QUEST_LINKS, RELATIONS, SHARED_NAME_PENDING, shown


class ChronicleQuestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gaz = json.loads((DATA / "gazetteer.json").read_bytes())
        cls.shards = {
            loc: json.loads((DATA / f"quests/{loc}.json").read_bytes())
            for loc in ("zh-CN", "ja", "en", "de", "fr")
        }
        cls.lines = cls.shards["zh-CN"]["dialogues"]
        cls.quests = {q["id"]: q for q in cls.gaz["quests"]}

    def places(self, quest_id: int, gaz: dict | None = None) -> set[str]:
        return {n["id"] for n in (gaz or self.gaz)["nodes"] if quest_id in n["questIds"]}

    def test_previously_fixed_three_quests_do_not_regress(self):
        expected = {
            69904: ({"loc-zone-k5t1-3814", "loc-zone-m5f1-3880", "zone-m5f1"}, "zone-k5t1", "这个城市的以太之光广场"),
            70464: ({"zone-x6f2", "tural"}, "zone-x6f2", "一直在下雨，又没有阳光"),
            70453: ({"zone-x6f1", "xak-tural"}, "zone-x6f1", "夏劳尼荒野有不少崇灵之民"),
        }
        self.assertTrue(set(expected).issubset({int(q) for q in QUEST_LINKS}))
        for quest_id, (places, zone, phrase) in expected.items():
            self.assertEqual(self.places(quest_id), places, quest_id)
            # 接取区照客户端写，不随挂接改动
            self.assertEqual(self.quests[quest_id]["zoneId"], zone, quest_id)
            self.assertIn(phrase, "".join(b["line"] for b in self.lines[str(quest_id)]), quest_id)

    def test_all_reviewed_quests_match_quest_links_table(self):
        self.assertEqual(check_quests(self.gaz, self.shards), [])
        for qid_str, (name, links) in QUEST_LINKS.items():
            qid = int(qid_str)
            self.assertIn(qid, self.quests)
            self.assertEqual(self.quests[qid]["names"]["zh-CN"], name)
            expected_places = {nid for nid, (rel, _ev) in links.items() if shown(rel)}
            self.assertEqual(self.places(qid), expected_places, qid)

    def test_real_client_regression_samples_68815_68816_70863(self):
        # 1) 68815《预感》：接取在摩杜纳石之家，剧情调查摩杜纳水晶塔（希尔科斯峡谷）并跨世界抵达第一世界诺弗兰特水晶都
        self.assertEqual(self.quests[68815]["zoneId"], "zone-l1f1-01")
        self.assertEqual(
            self.places(68815),
            {"zone-l1f1-01", "loc-zone-l1f1-01-420", "first-world", "norvrandt", "crystarium"},
        )
        self.assertNotIn("loc-zone-l1f1-01-410", self.places(68815))

        # 2) 68816《第一世界的城市》：水晶都及城内三大设施与第一世界/诺弗兰特；仅提及的原初世界与游末邦不挂接
        self.assertEqual(self.quests[68816]["zoneId"], "crystarium")
        self.assertEqual(
            self.places(68816),
            {
                "crystarium",
                "loc-crystarium-3333",
                "loc-crystarium-3334",
                "loc-crystarium-3328",
                "first-world",
                "norvrandt",
            },
        )
        self.assertTrue(self.places(68816).isdisjoint({"hydaelyn", "eulmore"}))

        # 3) 70863《前往北方大地》：朱诺下层接取，赴夏劳尼荒野谢申内青磷泉并谈及尤卡图拉尔；绝不因短名挂到北萨纳兰青磷泉
        self.assertEqual(self.quests[70863]["zoneId"], "zone-y6f3")
        self.assertEqual(self.places(70863), {"zone-x6f1", "loc-zone-x6f1-4667", "yok-tural"})
        self.assertIn("青磷泉", GENERIC_SHORT_NAMES)
        self.assertTrue(
            self.places(70863).isdisjoint(
                {"loc-zone-w1f5-330", "zone-y6t1", "zone-x6t1", "loc-zone-x6f2-4685", "loc-zone-x6f3-3799"}
            )
        )

        # 本机存在客户端快照时，与真实导出表逐字段核对接取人、接取坐标、地图、地区与交付人
        extractor = SourceFileLoader("_ext_q", str(SCRIPTS / "extract-local-assets.py")).load_module()
        try:
            _sq_cn, _sq_gl, wb_csv, _dm = extractor.discover_paths(ROOT)
        except OSError:
            return
        subset = {k: csv_s for k, csv_s in __import__("csv_inputs").SHEETS.items() if k in ("Quest", "Level", "Map", "TerritoryType", "PlaceName", "JournalGenre", "JournalCategory", "JournalSection")}
        tables, issues = load_tables(wb_csv, subset)
        self.assertEqual(issues, [])
        q_cols, q_rows = tables.read("Quest", "chs")
        lv_cols, lv_rows = tables.read("Level", "chs")
        tt_cols, tt_rows = tables.read("TerritoryType", "chs")
        pn_cols, pn_rows = tables.read("PlaceName", "chs")

        expected_client = {
            # qid: (真 PlaceName(1642), 中文地名, Issuer{Start}, Issuer{Location}, Map, Territory, Target{End})
            "68815": ("481", "石之家", "1026990", "7746829", "136", "351", "1028924"),
            "68816": ("2951", "水晶都", "1028924", "7919035", "497", "819", "1028925"),
            "70863": ("5139", "朱诺下层", "1054311", "11826746", "955", "1265", "1054326"),
        }
        for qid, (pn_id, pn_zh, issuer, loc_id, map_id, terr_id, target) in expected_client.items():
            qrow = q_rows[qid]
            # 旧版 1514 列在 7.x 客户端恒为 0，真实地名位于尾部 1642 列
            self.assertEqual(qrow[1514], "0", qid)
            self.assertEqual(qrow[QUEST_TAIL_COLUMNS["PlaceName"]], pn_id, qid)
            self.assertEqual(pn_rows[pn_id][pn_cols["Name"]], pn_zh, qid)
            self.assertEqual(qrow[q_cols["Issuer{Start}"]], issuer, qid)
            self.assertEqual(qrow[q_cols["Issuer{Location}"]], loc_id, qid)
            self.assertEqual(qrow[q_cols["Target{End}"]], target, qid)
            self.assertEqual(lv_rows[loc_id][lv_cols["Map"]], map_id, qid)
            self.assertEqual(tt_rows[terr_id][tt_cols["Map"]], map_id, qid)

    def test_three_disappeared_quests_restored_with_true_places_and_pickup_zones(self):
        expected = {
            66047: (
                "zone-w1f1",
                {"carteneau-flats", "zone-f1t2", "loc-zone-f1t2-787", "zone-w1t1-01", "limsa-upper"},
            ),
            69492: (
                "zone-f1t2",
                {"zone-w1t1-01", "loc-zone-w1t1-01-640", "firmament"},
            ),
            69493: (
                "zone-w1t1-01",
                {"limsa-lower", "limsa-upper", "firmament"},
            ),
        }
        for qid, (pickup_zone, attached_places) in expected.items():
            self.assertIn(qid, self.quests, qid)
            self.assertEqual(self.quests[qid]["zoneId"], pickup_zone, qid)
            self.assertEqual(self.places(qid), attached_places, qid)
            for loc, shard in self.shards.items():
                self.assertTrue(shard["dialogues"].get(str(qid)), f"{loc}:{qid}")

    def test_cross_world_and_short_name_false_links_stay_removed_while_valid_links_stay_kept(self):
        self.assertEqual(SHARED_NAME_PENDING, frozenset())
        removed_false_links = (
            (69498, "loc-limsa-upper-764"),
            (69498, "loc-zone-w1t1-01-772"),
            (70452, "loc-zone-w1f5-330"),
            (70863, "loc-zone-w1f5-330"),
            (70715, "loc-zone-w1t2-01-774"),
            (69131, "loc-zone-l1f1-01-420"),
            (71009, "loc-zone-l1f1-01-420"),
            (68058, "doman-enclave"),
            (70044, "hydaelyn"),
            (66170, "gyr-abania"),
            (68722, "gyr-abania"),
            (70399, "bozja"),
            (70487, "zone-w1eb"),
        )
        for qid, nid in removed_false_links:
            self.assertNotIn(nid, self.places(qid), f"{qid} -> {nid}")

        preserved_valid_links = (
            (66233, "loc-zone-w1t2-01-774"),
            (70488, "loc-zone-x6f3-3799"),
            (70072, "silvertear-lake"),
            (70072, "loc-zone-l1f1-01-421"),
            (68058, "loc-yanxia-2755"),
            (68058, "loc-yanxia-2810"),
            (69131, "loc-crystarium-2982"),
            (71009, "loc-crystarium-2982"),
            (70044, "ancient-world"),
        )
        for qid, nid in preserved_valid_links:
            self.assertIn(nid, self.places(qid), f"{qid} -> {nid}")

    def test_twenty_previously_unstable_speakers_are_resolved_to_true_client_actors(self):
        expected_speakers = {
            "65970": ("挥金如土的年轻人", "well-heeled youth", "Betuchter Jüngling"),
            "67784": ("爱因扎尔", "Eynzahr", "Eynzahr"),
            "68409": ("悲伤的女子", "somber sibling", "Traurige Frau"),
            "68971": ("认真的历史学者", "high-strung historian", "Bierernster Historiker"),
            "68989": ("烦恼的猎人", "bashful bowman", "Geplagter Jäger"),
            "69038": ("巡游遗迹的旅者", "traveling historian", "Reisender Forscher"),
            "69047": ("尘族守墓人", "graveyard keeper", "Grabwächter"),
            "69050": ("少年的父亲", "chiseled miner", "Altgedienter Minenarbeiter"),
            "69497": ("艾因哈特家的士兵", "House Haillenarte soldier", "Soldat der Haillenartes"),
            "69793": ("疲惫的星战士", "weary Radiant", "Erschöpfte Kriegerin des Himmelsheeres"),
            "69833": ("疯狂的创造者", "eccentric creator", "Exzentrischer Beobachter"),
            "69841": ("浮岛调整员", "isle surveyor", "Inselwartin"),
            "69856": ("属性增殖炉的职员", "elemental reactor operator", "Angestellter des Elementbrüters"),
            "69865": ("拉拉菲尔族兽医", "vexed veterinarian", "Lalafell-Veterinär"),
            "69866": ("猫魅族烹调师", "distressed chef", "Miqo'te-Köchin"),
            "70561": ("萨雷安博物学家", "determined naturalist", "Entschlossener Naturforscher"),
            "70619": ("温和的哈努族", "carefree Hanu", "Entspannter Hanuhanu"),
            "70632": ("心有不甘的灵豹之民", "unnerved hunter", "Reumütiger Xbr'aal"),
            "70695": ("注视着坟墓的众阳之民", "graveyard visitor", "Andächtiger Shetona"),
            "70846": ("档案", "Archive", "Archiv"),
        }
        for qid, (zh_spk, en_spk, de_spk) in expected_speakers.items():
            self.assertEqual(self.shards["zh-CN"]["dialogues"][qid][0]["speaker"], zh_spk, qid)
            self.assertEqual(self.shards["en"]["dialogues"][qid][0]["speaker"], en_spk, qid)
            self.assertEqual(self.shards["de"]["dialogues"][qid][0]["speaker"], de_spk, qid)

    def test_five_locale_dialogues_have_zero_control_tags_or_duplicate_lines(self):
        bracket_tag = re.compile(r"\[[A-Za-z]\]")
        pua = re.compile(r"[\ue000-\uf8ff]")
        for loc, shard in self.shards.items():
            for qid, blocks in shard["dialogues"].items():
                seen_lines: set[str] = set()
                for blk in blocks:
                    for field in ("speaker", "line"):
                        val = blk[field]
                        self.assertIsNone(RAW_TEXT.search(val), (loc, qid, field, val))
                        self.assertIsNone(LEFT_TAG.search(val), (loc, qid, field, val))
                        self.assertIsNone(pua.search(val), (loc, qid, field, val))
                        self.assertIsNone(bracket_tag.search(val), (loc, qid, field, val))
                        self.assertNotIn("(-K-)", val, (loc, qid, field))
                    self.assertNotIn(blk["line"], seen_lines, (loc, qid, blk["line"]))
                    seen_lines.add(blk["line"])
        # 日语 <Ruby> 专名与德语 <SoftHyphen/> 名牌还原抽查
        ja_66043 = "".join(b["line"] for b in self.shards["ja"]["dialogues"]["66043"])
        self.assertIn("メテオ計劃", ja_66043)
        self.assertEqual(self.shards["de"]["dialogues"]["69040"][0]["speaker"], "Erfahrener Schatzsucher")

    def test_every_link_states_relation_and_evidence(self):
        for quest_id, (_, links) in QUEST_LINKS.items():
            self.assertTrue(all(relation in RELATIONS and evidence for relation, evidence in links.values()), quest_id)
            self.assertIn("about", {relation for relation, _ in links.values()}, quest_id)
        self.assertFalse(shown("pickup") or shown("scene") or shown("mention"))
        self.assertTrue(shown("about") and shown("summary"))

    def test_shared_names_only_count_in_the_pickup_zone(self):
        names = shared_settlement_names([
            ("loc-a-1", "locality", "a", ("以太之光广场",)),
            ("loc-b-1", "locality", "b", ("以太之光广场", "渡轮码头")),
            ("loc-b-2", "locality", "b", ("渡轮码头",)),
            ("c", "region", None, ("银泪湖",)),
            ("loc-d-1", "locality", "d", ("银泪湖",)),
        ])
        self.assertEqual(names, {"以太之光广场"})

    def test_checker_reports_misplaced_quests(self):
        self.assertEqual(check_quest_links(self.gaz), [])
        broken = copy.deepcopy(self.gaz)
        nodes = {n["id"]: n for n in broken["nodes"]}
        nodes["zone-x6f2"]["questIds"].remove(70464)
        nodes["loc-crystarium-3241"]["questIds"].append(69904)
        nodes["loc-kugane-2931"]["questIds"].append(65643)
        self.assertEqual(
            {(i["code"], i["id"]) for i in check_quest_links(broken)},
            {("quest-link", "70464"), ("quest-link", "69904"), ("quest-shared-name", "65643")},
        )


if __name__ == "__main__":
    unittest.main()
