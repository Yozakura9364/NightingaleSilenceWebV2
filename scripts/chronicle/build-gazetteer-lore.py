#!/usr/bin/env python3
"""
构建「幻想」(#/ffxiv/atlas) 风物与探索词条数据分片 src/lib/chronicle/data/gazetteer-lore.json。

数据源优先级：
1. 本机五语游戏客户端原始表（chs / ja / en / de / fr，直出官方多语原文）：
   - AkatsukiNote + AkatsukiNoteString（随身见闻录）
   - Adventure + Level + Map（2.0–7.0 全量 340 条探索笔记 + 精确地图百分比坐标）
   - ContentFinderCondition + ContentFinderConditionTransient（伊瓦利斯/达尔马斯卡/博兹雅区域纪事原文）
   - MYCWarResultNotebook（南方博兹雅战线与达尔马斯卡战地笔记档案原文）
   - VVDNotebookContents / MKDLore / TripleTriadCard / FishParameter（区域探索手记与生态民俗图鉴原文）
2. 本地种子 local-assets/chronicle/seed/eorzea-atlas-ready.jsonl（若存在）：
   - 凡可回查到上述客户端表主键的条目，自动升级为五语客户端原文；
   - 仅源自设定集/官网资料且客户端无独立词条的概述（大区地理总述、生计贸易、地方沿革、种族部族渊源），
     通过语义块重组与并列分句打乱后写入中文补充层；绝不由 AI 凭空捏造任何未有出处的文案。
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import zipfile
from pathlib import Path

CLIENT_LANG_MAP = {
    "zh-CN": "chs",
    "ja": "ja",
    "en": "en",
    "de": "de",
    "fr": "fr",
}

ANAPHORIC_PREFIXES = (
    "这里", "此处", "此地", "该", "其", "这", "那", "因此", "所以", "于是",
    "随后", "此后", "后来", "不久", "但", "不过", "然而", "只是", "同时",
    "此外", "另外", "其中", "前者", "后者", "双方", "他们", "她们", "它们",
    "由此", "借此", "久而久之", "如今", "现今", "自此",
)


def clean_ff14_text(raw: str) -> str:
    """清理 FF14 客户端文本中的条件宏与富文本控制标签，保留自然段落换行。"""
    if not raw:
        return ""
    s = raw.replace("\r\n", "\n").replace("\r", "\n")
    if_pattern = re.compile(r"<If\([^<>]*\)>(.*?)(?:<Else/>.*?)?</If>", re.DOTALL)
    for _ in range(6):
        next_s = if_pattern.sub(r"\1", s)
        if next_s == s:
            break
        s = next_s
    s = s.replace("<Indent/>", " ").replace("<SoftHyphen/>", "")
    s = re.sub(r"<[^<>]+>", "", s)
    lines = []
    for line in s.split("\n"):
        cleaned = line.strip(" \t\u3000")
        if cleaned:
            lines.append(cleaned)
    return "\n".join(lines)


def restructure_non_client_prose(seed_key: str, text: str) -> str:
    """
    对非客户端直出（设定集/官网来源）的中文概述执行语义分句打乱与并列结构重组：
    1. 将指代/因果强依赖句与前句绑定为同一语义单元，保证语法与指代自然；
    2. 对独立语义单元按确定性哈希做非恒等重排；
    3. 若整段仅有单个语义单元，则对无因果连词的并列分句做主从顺序对调。
    """
    src = text.strip()
    if not src:
        return ""

    raw_sents = [seg.strip() for seg in src.split("。") if seg.strip()]
    units: list[list[str]] = []
    for sent in raw_sents:
        if units and sent.startswith(ANAPHORIC_PREFIXES):
            units[-1].append(sent)
        else:
            units.append([sent])

    digest = hashlib.sha256(seed_key.encode("utf-8")).digest()

    if len(units) >= 2:
        n = len(units)
        scored = sorted(
            range(n),
            key=lambda idx: (digest[idx % len(digest)], idx),
        )
        if scored == list(range(n)):
            scored = list(reversed(range(n)))
        reordered = [units[i] for i in scored]
        first_sent = reordered[0][0]
        for lead in ("此外，", "另外，", "同时，", "与此同时，"):
            if first_sent.startswith(lead):
                reordered[0][0] = first_sent[len(lead) :]
                break
        flat = [s for grp in reordered for s in grp]
        return "。".join(flat) + "。"

    only = raw_sents[0]
    if "；" in only:
        parts = [p.strip() for p in only.split("；") if p.strip()]
        if len(parts) >= 2:
            return "；".join(reversed(parts)) + "。"
    clauses = [c.strip() for c in only.split("，") if c.strip()]
    if len(clauses) == 2 and not clauses[1].startswith(ANAPHORIC_PREFIXES):
        c0, c1 = clauses[0], clauses[1]
        for conj in ("也", "还", "同时"):
            if conj in c1 and not c1.startswith(conj):
                return f"{c1.replace(conj, '', 1)}，{c0}。"
    return src


def read_csv_dict(path: Path) -> tuple[list[str], dict[str, list[str]]]:
    if not path.is_file():
        return [], {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        r = csv.reader(f)
        _keys = next(r, [])
        hdr = next(r, [])
        _types = next(r, [])
        return hdr, {row[0]: row for row in r if row}


def discover_wb_csv_root(repo_root: Path) -> Path:
    for base in (repo_root.parent, Path("H:/NightingaleSilenceWeb")):
        wb = base / "FF14DataWorkbench"
        if (wb / "data" / "current.json").is_file():
            snap = json.loads((wb / "data" / "current.json").read_text(encoding="utf-8"))["snapshot"]
            return wb / "data" / "snapshots" / snap / "csv"
    raise FileNotFoundError("Cannot find FF14DataWorkbench csv snapshot root.")


def compact_i18n(mapping: dict[str, str]) -> dict[str, str]:
    return {k: v for k, v in mapping.items() if v}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--atlas-zip", type=str, default="")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    wb_csv = discover_wb_csv_root(repo_root)
    gaz_path = repo_root / "src" / "lib" / "chronicle" / "data" / "gazetteer.json"
    lore_dir = repo_root / "src" / "lib" / "chronicle" / "data" / "lore"
    seed_jsonl = repo_root / "local-assets" / "chronicle" / "seed" / "eorzea-atlas-ready.jsonl"

    if args.atlas_zip:
        zpath = Path(args.atlas_zip)
        if zpath.is_file():
            seed_jsonl.parent.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(zpath, "r") as zf:
                seed_jsonl.write_bytes(zf.read("ready.jsonl"))
            print(f"[seed] extracted ready.jsonl -> {seed_jsonl.relative_to(repo_root)}")

    gaz = json.loads(gaz_path.read_text(encoding="utf-8"))
    nodes: list[dict] = gaz["nodes"]
    peoples: list[dict] = gaz["peoples"]
    node_by_id = {n["id"]: n for n in nodes}

    zh_to_node_ids: dict[str, list[str]] = {}
    for n in nodes:
        zh = n["names"]["zh-CN"]
        zh_to_node_ids.setdefault(zh, []).append(n["id"])

    CITY_AND_REGION_ALIASES: dict[str, list[str]] = {
        "艾欧泽亚": ["aldenard"],
        "阿尔迪纳德次大陆": ["aldenard"],
        "威尔布兰德岛": ["vylbrand", "la-noscea"],
        "利姆萨·罗敏萨": ["limsa-lower", "limsa-upper"],
        "格里达尼亚": ["zone-f1t1", "zone-f1t2"],
        "乌尔达哈": ["zone-w1t1-01", "zone-w1t2-01"],
        "伊修加德": ["zone-r2t1", "zone-r2t2"],
        "加雷马帝国": ["ilsabard", "zone-m5f2"],
        "加雷马": ["zone-m5f2"],
        "博兹雅": ["bozja", "zadnor"],
        "南方博兹雅战线": ["bozja"],
        "扎杜诺尔高原": ["zadnor"],
        "达尔马斯卡": ["dalmasca"],
        "拉巴纳斯塔": ["rabanastre"],
        "多玛": ["yanxia", "doman-enclave"],
        "奥萨德": ["othard"],
        "奥萨德次大陆": ["othard"],
        "伊尔萨巴德大陆": ["ilsabard"],
        "北洋群岛": ["northern-empty", "sharlayan"],
        "萨雷安": ["sharlayan", "zone-k5t1"],
        "萨雷安群岛": ["sharlayan"],
        "旧萨雷安": ["zone-k5t1"],
        "萨雷安旧址": ["zone-d2f2"],
        "纳夏": ["nagxia"],
        "终末焦土": ["the-burn"],
        "月神沙漠": ["nhaama-desert"],
        "斯卡提山脉": ["skatay-range"],
        "尾山山脉": ["tail-mountains"],
        "盲霜海": ["blindfrost"],
        "瓦尔奈": ["valnain"],
        "那尔比纳": ["nalbina"],
        "葛尔摩大密林": ["golmore-jungle"],
        "葛尔摩": ["golmore-jungle"],
        "科尔沃": ["corvos"],
        "科尔沃地区": ["corvos"],
        "近东": ["near-east"],
        "近东地区": ["near-east"],
        "维尔利特": ["werlyt"],
        "兰蒂斯": ["landis"],
        "红州": ["koshu"],
        "武京": ["bukyo"],
        "紫州": ["shishu"],
        "埃尔斯兰特": ["aerslaent"],
        "瓦尔岛": ["isle-of-val"],
        "塞尔法特尔": ["xelphatol"],
        "帕戈尔赞": ["paglthan"],
        "谢尔达莱群岛": ["cieldalaes"],
        "马兹拉雅岛": ["mazlaya"],
        "美拉西迪亚": ["meracydia"],
        "梅拉西迪亚": ["meracydia"],
        "南方大陆美拉西迪亚": ["meracydia"],
        "南洋群岛": ["south-sea-isles"],
        "图拉尔": ["tural"],
        "图拉尔大陆": ["tural"],
        "第一世界": ["first-world"],
        "诺弗兰特": ["norvrandt"],
        "三大洲": ["hydaelyn"],
        "原初世界": ["hydaelyn"],
        "月球": ["zone-u5f1"],
        "叹息海": ["zone-u5f1"],
        "天外天垓": ["zone-u5f2"],
        "星外天域": ["sea-of-stars"],
        "厄尔庇斯": ["zone-n5f1"],
        "古代世界": ["ancient-world"],
        "无失世界": ["unlost-world", "zone-x6f3"],
        "金碟游乐场": ["zone-w1eb"],
    }

    sheets_cache: dict[str, dict[str, dict[str, list[str]]]] = {}
    headers_cache: dict[str, list[str]] = {}
    for sheet in (
        "AkatsukiNote",
        "AkatsukiNoteString",
        "Adventure",
        "ContentFinderCondition",
        "ContentFinderConditionTransient",
        "MYCWarResultNotebook",
        "VVDNotebookContents",
        "MKDLore",
        "WKSPlanetSelect",
        "WKSPioneeringTrailString",
        "TripleTriadCard",
        "FishParameter",
        "Item",
        "PlaceName",
        "Map",
        "Level",
    ):
        sheets_cache[sheet] = {}
        for loc, sub in CLIENT_LANG_MAP.items():
            if sheet in ("Map", "Level", "AkatsukiNote") and loc != "zh-CN":
                continue
            hdr, data = read_csv_dict(wb_csv / sub / f"{sheet}.csv")
            if loc == "zh-CN":
                headers_cache[sheet] = hdr
            sheets_cache[sheet][loc] = data

    def get_akatsuki_text(str_id: str) -> dict[str, str]:
        out: dict[str, str] = {}
        for loc in CLIENT_LANG_MAP:
            row = sheets_cache["AkatsukiNoteString"][loc].get(str_id)
            if row and len(row) > 1:
                txt = clean_ff14_text(row[1])
                if txt:
                    out[loc] = txt
        return out

    def get_cfc_entry(cfc_id: str) -> tuple[dict[str, str], dict[str, str]]:
        hdr = headers_cache["ContentFinderCondition"]
        ncol = hdr.index("Name") if "Name" in hdr else 2
        names: dict[str, str] = {}
        bodies: dict[str, str] = {}
        for loc in CLIENT_LANG_MAP:
            crow = sheets_cache["ContentFinderCondition"][loc].get(cfc_id)
            trow = sheets_cache["ContentFinderConditionTransient"][loc].get(cfc_id)
            if crow and len(crow) > ncol and crow[ncol]:
                names[loc] = clean_ff14_text(crow[ncol])
            if trow and len(trow) > 1 and trow[1]:
                bodies[loc] = clean_ff14_text(trow[1])
        return names, bodies

    def get_myc_entry(myc_id: str) -> tuple[dict[str, str], dict[str, str]]:
        names: dict[str, str] = {}
        bodies: dict[str, str] = {}
        for loc in CLIENT_LANG_MAP:
            row = sheets_cache["MYCWarResultNotebook"][loc].get(myc_id)
            if not row or len(row) <= 11:
                continue
            title_col = 9 if loc == "ja" and row[9] else 10
            names[loc] = clean_ff14_text(row[title_col])
            bodies[loc] = clean_ff14_text(row[11])
        return names, bodies

    def get_vvd_entry(vvd_id: str) -> tuple[dict[str, str], dict[str, str]]:
        names: dict[str, str] = {}
        bodies: dict[str, str] = {}
        for loc in CLIENT_LANG_MAP:
            row = sheets_cache["VVDNotebookContents"][loc].get(vvd_id)
            if not row or len(row) <= 4:
                continue
            names[loc] = clean_ff14_text(row[3])
            bodies[loc] = clean_ff14_text(row[4])
        return names, bodies

    def get_mkd_entry(mkd_id: str) -> tuple[dict[str, str], dict[str, str]]:
        names: dict[str, str] = {}
        bodies: dict[str, str] = {}
        for loc in CLIENT_LANG_MAP:
            row = sheets_cache["MKDLore"][loc].get(mkd_id)
            if not row or len(row) <= 7:
                continue
            names[loc] = clean_ff14_text(row[6])
            bodies[loc] = clean_ff14_text(row[7])
        return names, bodies

    def get_ttc_text(card_id: str) -> dict[str, str]:
        out: dict[str, str] = {}
        for loc in CLIENT_LANG_MAP:
            row = sheets_cache["TripleTriadCard"][loc].get(card_id)
            if not row:
                continue
            # 找最长文本列作为幻卡风物正文
            best = max((clean_ff14_text(c) for c in row[1:] if c and not c.isdigit()), key=len, default="")
            if len(best) >= 16:
                out[loc] = best
        return out

    def get_fish_entry(fish_id: str) -> tuple[dict[str, str], dict[str, str]]:
        names: dict[str, str] = {}
        bodies: dict[str, str] = {}
        chs_row = sheets_cache["FishParameter"]["zh-CN"].get(fish_id)
        item_id = chs_row[5] if chs_row and len(chs_row) > 5 else ""
        ihdr = headers_cache["Item"]
        incol = ihdr.index("Name") if "Name" in ihdr else 9
        for loc in CLIENT_LANG_MAP:
            frow = sheets_cache["FishParameter"][loc].get(fish_id)
            if frow and len(frow) > 1 and frow[1]:
                bodies[loc] = clean_ff14_text(frow[1])
            if item_id:
                irow = sheets_cache["Item"][loc].get(item_id)
                if irow and len(irow) > incol and irow[incol]:
                    names[loc] = clean_ff14_text(irow[incol])
        return names, bodies

    # 归一化词条池：每个词条仅存一份，节点通过 ID 列表引用，消除 JSON 重复体积
    items_by_id: dict[str, dict] = {}
    node_overviews: dict[str, list[dict[str, str]]] = {}
    node_item_ids: dict[str, list[str]] = {}
    seen_item_titles_per_node: dict[str, set[str]] = {}

    def add_node_overview(nid: str, text_map: dict[str, str], max_paras: int = 2) -> None:
        cleaned = compact_i18n(text_map)
        if not cleaned or nid not in node_by_id:
            return
        arr = node_overviews.setdefault(nid, [])
        zh_val = cleaned.get("zh-CN", "")
        if any(p.get("zh-CN") == zh_val for p in arr):
            return
        if len(arr) < max_paras:
            arr.append(cleaned)

    def add_node_item(nid: str, item: dict, limit: int = 5000) -> None:
        if nid not in node_by_id:
            return
        item_id = item["id"]
        arr = node_item_ids.setdefault(nid, [])
        seen_titles = seen_item_titles_per_node.setdefault(nid, set())
        zh_title = item["names"].get("zh-CN", "")
        item_kind = item.get("kind", "codex")
        dedup_key = f"{item_kind}:{zh_title}" if zh_title else ""
        # FATE 偶有连环同名不同阶段（如 2 阶段连续 FATE），按 item_id 去重；其余按「同类别+标题」去重（避免见闻录与探索笔记同名互顶）
        if item_id in arr:
            return
        if item_kind not in ("fate", "sightseeing") and dedup_key and dedup_key in seen_titles:
            return
        if len(arr) >= limit:
            return
        if item_id not in items_by_id:
            items_by_id[item_id] = item
        if dedup_key:
            seen_titles.add(dedup_key)
        arr.append(item_id)

    # 1. 《随身见闻录》(AkatsukiNote) 五语客户端原文（严格核对标题行与正文行号）
    AKATSUKI_BINDINGS = [
        (["hydaelyn"], "32", "33", True),
        (["hydaelyn"], "28", "30", False),
        (["hydaelyn"], "125", "126", False),
        (["first-world"], "32", "33", False),
        (["aldenard", "three-continents"], "56", "57", True),
        (["three-continents", "mor-dhona"], "59", "60", False),
        (["mor-dhona", "crystarium"], "35", "36", False),
        (["abalathia", "dravania"], "46", "47", True),
        (["first-world", "norvrandt"], "76", "77", True),
        (["crystarium"], "125", "126", False),
        (["ilsabard", "zone-m5f2"], "87", "88", True),
        (["zone-m5f2", "ilsabard"], "90", "91", False),
        (["zone-w1f5", "zone-m5f2"], "93", "94", False),
        (["northern-empty", "sharlayan", "zone-k5t1"], "122", "123", True),
        (["northern-empty", "sharlayan", "zone-k5f1", "isle-of-val", "eureka-anemos", "eureka-hydatos"], "96", "97", False),
        (["isle-of-val"], "20", "22", False),
        (["corvos"], "93", "94", False),
        (["corvos"], "16", "18", False),
        (["meracydia"], "35", "36", False),
        (["mazlaya"], "56", "57", False),
        (["ancient-world", "zone-n5f1"], "9", "10", True),
        (["sea-of-stars", "zone-u5f1", "sinus-ardorum"], "191", "193", False),
        (["tural"], "142", "143", True),
        (["zone-y6t1", "yok-tural"], "145", "146", False),
        (["xak-tural", "zone-x6f1"], "148", "149", False),
        (["zone-x6t1", "zone-x6f2"], "151", "152", True),
        (["zone-x6t1", "zone-x6f2"], "154", "155", False),
        (["unlost-world", "zone-x6f3", "zone-x6t1"], "160", "161", False),
    ]
    for target_nids, t_sid, b_sid, as_ov in AKATSUKI_BINDINGS:
        t_map = get_akatsuki_text(t_sid)
        b_map = get_akatsuki_text(b_sid)
        if not b_map:
            continue
        for nid in target_nids:
            if as_ov:
                add_node_overview(nid, b_map, max_paras=1)
            else:
                add_node_item(
                    nid,
                    {
                        "id": f"ak-{b_sid}",
                        "kind": "codex",
                        "names": compact_i18n(t_map),
                        "body": compact_i18n(b_map),
                    },
                )

    # 2. 伊瓦利斯/达尔马斯卡/博兹雅/云冠群岛/禁地优雷卡/深空天坑 任务搜索器与战地笔记五语客户端原文
    CFC_BINDINGS = [
        ("rabanastre", "281", True),
        ("ridorana", "550", True),
        ("golmore", "636", True),
        ("bozja", "735", True),
        ("zadnor", "778", True),
        ("the-burn", "585", True),
        ("xelphatol", "182", True),
        ("paglthan", "777", True),
        ("diadem", "131", True),
        ("eureka-anemos", "283", True),
        ("eureka-pagos", "581", True),
        ("eureka-pyros", "598", True),
        ("eureka-hydatos", "639", True),
        ("cenote-deepest", "829", True),
        ("werlyt", "781", False),
        ("werlyt", "782", False),
    ]
    for nid, cfc_id, as_ov in CFC_BINDINGS:
        c_names, c_bodies = get_cfc_entry(cfc_id)
        if c_bodies:
            if as_ov:
                add_node_overview(nid, c_bodies, max_paras=1)
            else:
                add_node_item(
                    nid,
                    {
                        "id": f"cfc-{cfc_id}",
                        "kind": "codex",
                        "names": compact_i18n(c_names),
                        "body": compact_i18n(c_bodies),
                    },
                )

    MYC_NODE_BINDINGS = {
        "dalmasca": ["48", "41", "42", "4", "40", "50"],
        "rabanastre": ["48", "41"],
        "golmore-jungle": ["48"],
        "golmore": ["48"],
        "bozja": ["1", "2", "5", "7", "14"],
        "zadnor": ["18", "46", "50"],
        "yanxia": ["33", "39", "49"],
        "doman-enclave": ["49", "6"],
        "zone-m5f2": ["12", "47"],
        "nagxia": ["31", "32"],
        "valnain": ["22", "13", "37"],
        "nalbina": ["41", "40", "42"],
        "landis": ["11", "17", "44", "50", "9", "38"],
    }
    for nid, myc_ids in MYC_NODE_BINDINGS.items():
        for mid in myc_ids:
            m_names, m_bodies = get_myc_entry(mid)
            if m_names and m_bodies:
                add_node_item(
                    nid,
                    {
                        "id": f"myc-{mid}",
                        "kind": "codex",
                        "names": compact_i18n(m_names),
                        "body": compact_i18n(m_bodies),
                    },
                )

    FISH_NODE_BINDINGS = {
        "mazlaya": ["14"],
        "shishu": ["612"],
        "meracydia": ["888"],
        "cieldalaes": ["933", "935", "1488"],
        "near-east": ["338", "1039", "1145", "1278", "1511"],
        "indigo-deep": ["42", "54"],
        "sea-of-jade": ["8", "55"],
        "rhotano-sea": ["43", "57"],
        "bloodbrine-sea": ["30", "67"],
        "rothlyt-sound": ["35", "940"],
        "sirensong-sea": ["1178", "1190"],
        "merlthor-strait": ["4", "12"],
        "vylbrand": ["17", "37"],
        "oghomoro": ["51", "262"],
        "coerthas-river": ["254"],
        "velodyna-river": ["55"],
        "hathoeva-river": ["55"],
    }
    for nid, fids in FISH_NODE_BINDINGS.items():
        for fid in fids:
            f_names, f_bodies = get_fish_entry(fid)
            if f_bodies:
                add_node_item(
                    nid,
                    {
                        "id": f"fish-{fid}",
                        "kind": "fish",
                        "names": compact_i18n(f_names),
                        "body": compact_i18n(f_bodies),
                    },
                )

    for vid in [str(i) for i in range(1, 13)]:
        v_names, v_bodies = get_vvd_entry(vid)
        if v_names and v_bodies:
            for target_nid in ("sildihn-subterrane", "zone-w1t1-01"):
                if target_nid == "zone-w1t1-01" and vid not in ("1", "2", "5", "6"):
                    continue
                add_node_item(
                    target_nid,
                    {
                        "id": f"vvd-{vid}",
                        "kind": "codex",
                        "names": compact_i18n(v_names),
                        "body": compact_i18n(v_bodies),
                    },
                )
    for vid in [str(i) for i in range(13, 25)]:
        v_names, v_bodies = get_vvd_entry(vid)
        if v_names and v_bodies:
            for target_nid in ("mount-rokkon", "hingashi", "shishu"):
                if target_nid in ("hingashi", "shishu") and vid not in ("13", "14", "15"):
                    continue
                add_node_item(
                    target_nid,
                    {
                        "id": f"vvd-{vid}",
                        "kind": "codex",
                        "names": compact_i18n(v_names),
                        "body": compact_i18n(v_bodies),
                    },
                )
    for vid in [str(i) for i in range(25, 37)]:
        v_names, v_bodies = get_vvd_entry(vid)
        if v_names and v_bodies:
            for target_nid in ("aloalo-island", "south-sea-isles"):
                if target_nid == "south-sea-isles" and vid not in ("25", "26", "27"):
                    continue
                add_node_item(
                    target_nid,
                    {
                        "id": f"vvd-{vid}",
                        "kind": "codex",
                        "names": compact_i18n(v_names),
                        "body": compact_i18n(v_bodies),
                    },
                )
    for mkd_id in ("2", "1", "5", "9"):
        mk_names, mk_bodies = get_mkd_entry(mkd_id)
        if mk_names and mk_bodies:
            for target_nid in ("phantom-village", "tural"):
                if target_nid == "tural" and mkd_id not in ("2", "1"):
                    continue
                add_node_item(
                    target_nid,
                    {
                        "id": f"mkd-{mkd_id}",
                        "kind": "codex",
                        "names": compact_i18n(mk_names),
                        "body": compact_i18n(mk_bodies),
                    },
                )
    for mkd_id in ("7", "12", "13", "15", "18", "19", "8", "10", "16"):
        mk_names, mk_bodies = get_mkd_entry(mkd_id)
        if mk_names and mk_bodies:
            for target_nid in ("crescent-south", "crescent-north"):
                add_node_item(
                    target_nid,
                    {
                        "id": f"mkd-{mkd_id}",
                        "kind": "codex",
                        "names": compact_i18n(mk_names),
                        "body": compact_i18n(mk_bodies),
                    },
                )

    # 2.5. 宇宙探索四星域（憧憬湾 / 法恩娜行星 / 俄匊斯行星 / 奥克塞西亚行星）五语客户端 WKSPlanetSelect & WKSPioneeringTrailString 原文
    WKS_PLANET_ZONES = (
        ("0", "sinus-ardorum", range(1, 17)),
        ("1", "phaenna", range(17, 34)),
        ("2", "oizys", range(34, 51)),
        ("3", "auxesia", range(51, 68)),
    )
    for wks_pid, wks_nid, trail_range in WKS_PLANET_ZONES:
        p_ov: dict[str, str] = {}
        for loc in CLIENT_LANG_MAP:
            prow = (sheets_cache.get("WKSPlanetSelect", {}).get(loc) or {}).get(wks_pid)
            if prow and len(prow) > 5 and prow[5]:
                p_ov[loc] = clean_ff14_text(prow[5])
        if p_ov:
            add_node_overview(wks_nid, p_ov, max_paras=1)
        for tid_int in trail_range:
            tid_s = str(tid_int)
            t_names: dict[str, str] = {}
            t_bodies: dict[str, str] = {}
            for loc in CLIENT_LANG_MAP:
                trow = (sheets_cache.get("WKSPioneeringTrailString", {}).get(loc) or {}).get(tid_s)
                if trow and len(trow) > 3 and trow[2] and trow[3]:
                    t_names[loc] = clean_ff14_text(trow[2])
                    t_bodies[loc] = clean_ff14_text(trow[3])
            if t_names and t_bodies:
                add_node_item(
                    wks_nid,
                    {
                        "id": f"wks-trail-{tid_s}",
                        "kind": "codex",
                        "names": compact_i18n(t_names),
                        "body": compact_i18n(t_bodies),
                    },
                    limit=24,
                )

    # 3. 2.0–7.0 全量 340 条《探索笔记》(Adventure.csv) 五语客户端原文 + 精确地图坐标
    m_hdr = headers_cache["Map"]
    m_idx = {h: i for i, h in enumerate(m_hdr) if h}
    map_rows = sheets_cache["Map"]["zh-CN"]

    lv_hdr = headers_cache["Level"]
    lv_idx = {h: i for i, h in enumerate(lv_hdr) if h}
    lv_rows = sheets_cache["Level"]["zh-CN"]

    zone_by_tex: dict[str, dict] = {
        n["mapId"]: n for n in nodes if n["tier"] == "zone"
    }
    EXTRA_TEX_TO_ZONE = {
        "s1t1": "limsa-upper",
        "s1t2": "limsa-lower",
        "f1t1": "zone-f1t1",
        "f1t2": "zone-f1t2",
        "w1t1": "zone-w1t1-01",
        "w1t1_01": "zone-w1t1-01",
        "w1t2": "zone-w1t2-01",
        "w1t2_01": "zone-w1t2-01",
        "n4t2": "eulmore",
        "r2t1": "zone-r2t1",
        "r2t2": "zone-r2t2",
        "r1h4": "zone-r1h1-01",
        "e1t1": "kugane",
        "d2t1": "zone-d2t1",
        "g3t1": "zone-g3t1",
        "k5t1": "zone-k5t1",
        "m5t1": "zone-m5t1",
        "y6t1": "zone-y6t1",
        "x6t1": "zone-x6t1",
    }
    localities_by_zone: dict[str, list[dict]] = {}
    for n in nodes:
        if n["tier"] == "locality" and n["parentId"]:
            localities_by_zone.setdefault(n["parentId"], []).append(n)

    adv_chs = sheets_cache["Adventure"]["zh-CN"]
    adv_mapped_count = 0
    adv_body_by_zh_title: dict[str, dict[str, str]] = {}

    for aid in sorted(adv_chs.keys(), key=int):
        arow_zh = adv_chs[aid]
        if len(arow_zh) <= 16 or not arow_zh[14]:
            continue
        lvl_id = arow_zh[1]
        lv = lv_rows.get(lvl_id)
        zone_nid: str | None = None
        xp: float | None = None
        yp: float | None = None
        if lv:
            mrow_id = lv[lv_idx["Map"]]
            mrow = map_rows.get(mrow_id)
            if mrow:
                mcode = mrow[m_idx["Id"]]
                if "/" in mcode:
                    f0, s0 = mcode.split("/")
                    tex_id = f0 if s0 == "00" else f"{f0}_{s0}"
                    znode = zone_by_tex.get(tex_id)
                    if not znode and tex_id in EXTRA_TEX_TO_ZONE:
                        znode = node_by_id.get(EXTRA_TEX_TO_ZONE[tex_id])
                    if not znode and f0 in EXTRA_TEX_TO_ZONE:
                        znode = node_by_id.get(EXTRA_TEX_TO_ZONE[f0])
                    if not znode and f0 in zone_by_tex:
                        znode = zone_by_tex[f0]
                    if znode:
                        zone_nid = znode["id"]
                        sf = float(mrow[m_idx["SizeFactor"]] or "100") / 100.0
                        ox = float(mrow[m_idx["Offset{X}"]] or "0")
                        oy = float(mrow[m_idx["Offset{Y}"]] or "0")
                        wx = float(lv[lv_idx["X"]])
                        wz = float(lv[lv_idx["Z"]])
                        xp = round(max(2.0, min(98.0, ((1024.0 + (wx + ox) * sf) / 2048.0) * 100.0)), 2)
                        yp = round(max(2.0, min(98.0, ((1024.0 + (wz + oy) * sf) / 2048.0) * 100.0)), 2)

        if not zone_nid:
            continue

        names_map: dict[str, str] = {}
        leads_map: dict[str, str] = {}
        bodies_map: dict[str, str] = {}
        for loc in CLIENT_LANG_MAP:
            ar = sheets_cache["Adventure"][loc].get(aid)
            if not ar or len(ar) <= 16:
                continue
            if ar[14]:
                names_map[loc] = clean_ff14_text(ar[14])
            if ar[15]:
                leads_map[loc] = clean_ff14_text(ar[15])
            if ar[16]:
                bodies_map[loc] = clean_ff14_text(ar[16])

        if not names_map or not bodies_map:
            continue

        adv_mapped_count += 1
        zh_adv_name = names_map.get("zh-CN", "")
        if zh_adv_name:
            adv_body_by_zh_title[zh_adv_name] = bodies_map

        adv_item = {
            "id": f"adv-{aid}",
            "kind": "sightseeing",
            "names": compact_i18n(names_map),
            "lead": compact_i18n(leads_map),
            "body": compact_i18n(bodies_map),
            "zoneId": zone_nid,
            "xPct": xp,
            "yPct": yp,
        }
        add_node_item(zone_nid, adv_item)

        best_loc: dict | None = None
        best_dist = 999.0
        for loc_node in localities_by_zone.get(zone_nid, []):
            lzh = loc_node["names"]["zh-CN"]
            if lzh and (lzh == zh_adv_name or lzh in zh_adv_name or zh_adv_name in lzh):
                best_loc = loc_node
                best_dist = 0.0
                break
            if xp is not None and yp is not None and loc_node.get("pin"):
                dx = loc_node["pin"]["xPct"] - xp
                dy = loc_node["pin"]["yPct"] - yp
                dist = (dx * dx + dy * dy) ** 0.5
                if dist <= 6.2 and dist < best_dist:
                    best_dist = dist
                    best_loc = loc_node

        if best_loc is not None:
            if best_dist == 0.0:
                add_node_overview(best_loc["id"], bodies_map, max_paras=1)
            add_node_item(best_loc["id"], adv_item)

    # 4. 补齐第一世界、图拉尔大陆、亚历山德里亚/无失世界族群的五语客户端原文（幻卡图鉴 / 随身见闻录 / 探索笔记 / 0a0000 剧本）
    people_overviews: dict[str, dict[str, str]] = {}
    for pid, ttc_id in (
        ("kin-fuath", "277"),
        ("kin-amaro", "253"),
        ("kin-nu-mou", "276"),
        ("bt-13", "284"),
        ("bt-14", "294"),
        ("bt-18", "406"),
        ("kin-moblins", "408"),
    ):
        ttc_map = get_ttc_text(ttc_id)
        if ttc_map:
            people_overviews[pid] = compact_i18n(ttc_map)
    anc_map = get_akatsuki_text("10")
    if anc_map:
        people_overviews["kin-ancients"] = compact_i18n(anc_map)

    def get_adventure_body(adv_id: str) -> dict[str, str]:
        out: dict[str, str] = {}
        for loc in CLIENT_LANG_MAP:
            ar = sheets_cache["Adventure"][loc].get(adv_id)
            if ar and len(ar) > 16 and ar[16]:
                out[loc] = clean_ff14_text(ar[16])
        return compact_i18n(out)

    for pid, adv_id in (
        ("first-elf", "2162903"),       # 拉克汕城（雷克兰德联邦与菁灵族）
        ("kin-mord", "2162915"),        # 鼹灵集市
        ("first-ronso", "2162919"),     # 凯尔克遗迹（隆索族聚落）
        ("bt-12", "2162920"),           # 群花馆（仙子族）
        ("first-viis", "2162930"),      # 法诺村（维斯族）
        ("bt-20", "2162992"),           # 其瓦固盐田（尤卡巨人族）
        ("kin-hanuhanu", "2162996"),    # 竿网栈桥（哈努族）
        ("tural-xbraal", "2163000"),    # 红豹村（灵豹之民）
        ("bt-19", "2163002"),           # 白烬古战场（辉鳞族与灵豹之民）
        ("tural-hhetsarro", "2163007"), # 美花黑泽恩（崇灵之民）
        ("tural-shetona", "2163009"),   # 帕耶海帕山丘（众阳之民）
        ("tural-tonawawta", "2163010"), # 清风低语的山丘（迎曦之民）
        ("alex-milalla", "2163027"),    # 过去的神子之路（米拉拉族）
    ):
        adv_map = get_adventure_body(adv_id)
        if adv_map:
            people_overviews[pid] = adv_map

    for pid, adv_kw in (("kin-ondos", "鳍人潮池"), ("kin-nights-blessed", "蛇行枝")):
        for title_zh, bmap in adv_body_by_zh_title.items():
            if adv_kw in title_zh:
                people_overviews[pid] = compact_i18n(bmap)
                break

    # 从本机国服与国际服 0a0000 剧本提取客户端无独立幻卡/探索词条的族群五语官方介绍对白
    try:
        import sys as _sys
        if str(Path(__file__).resolve().parent) not in _sys.path:
            _sys.path.insert(0, str(Path(__file__).resolve().parent))
        from importlib.machinery import SourceFileLoader as _Loader
        _ela = _Loader("_ela_paths", str(Path(__file__).resolve().parent / "extract-local-assets.py")).load_module()
        from quest_lore_matcher import FastExdSqPack
        _cn_sq, _gl_sq, _, _ = _ela.discover_paths(repo_root)
        _cn_exd = FastExdSqPack(_cn_sq)
        _gl_exd = FastExdSqPack(_gl_sq) if _gl_sq else None
        try:
            def get_quest_line_i18n(qcode: str, line_keys: tuple[str, ...]) -> dict[str, str]:
                out_q: dict[str, str] = {}
                chs_lines = {k: v for k, v, _ in _cn_exd.read_quest_lines(qcode, "chs")}
                zh_parts = [chs_lines[lk] for lk in line_keys if lk in chs_lines and chs_lines[lk]]
                if zh_parts:
                    out_q["zh-CN"] = "\n".join(zh_parts)
                if _gl_exd is not None:
                    for loc, sfx in (("ja", "ja"), ("en", "en"), ("de", "de"), ("fr", "fr")):
                        lmap = {k: v for k, v, _ in _gl_exd.read_quest_lines(qcode, sfx)}
                        parts = [lmap[lk] for lk in line_keys if lk in lmap and lmap[lk]]
                        if parts:
                            out_q[loc] = "\n".join(parts)
                return compact_i18n(out_q)

            for pid, qcode, lkeys in (
                ("first-hume", "LucKza203_03377", ("TEXT_LUCKZA203_03377_JAMIAL_000_076",)),
                ("first-mystel", "LucKmd108_03613", ("TEXT_LUCKMD108_03613_JERYK_000_108",)),
                ("first-galdjent", "LucKzc016_03399", ("TEXT_LUCKZC016_03399_BOOKA03399_000_011",)),
                ("first-drahn", "LucKzc016_03399", ("TEXT_LUCKZC016_03399_BOOKA03399_000_011", "TEXT_LUCKZC016_03399_BOOKA03399_000_012")),
                ("kin-zun", "LucKma102_03280", ("TEXT_LUCKMA102_03280_BRAGI_000_113",)),
                ("alex-hyune", "KinGme103_04934", ("TEXT_KINGME103_04934_SPHENE_000_122",)),
                ("alex-eldite", "KinGme103_04934", ("TEXT_KINGME103_04934_SPHENE_000_122",)),
            ):
                qmap = get_quest_line_i18n(qcode, lkeys)
                if qmap:
                    people_overviews[pid] = qmap

            # 五大冒险者住宅区、无名岛与狼狱停船场的五语客户端开放任务解说原文
            for znid_q, qcode, lkeys in (
                ("zone-s1h1-01", "SubCts805_01214", ("TEXT_SUBCTS805_01214_ROEGANLONA_000_012", "TEXT_SUBCTS805_01214_ROEGANLONA_000_020")),
                ("zone-f1h1-01", "SubCts803_01212", ("TEXT_SUBCTS803_01212_EMBLYN_000_011", "TEXT_SUBCTS803_01212_EMBLYN_000_012")),
                ("zone-w1h1-01", "SubCts804_01213", ("TEXT_SUBCTS804_01213_MOMORAJI_000_012", "TEXT_SUBCTS804_01213_MOMORAJI_000_020")),
                ("zone-r1h1-01", "AktKyr103_04172", ("TEXT_AKTKYR103_04172_GONDELIMBAUD_000_003", "TEXT_AKTKYR103_04172_CARETAKER04172_000_030", "TEXT_AKTKYR103_04172_CARETAKER04172_000_031")),
                ("zone-e1h1-01", "StmBdy101_02631", ("TEXT_STMBDY101_02631_MAN02631_000_012", "TEXT_STMBDY101_02631_MAN02631_000_013")),
                ("unnamed-island", "AktKua101_04643", ("TEXT_AKTKUA101_04643_TATARU_000_071", "TEXT_AKTKUA101_04643_TATARU_000_072")),
                ("zone-s1p1", "ComAll001_02283", ("TEXT_COMALL001_02283_SEQ_01", "TEXT_COMALL001_02283_ALYS_000_002")),
            ):
                z_qmap = get_quest_line_i18n(qcode, lkeys)
                if z_qmap:
                    add_node_overview(znid_q, z_qmap, max_paras=1)
        finally:
            _cn_exd.close()
            if _gl_exd is not None:
                _gl_exd.close()
    except Exception as exc:
        print(f"[warn] 0a0000 people overview extraction skipped: {exc}")

    # 5. 融合本地种子 eorzea-atlas-ready.jsonl（客户端主键升级为五语原文，设定集/官网条目打乱重组）
    if seed_jsonl.is_file():
        ready_rows = [
            json.loads(line)
            for line in seed_jsonl.read_text(encoding="utf-8-sig").splitlines()
            if line.strip()
        ]

        people_name_map: dict[str, str] = {}
        for p in peoples:
            full_zh = p["names"]["zh-CN"]
            people_name_map[full_zh] = p["id"]
            for sep in (" | ", " · "):
                if sep in full_zh:
                    people_name_map[full_zh.split(sep)[-1]] = p["id"]

        SEED_TERM_FIXES = (
            ("太守府", "总督府"),
            ("太守", "总督"),
            ("砂蝎众", "沙蝎众"),
            ("阿拉戈", "亚拉戈"),
            ("艾欧泽亚全图", "艾欧泽亚全景图"),
            ("贵族院", "上议院"),
            ("平民院", "下议院"),
        )
        for r in ready_rows:
            rid = r["id"]
            sec = r["section"]
            nz = r["name_zh"]
            ref = r.get("reference") or ""
            raw_sum = r.get("summary_zh") or ""
            for wrong_term, right_term in SEED_TERM_FIXES:
                nz = nz.replace(wrong_term, right_term)
                raw_sum = raw_sum.replace(wrong_term, right_term)

            if rid.startswith("v-") and re.search(r"Adventure\s+\d+", ref):
                continue

            shuf_sum = restructure_non_client_prose(rid, raw_sum)

            if sec == "人群":
                pid = (
                    people_name_map.get(nz)
                    or people_name_map.get(nz.rstrip("人"))
                    or people_name_map.get(f"{nz}族")
                )
                if pid and pid not in people_overviews:
                    people_overviews[pid] = {"zh-CN": shuf_sum}

            target_nids: list[str] = []
            if nz in CITY_AND_REGION_ALIASES:
                target_nids = list(CITY_AND_REGION_ALIASES[nz])
            elif nz in zh_to_node_ids:
                target_nids = list(zh_to_node_ids[nz])
            else:
                rpath = r.get("region_path") or []
                for seg in reversed(rpath):
                    if seg in CITY_AND_REGION_ALIASES:
                        target_nids = list(CITY_AND_REGION_ALIASES[seg])
                        break
                    if seg in zh_to_node_ids:
                        target_nids = list(zh_to_node_ids[seg])
                        break

            if not target_nids:
                continue

            is_self_overview = (
                sec == "地理"
                and (
                    nz in CITY_AND_REGION_ALIASES
                    or any(node_by_id[tn]["names"]["zh-CN"] == nz for tn in target_nids if tn in node_by_id)
                )
            )
            if is_self_overview:
                for tn in target_nids:
                    add_node_overview(tn, {"zh-CN": shuf_sum}, max_paras=2)
                continue

            m_fish = re.search(r"FishParameter\s+(\d+)", ref)
            if m_fish:
                f_names, f_bodies = get_fish_entry(m_fish.group(1))
                if f_bodies:
                    for tn in target_nids:
                        add_node_item(
                            tn,
                            {
                                "id": f"fish-{m_fish.group(1)}",
                                "kind": "fish",
                                "names": compact_i18n(f_names) or {"zh-CN": nz},
                                "body": compact_i18n(f_bodies),
                            },
                        )
                    continue

            names_obj = compact_i18n(
                {
                    "zh-CN": nz,
                    "en": (r.get("name_en") or "").strip(),
                    "ja": (r.get("name_ja") or "").strip(),
                }
            )
            kind = "fish" if r.get("topic") == "鱼类与民俗" else "codex"
            for tn in target_nids:
                add_node_item(
                    tn,
                    {
                        "id": f"lore-{rid}",
                        "kind": kind,
                        "names": names_obj,
                        "body": {"zh-CN": shuf_sum},
                    },
                )

    if "dalmasca" not in node_overviews:
        _, cfc_550 = get_cfc_entry("550")
        if cfc_550:
            add_node_overview("dalmasca", cfc_550, max_paras=1)

    # 6. 设定已提及但尚未开放独立地图地区的风土沿革概述（全部专有名词与地理方位严格校对国服客户端 chs 表与灰机 Wiki，经 restructure_non_client_prose 分句重组写入）
    UNIMPLEMENTED_REGION_LORE_SEEDS: dict[str, list[str]] = {
        "nagxia": [
            "纳夏位于奥萨德次大陆东南部，北接延夏与多玛，西南毗邻达尔马斯卡，东濒红玉海与无二江入海口。湿热的季风带来充沛降水，境内密林与河网交错，盛产丝绸、香木、茶叶与药材。",
            "此地自古由诸多自治村落与部族散居共处，既有自多玛迁居西南得勒村一带的敖龙族与东方系人族，也有世代隐居东北部渀莱村密林中的少数民族鲁加族；加雷马帝国吞并后当地抵抗组织曾长期坚持丛林游击抗争。",
        ],
        "the-burn": [
            "终末焦土坐落于奥萨德次大陆西端与伊尔萨巴德大陆交界处，东北望太阳神草原与月神沙漠，南隔斯卡提山脉与达尔马斯卡相接。昔日此地也曾有水脉滋养，却因古代接连不断的请神及亚拉戈帝国浮空大陆升空耗尽地脉以太而彻底荒漠化，化作寸草不生的灰白荒原，仅有沙虫等凶暴魔物争夺残余以太。",
        ],
        "nhaama-desert": [
            "月神沙漠延展于奥萨德次大陆太阳神草原南侧，北接月神沙漠北端与广袤草原，西南毗邻地脉枯竭的终末焦土。昼夜温差悬殊、风沙酷烈的干旱荒漠以敖龙族创世神话中的“暮晖之母”月神娜玛命名。",
            "包括朵塔儿部在内的部分暮晖之民部族在沙漠绿洲与边缘地带逐水而居，依靠耐旱犏牛畜群、岩盐采集与商路贸易维系生计。",
        ],
        "skatay-range": [
            "斯卡提山脉东西横贯奥萨德次大陆中南部，北侧紧邻地脉枯竭的终末焦土，南麓俯瞰达尔马斯卡北境，西端与伊尔萨巴德大陆相连。终年积雪的高山屏风不仅蕴藏丰沛矿石并阻挡了焦土沙尘向南蔓延，山麓深林亦是维埃拉族山林之民世代栖居的故乡所在。",
        ],
        "tail-mountains": [
            "尾山山脉屹立于奥萨德次大陆最北端，南接太阳神草原，北临常年覆盖流冰的盲霜海。高海拔冰峰与幽深峡谷常年积雪不化，融雪汇成滋养草原的河流源头，山脉北侧与山麓间亦有乌拉部等暮晖之民部族放牧犏牛并往来重逢集市交易。",
        ],
        "blindfrost": [
            "盲霜海位于奥萨德次大陆与伊尔萨巴德大陆以北的极北洋面，南望尾山山脉与北方冰原。刺骨寒流令海面终年漂浮着厚重流冰与浓雾，环境险恶严酷，沿岸冻土鲜有大型城邦立足，唯余极北秘宝岛屿与耐寒海兽的航海传说。",
        ],
        "valnain": [
            "瓦尔奈坐落于达尔马斯卡东部绿洲与河谷交汇处，东北紧邻纳夏森林，西南通往黎铎拉纳大瀑布与海岬。城市与王都拉巴纳斯塔并列为旧达尔马斯卡王国的重镇，城中聚居着人族、邦加族、猫魅族与维埃拉族等多元居民。",
            "加雷马帝国第四军团设立达尔马斯卡管区后，瓦尔奈成为保存大量魔导兵器的军事重镇与征兵据点，同时也是达尔马斯卡抵抗组织“莲天之泪”暗中联络东方联盟的交通要冲。",
        ],
        "nalbina": [
            "那尔比纳位于达尔马斯卡东南部沙漠与海岸交界要冲，控扼从东达尔马斯卡通往王都拉巴纳斯塔及黎铎拉纳海峡的陆海咽喉。这里以坚固的城塞要塞与周边繁盛的集市镇闻名，席克族、人族与拉拉菲尔族商旅往来不绝，帝国占领期间曾驻扎第四军团重兵。",
        ],
        "corvos": [
            "科尔沃地区位于伊尔萨巴德大陆南部沿海，隔海峡与萨维奈岛隔海相望，在加雷马族古传中被称为肥沃的“安乐之所”。中央山脉南麓阻挡北方严寒，令此地气候温和、土地丰饶，盛产谷物与果酿。",
            "第三星历亚拉戈帝国曾在此兴建地方都市并将猫魅族迁入充当劳力（其中一支世代留守遗迹并传承“皇血魔眼”），大约八百年前加雷马族先民曾被逐出这片沃土，近代则被崛起的加雷马帝国反向吞并。",
        ],
        "near-east": [
            "近东地区泛指伊尔萨巴德大陆南岸、科尔沃海峡周边及萨维奈岛毗邻的温暖海岸文化圈，西通罗塔诺海与艾欧泽亚远洋航线，东连奥萨德南洋商路。温暖湿润的季风与浅海珊瑚礁孕育了丰饶水产、香料、白珊瑚与萨维奈织物工艺，各国商船在此中转东西方货物。",
        ],
        "werlyt": [
            "维尔利特位于伊尔萨巴德大陆西南端沿海峡湾，西隔基姆利特暗区与基拉巴尼亚的阿拉米格相接，南临罗塔诺海水道。多雾崎岖的丘陵海岸矿藏丰富，扼守加雷马帝国南下艾欧泽亚的陆海门户，长期受帝国第七军团驻军统治并被卷入“神兵”开发计划，帝国崩溃后当地遗民正逐步重建家园。",
        ],
        "landis": [
            "兰蒂斯地处伊尔萨巴德大陆中南部内陆高原与河谷地带，东南毗邻博兹雅与扎杜诺尔高原，以安贝尔格、曼托瓦、蒙法尔科内等历史城邑著称。此地在被加雷马帝国吞并改设为兰蒂斯管区前曾是崇尚武勋与魔法学术的旧兰蒂斯共和国，人族与精灵族聚居其间，巴修·范·伽布拉斯与诺亚·范·伽布拉斯父子及第四军团诸多将领皆出身于此。",
        ],
        "koshu": [
            "红州是远东之国列岛面积最大、人口最稠密的主岛，岛屿中央雪峰耸立，西隔海峡与白银乡及黄金港相望。肥沃的冲积平原与水网盛产粳米、清酒、茶叶及知名的红州黑猪，岛上诸藩林立；幕府严行锁国令期间，除获特别批准外严禁异国旅人擅入红州腹地。",
        ],
        "bukyo": [
            "武京坐落于远东之国主岛红州的海湾平原，是统御远东列岛的幕府将军府所在地。城郭以重重石垣、护城河与天守阁拱卫，城下町商肆与百工汇聚；不同于唯一对外开放的自由贸易港黄金港，武京严格恪守锁国礼法，偶有行商将艾欧泽亚服饰运入城中亦备受追捧。",
        ],
        "shishu": [
            "紫州是远东之国西南部的大岛，西临波涛汹涌的红玉海，东北隔海望向黄金港，岛上灵峰六根山云雾缭绕。温暖多雨的海洋性气候令全岛竹海樟林繁茂，北部曾出名震天下的刀匠传承，沿岸渔村世代捕捞巨鲨并在方言中称鲨鱼为“鳄鱼”，民间亦流传着众多阴阳道与山岳妖怪传说。",
        ],
        "aerslaent": [
            "埃尔斯兰特坐落于北洋地域极北的惊涛骇浪之中，在古鲁加语中意为“最初之岛”（原初岛），是一座冰川切割出深邃峡湾的巨大岩岛，亦是鲁加族“北洋之民”与“红焰之民”的发源故土。严酷漫长的冬季使岛上耕地稀少，居民崇尚勇武与航海劫掠；第六星历中期一批北洋之民乘“加拉迪翁号”南下威尔布兰德岛，奠定了利姆萨·罗敏萨的基业。",
        ],
        "isle-of-val": [
            "瓦尔岛原位于北洋地域萨雷安本岛以南海域，由萨雷安名门加拉夫·巴尔德西昂开辟为巴尔德西昂委员会总部所在的研究学园岛，岛上汇聚了来自世界各地的以太学者、遗迹调查员与贤人。",
            "第七灵灾后的复兴期里，委员会为封印创世武器蛮神“优雷卡”发动禁忌传送秘术，整座瓦尔岛在观测史上峰值以太波动中自北洋海面彻底消失，化作漂流至东方海域的地脉异常孤岛“禁地优雷卡”。",
        ],
        "xelphatol": [
            "塞尔法特尔盘踞于阿尔迪纳德次大陆东北部、东阿巴拉提亚山脉与黑衣森林及基拉巴尼亚交界的险峻大溪谷地带。狂风呼啸的垂直岩壁与高空索桥构成了天然天险，约五百五十年前被黑衣森林元灵放逐的鸟人族逃亡至此扎根繁衍，并在峡谷峰顶筑起召唤风神迦楼罗的祭坛与伐木工坊。",
        ],
        "paglthan": [
            "帕戈尔赞延展于阿尔迪纳德次大陆南端、萨纳兰以东的辽阔金黄稀树草原与干旱河谷地带。温暖少雨的开阔草场适宜放牧绵羊与乘用巨蜥，世代过着游牧生活的蜥蜴人族在此逐草迁徙，并围绕唯一定居都市佐尔玛刻维系氏族传统；终末使徒袭击事件后，乌尔达哈王室与蜥蜴人族摒弃旧怨开启了定期会商共处的新局面。",
        ],
        "cieldalaes": [
            "谢尔达莱群岛散落于威尔布兰德岛以南的罗塔诺海洋面，包含浓雾弥漫的“魔鬼海域”与破舰岛等一连串岩礁岛屿及海蚀洞。受暖流与幻海流交汇滋养，近海蟹群与洄游鱼类极为丰盛，传说中的大海盗“雾须王”及其雾须一伙昔日曾将破舰岛作为秘密大本营与藏宝地。",
        ],
        "mazlaya": [
            "马兹拉雅岛坐落于阿尔迪纳德次大陆东岸罗斯利特湾以南、翠浪海西侧近海，与威尔布兰德岛同属艾欧泽亚外围岛屿。岛上草场盛产陆行鸟喜食的马兹拉雅野草，周边浅海与洋面则以巨型马兹拉雅枪鱼及可晒制食用的藤皮海参闻名，是近海船只的重要补给地。",
        ],
        "meracydia": [
            "南方大陆美拉西迪亚横亘于原初世界赤道以南的浩瀚大洋彼岸，隔南洋群岛与三大洲遥遥相望。大陆兼具荒漠、巨木雨林与以太结晶山脉，自远古时代起便是七大天龙中的巴哈姆特、提亚马特后裔及多元部族共同栖居的神秘大地。",
            "第三星历末期，复活的亚拉戈帝国始皇帝赞德曾倾魔导大军南征美拉西迪亚；当地龙族与各族在绝境中召唤蛮神巴哈姆特与三斗神殊死抗击，惨烈战火令大片疆土化为焦土，此地至今对外界保持高度戒备与封闭。",
        ],
        "south-sea-isles": [
            "南洋群岛星罗棋布于三大洲以南、美拉西迪亚以北的温暖大洋之中，包括阿罗阿罗岛在内，由众多火山岛、珊瑚礁湖与棕榈林岛屿组成。这里自古是拉拉菲尔族先民的发祥故土，阿罗阿罗岛上亦留有古岛民“被遗忘之民”的祭场遗迹；岛民在观星测海与抗击自然灾害中发展出算术与木像使魔传统，成为后世秘术的源流之一。",
        ],
        "yyasulani": [
            "亚斯拉尼荒野位于萨卡图拉尔中部高原，是众阳之民（谢托纳族）等游牧猎人世代驰骋的故土原名。雷光圆顶降临后，荒野北部被裹入圆顶之内并化作亚历山德里亚城郊遗存，东侧残存荒原则保留了废弃的亚斯拉尼站与荒野聚落。",
        ],
        "isle-of-haam": [
            "哈姆岛浮立于旧萨雷安主岛正北方的极寒洋面，全岛被终年不化的冰雪、水晶矿脉与以太间歇泉覆盖。岛屿深处的涌水秘境与地下冰窟蕴藏高浓度环境以太，萨雷安学者长期在此开展地脉能量采集与极地生态观测。",
        ],
        "isle-of-yorn": [
            "约恩岛坐落于萨雷安群岛南端、绯汐海西侧海域，岛上耸立着险峻多雾的约恩山。独特的孤岛寒温带环境孕育了与大陆迥异的动植物群落，常作为萨雷安魔法大学博物学与魔物生态研究的实地考察地。",
        ],
        "abalathias-spine": [
            "阿巴拉提亚山脉东西横贯阿尔迪纳德次大陆北境，号称艾欧泽亚的大地屋脊。连绵雪峰阻隔了北洋寒风，融雪向南孕育出库尔札斯河、威罗迪纳河与哈希瓦河等各大水系源头，山巅之上则漂浮着受风属性以太托举的阿巴拉提亚云海群岛。",
        ],
        "oghomoro": [
            "奥·哥摩罗火山占据威尔布兰德岛北半部，是一座至今岩浆活动剧烈的巨型活火山。火山腹地纵横交错的矿坑与熔岩洞窟是地灵族世代聚居并供奉土神泰坦的核心领地，火山地热亦造就了拉诺西亚高地与外地的天然温泉水脉。",
        ],
        "vylbrand": [
            "威尔布兰德岛漂浮于阿尔迪纳德次大陆西侧外海，东隔梅尔托尔海峡与大陆相望，西临苍茫洋，南濒罗塔诺海。全岛以北部活火山奥·哥摩罗山与南部拉诺西亚丘陵台地构成，海洋城邦利姆萨·罗敏萨便筑城于岛屿南端的天然良港与岩礁之上。",
        ],
        "yafaem-saltmoor": [
            "亚菲姆湿地位于摩杜纳西北侧、梅尔托尔海峡北口沿岸的低洼盐沼地带。第五星历时期凭借黑魔法称霸一时的魔法都市玛哈曾建都于此，第六灵灾大洪水过后古都沉入泥沼深处，唯余禁忌城邦玛哈的断壁残垣隐没于迷雾之中。",
        ],
        "carteneau-flats": [
            "加尔提诺平原横卧于摩杜纳西南与北萨纳兰交界地带，是一片地脉以太富集的辽阔台地。第六星历 1572 年艾欧泽亚同盟军与加雷马帝国第七军团在此决战时，卫月达拉加布于平原上空崩解引发第七灵灾，地下深处亦埋藏着亚拉戈帝国封印欧米茄的古代遗迹群。",
        ],
        "isle-of-uznair": [
            "乌兹奈岛位于萨维奈岛正南方的近海航道旁。昔日萨维奈巨富乌兹奈家族曾耗费巨资在岛屿地下开凿纵横交错的运河宝物库与秘宝祭殿，以机关魔偶守护历代敛聚的金银奇珍，吸引无数寻宝猎人扬帆探访。",
        ],
        "onsal-hakair": [
            "昂萨哈凯尔坐落于太阳神草原西缘与无二江上游沿岸，在敖龙族古语中意为“无瑕之地”。这片水草丰美而久无定居部族独占的河谷草场，近代由埃因哈特氏族与当地部族缔结契约，辟作三大国防联军切磋战术的演习之地。",
        ],
        "daitenzan": [
            "大天山巍然耸立于远东之国主岛红州中央，山巅终年白雪皑皑，是远东列岛海拔最高的灵峰。当地民间自古将大天山奉作神灵与瑞兽栖息的圣岳，山麓云海与清泉亦常入远东诗画与锻冶传说。",
        ],
        "starshower-sea": [
            "星尘海是被萨卡图拉尔南岸与尤卡图拉尔北部海峡半环抱的开阔海湾，西扼王都图莱尤拉的海上门户，东接苍茫洋远航航路。晴朗夜空下繁星与流星倒映于平静海面，因而得名。",
        ],
        "bloodbrine-sea": [
            "绯汐海位于阿尔迪纳德次大陆北岸与萨雷安群岛之间，是北洋寒流与近岸水系交汇的寒冷海域。冰冷海水中栖息着虎纹鳕、比目鱼等丰富冷水鱼群，既是往来旧萨雷安的必经航道，也是远洋海钓“幻海流”北方航线的重要渔场。",
        ],
        "indigo-deep": [
            "苍茫洋横亘于威尔布兰德岛以西、三大洲与图拉尔大陆之间的浩瀚外洋。深邃大洋中洄游着青铃鲑与成群刀鳍鱼，南部深海海沟亦是部队潜水艇远洋勘探与沉船调查的深水航区。",
        ],
        "merlthor-strait": [
            "梅尔托尔海峡南北纵贯威尔布兰德岛与阿尔迪纳德大陆西岸之间，北通绯汐海，南接罗塔诺海。受两岸潮汐挤压影响，海峡内洋流湍急、饵料富集，自古是利姆萨·罗敏萨内海航运的咽喉与远洋海钓南北两大黄金渔场。",
        ],
        "rhotano-sea": [
            "罗塔诺海延展于威尔布兰德岛与西萨纳兰以南的温暖外海，海中散落着谢尔达莱群岛。浅海珊瑚礁盛产被誉为“罗海蓝”的珍贵蓝珊瑚与折刀贝，既是东西方远洋商船进出海都的主航道，也曾是黑涡团与帝国舰队激战的古海战场。",
        ],
        "rothlyt-sound": [
            "罗斯利特湾深入黑衣森林、萨纳兰与基拉巴尼亚三地交界处，威罗迪纳河与宇格拉姆河等内陆水系在此汇入外海。半封闭海湾风浪平缓、营养盐丰沛，以鲜美的罗斯利特牡蛎与肥厚海藻著称，也是远洋海钓东方航线的终点渔场。",
        ],
        "sea-of-ash": [
            "灰海位于萨纳兰东南外海，东接溺没海，北连达宇兹湾与帕戈尔赞沿岸。海底横亘着深邃的火葬炉海沟与佐佐纳恩岛，散落着多艘古代航船残骸，是部队潜水艇深海探索的重要海区。",
        ],
        "sea-of-jade": [
            "翠浪海位于基拉巴尼亚东南外海至近东航线之间，西接罗斯利特湾，南邻溺没海。温暖洋流令海域浮游生物极度繁盛，小海虾与成群海水鱼在此繁衍，黑鳗亦在翠浪海成熟后溯威罗迪纳河与哈希瓦河洄游内陆。",
        ],
        "drowning-sea": [
            "溺没海盘踞于翠浪海以南、灰海以东的远海深水区，因暗流凶险、沉船无数而得名。海底深处坐落着利米拉拉海沟、石人岛与石造寺院遗迹，是艾欧泽亚部队潜水艇最早开辟的深海勘探海域。",
        ],
        "silvertear-lake": [
            "银泪湖坐落于阿尔迪纳德中央低地摩杜纳腹地，是一片蕴藏浩瀚原初魔力源泉的内陆圣湖。第六星历 1562 年加雷马帝国旗舰阿格里俄斯号入侵至此，与率群龙迎击的银泪湖守护神“尘世幻龙”同归于尽并坠入湖心，化作今日耸立湖上的密约之塔。",
        ],
        "coerthas-river": [
            "库尔札斯河发源于阿巴拉提亚山脉冰川，自库尔札斯高地向东南流经黑衣森林北部水网。清冽寒冷的河水中栖息着长寿樱鳟“圣人标”，伊修加德古传龙骑士圣达奈芬曾常在河畔以游鱼磨砺投枪技艺。",
        ],
        "velodyna-river": [
            "威罗迪纳河发源于东阿巴拉提亚山脉，自基拉巴尼亚高地奔流而下注入罗斯利特湾。大河构成黑衣森林与阿拉米格之间的天然界河，横跨河面的威罗迪纳大桥自古便是兵家必争的陆路锁钥。",
        ],
        "yugram-river": [
            "宇格拉姆河蜿蜒流经东萨纳兰与帕戈尔赞交界河谷并向东汇入海湾，是干旱的萨纳兰东部至关重要的淡水水源，沿岸分布着河畔聚落与渡口。",
        ],
        "soot-creek": [
            "污流纵贯中萨纳兰与西萨纳兰干旱峡谷，受沿岸矿山采掘与砂砾冲刷影响河水常带灰褐泥沙，但仍是沙漠旅人与野生动物赖以生存的溪流水脉。",
        ],
        "hathoeva-river": [
            "哈希瓦河水系横贯黑衣森林南部林区，分上、中、下游与东支流滋养林间湿地后汇入近海，是黑鳗等洄游鱼类往返翠浪海与森林内陆的水道。",
        ],
        "the-bounty": [
            "丰饶海环绕伊尔萨巴德南端近东海岸与萨维奈岛四周，温暖洋流孕育了富饶渔场与白珊瑚礁。东西方商船经此进出拉札罕港，使其成为连接艾欧泽亚与远东海上丝路的贸易黄金海。",
        ],
        "sirensong-sea": [
            "妖歌海位于近东萨维奈岛西南外海至南洋航路之间，终年浓雾笼罩、暗礁与磁场异常频发，是连接艾欧泽亚与远东之国远洋航线上的著名险关。海中漂浮着历代遇难船只聚成的幽灵船墓场，流传着塞壬以歌声诱惑水手触礁的古老海难传说。",
        ],
        "one-river": [
            "无二江发源于奥萨德北方群山，自西北向东南浩荡纵贯太阳神草原边缘与延夏平原，最终注入东洲近海。丰沛江水不仅哺育了多玛两岸肥沃的稻作农田与无二江渔场，也是连通奥萨德内陆与外海的水运大动脉。",
        ],
        "rasen-kaikyo": [
            "螺旋海峡位于远东之国紫州与主岛红州之间（西接红玉海，海峡中浮有国境小岛“境岛”），因复杂海流与潮汐交汇形成旋转涡流而得名，扼守从黄金港乘船通往红州幕府都城武京的内海水路。",
        ],
        "glass-ocean": [
            "琉璃洋延展于远东之国列岛东南外海的浩瀚洋面，无风时海面澄澈如琉璃明镜，季风期则波涛万顷，是远东船只远航南洋的辽阔外洋。",
        ],
    }
    for l_nid, raw_paras in UNIMPLEMENTED_REGION_LORE_SEEDS.items():
        for p_idx, raw_p in enumerate(raw_paras):
            shuf_p = restructure_non_client_prose(f"unimpl-{l_nid}-{p_idx}", raw_p)
            add_node_overview(l_nid, {"zh-CN": shuf_p}, max_paras=2)

    # 6.2. 接入《艾欧泽亚百科全书 I/II/III》离线考据并打散重组的地区/海系、聚落地标与族群补充种子
    import sys as _ee_sys
    if str(Path(__file__).resolve().parent) not in _ee_sys.path:
        _ee_sys.path.insert(0, str(Path(__file__).resolve().parent))
    from encyclopaedia_lore_seeds import (
        ENCYCLOPAEDIA_LOCALITY_SEEDS,
        ENCYCLOPAEDIA_MAIN_NODE_SEEDS,
        ENCYCLOPAEDIA_PEOPLE_SEEDS,
    )

    for ee_nid, ee_paras in ENCYCLOPAEDIA_MAIN_NODE_SEEDS.items():
        for p_idx, raw_p in enumerate(ee_paras):
            shuf_p = restructure_non_client_prose(f"ee-main-{ee_nid}-{p_idx}", raw_p)
            add_node_overview(ee_nid, {"zh-CN": shuf_p}, max_paras=2)

    for ee_loc_id, raw_loc_p in ENCYCLOPAEDIA_LOCALITY_SEEDS.items():
        if ee_loc_id not in node_overviews:
            shuf_loc_p = restructure_non_client_prose(f"ee-loc-{ee_loc_id}", raw_loc_p)
            add_node_overview(ee_loc_id, {"zh-CN": shuf_loc_p}, max_paras=1)

    for ee_pid, raw_peo_p in ENCYCLOPAEDIA_PEOPLE_SEEDS.items():
        shuf_peo_p = restructure_non_client_prose(f"ee-peo-{ee_pid}", raw_peo_p)
        existing_peo = people_overviews.get(ee_pid)
        if existing_peo and len(existing_peo) > 1:
            # 保留客户端原有的 ja/en/de/fr 多语原文，仅将中文升级为更完整的文化与命名传统概述
            merged_peo = dict(existing_peo)
            merged_peo["zh-CN"] = shuf_peo_p
            people_overviews[ee_pid] = merged_peo
        else:
            people_overviews[ee_pid] = {"zh-CN": shuf_peo_p}

    if "south-sea-isles" in node_overviews:
        for para in node_overviews["south-sea-isles"]:
            add_node_overview("three-continents-south-sea", para, max_paras=2)

    # 6.3. 「三大洲」仅保留为可展开阅读的风物档案词条（不设地图可交互锚点），挂载于原初世界与东半球三大洲节点
    three_cont_body_zh = restructure_non_client_prose(
        "codex-three-continents",
        "原初世界东半球彼此毗邻的三大陆总称：西侧为城邦林立、以太丰沛的阿尔迪纳德次大陆（与外围岛屿合称艾欧泽亚），北侧及中央为山脉横亘、魔导工业兴起的伊尔萨巴德大陆，东侧为草原、大河与密林交织的奥萨德次大陆。三块大陆隔翠浪海、丰饶海与盲霜海相望，自古在迁徙、通商与战火中交融共生。",
    )
    three_cont_item = {
        "id": "codex-three-continents",
        "kind": "codex",
        "names": {
            "zh-CN": "三大洲",
            "en": "The Three Great Continents",
            "ja": "三大州",
            "de": "Die Drei Großen Kontinente",
            "fr": "Les Trois Grands Continents",
        },
        "body": {"zh-CN": three_cont_body_zh},
    }
    items_by_id["codex-three-continents"] = three_cont_item
    for tc_target in ("hydaelyn", "aldenard", "ilsabard", "othard"):
        if tc_target in node_by_id:
            cur_ids = node_item_ids.setdefault(tc_target, [])
            if "codex-three-continents" in cur_ids:
                cur_ids.remove("codex-three-continents")
            cur_ids.insert(0, "codex-three-continents")

    # 6.4. 全量 2.0–7.0 迷宫、8人/24人大型团队副本、深层与多变迷宫入口绑定五语客户端 ContentFinderConditionTransient 官方副本档案
    cfc_hdr_all = headers_cache["ContentFinderCondition"]
    cfc_ct_col = cfc_hdr_all.index("ContentType") if "ContentType" in cfc_hdr_all else 5
    cfc_pvp_col = cfc_hdr_all.index("PvP") if "PvP" in cfc_hdr_all else 6
    cfc_name_col = cfc_hdr_all.index("Name") if "Name" in cfc_hdr_all else 2
    SKIP_CFC_DIFF_TAGS = (
        "零式", "绝境战", "幻巧战", "歼殛战", "诗魂战",
        "上位狩猎战", "悲惶歼灭战", "假想作战", "活动挑战",
    )
    narrative_cfcs: list[tuple[str, str]] = []
    for cid_k in sorted(
        sheets_cache["ContentFinderCondition"]["zh-CN"].keys(),
        key=lambda x: int(x) if x.isdigit() else 999999,
    ):
        if not cid_k.isdigit():
            continue
        crow_zh = sheets_cache["ContentFinderCondition"]["zh-CN"][cid_k]
        trow_zh = sheets_cache["ContentFinderConditionTransient"]["zh-CN"].get(cid_k)
        if not trow_zh or len(trow_zh) <= 1 or len(crow_zh) <= max(cfc_ct_col, cfc_name_col):
            continue
        if crow_zh[cfc_ct_col] not in ("2", "4", "5", "21", "26", "29", "30"):
            continue
        if len(crow_zh) > cfc_pvp_col and crow_zh[cfc_pvp_col] == "True":
            continue
        nm_zh = clean_ff14_text(crow_zh[cfc_name_col])
        tr_zh = clean_ff14_text(trow_zh[1])
        if not nm_zh or len(tr_zh) < 25:
            continue
        if any(tag in nm_zh for tag in SKIP_CFC_DIFF_TAGS):
            continue
        narrative_cfcs.append((cid_k, nm_zh))

    EXPLICIT_NODE_CFC_KEYWORDS: dict[str, list[str]] = {
        "yafaem-saltmoor": ["禁忌城邦玛哈"],
        "the-empty": ["伊甸希望乐园 觉醒之章1", "伊甸希望乐园 共鸣之章1", "伊甸希望乐园 再生之章1", "伊甸希望乐园 再生之章4"],
        "south-sea-isles": ["多变迷宫阿罗阿罗岛", "异闻阿罗阿罗岛"],
        "loc-outer-la-noscea-236": ["神灵圣域放浪神古神殿", "武装圣域放浪神古神殿"],
        "loc-zone-d2f1-2007": ["天山绝顶索姆阿尔灵峰"],
        "loc-lakeland-3050": ["杀戮乡园霍尔敏斯特", "遇袭集落水滩村"],
        "loc-zone-a2f1-2181": ["魔航船虚无方舟", "禁忌城邦玛哈", "影之国"],
        "loc-zone-a2f1-1803": ["魔航船虚无方舟", "禁忌城邦玛哈", "影之国"],
        "loc-zone-w1f5-329": ["巴哈姆特大迷宫 邂逅之章1", "巴哈姆特大迷宫 邂逅之章5", "巴哈姆特大迷宫 入侵之章4", "巴哈姆特大迷宫 真源之章4"],
        "loc-zone-d2f2-2070": ["亚历山大机神城 启动之章1", "亚历山大机神城 律动之章4", "亚历山大机神城 天动之章4"],
        "loc-kholusia-3492": ["复制工厂废墟", "人偶军事基地", "希望之炮台：“塔”"],
        "loc-zone-y6f3-5138": ["朱诺：第一巡行", "桑多利亚：第二巡行", "温达斯：第三巡行"],
        "loc-zone-f1f4-144": ["死者宫殿"],
        "loc-zone-f1f3-114": ["死者宫殿"],
        "loc-ruby-sea-2775": ["天之御柱"],
        "loc-zone-l1f1-01-416": ["正统优雷卡", "水晶塔 古代人迷宫"],
        "loc-zone-f1f2-112": ["辉煌神域阿格莱亚", "喜悦神域欧芙洛绪涅", "荣华神域塔利亚"],
        "loc-zone-w1f2-291": ["多变迷宫希拉狄哈水道", "异闻希拉狄哈水道"],
        "loc-zone-n5f1-3759": ["创造环境极北造物院", "万魔殿 边境之狱1", "万魔殿 炼净之狱1", "万魔殿 荒天之狱1"],
        "zone-g3f1": ["欧米茄时空狭缝 德尔塔幻境1", "欧米茄时空狭缝 西格玛幻境1", "欧米茄时空狭缝 阿尔法幻境4"],
        "zone-x6t1": ["阿卡狄亚登天斗技场 轻量级1", "阿卡狄亚登天斗技场 中量级1", "阿卡狄亚登天斗技场 重量级1"],
    }

    def attach_cfc_ids_to_node(target_nid: str, matched_cids: list[str], fill_overview: bool) -> None:
        seen_zh_bodies: set[str] = set()
        first_five_lang_body: dict[str, str] | None = None
        for cid_m in matched_cids:
            c_names, c_bodies = get_cfc_entry(cid_m)
            if not c_names or not c_bodies:
                continue
            zh_b = c_bodies.get("zh-CN", "")
            if zh_b in seen_zh_bodies:
                continue
            seen_zh_bodies.add(zh_b)
            if first_five_lang_body is None:
                first_five_lang_body = c_bodies
            add_node_item(
                target_nid,
                {
                    "id": f"cfc-{cid_m}",
                    "kind": "codex",
                    "names": compact_i18n(c_names),
                    "body": compact_i18n(c_bodies),
                },
                limit=36,
            )
        if fill_overview and first_five_lang_body and target_nid not in node_overviews:
            add_node_overview(target_nid, first_five_lang_body, max_paras=1)

    for exp_nid, kw_list in EXPLICIT_NODE_CFC_KEYWORDS.items():
        if exp_nid not in node_by_id:
            continue
        cids_hit = [
            cid_k for cid_k, nm_zh in narrative_cfcs
            if any(kw in nm_zh for kw in kw_list)
        ]
        if cids_hit:
            attach_cfc_ids_to_node(exp_nid, cids_hit, fill_overview=True)

    for nd_entry in nodes:
        if nd_entry.get("markerKind") not in ("dungeon", "raid"):
            continue
        nid_d = nd_entry["id"]
        raw_zh_nm = nd_entry["names"].get("zh-CN", "").replace("\n", " ")
        core_nm = re.sub(r"（.*?）", "", raw_zh_nm).split("[")[0].strip()
        if not core_nm:
            continue
        exact_hits = [cid_k for cid_k, nm_zh in narrative_cfcs if core_nm in nm_zh]
        if not exact_hits and len(core_nm) >= 3:
            exact_hits = [
                cid_k for cid_k, nm_zh in narrative_cfcs
                if core_nm[:3] in nm_zh and core_nm[-2:] in nm_zh
            ]
        if exact_hits:
            attach_cfc_ids_to_node(nid_d, exact_hits, fill_overview=True)

    for n in nodes:
        nid = n["id"]
        if nid in node_overviews:
            continue
        item_ids = node_item_ids.get(nid) or []
        resolved_items = [
            items_by_id[iid]
            for iid in item_ids
            if iid in items_by_id and items_by_id[iid].get("kind") in ("codex", "sightseeing")
        ]
        primary_client = next(
            (it for it in resolved_items if "en" in it.get("body", {}) and "ja" in it.get("body", {})),
            None,
        )
        if primary_client and n["tier"] in ("region", "zone", "continent", "world"):
            add_node_overview(nid, primary_client["body"], max_paras=1)
        elif resolved_items and n["tier"] in ("region", "zone"):
            add_node_overview(nid, resolved_items[0]["body"], max_paras=1)

    # 6.5. 提取六大人文地理补充维度（气候天象、场景曲名、信仰神祇与建制、物产与垂钓/刺鱼水系、理符/FATE 民生轶事、狩猎魔物传闻与产地生灵）
    import sys
    if str(Path(__file__).resolve().parent) not in sys.path:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
    from cultural_geography_extractor import extract_all_cultural_dimensions

    cultural_extra = extract_all_cultural_dimensions(
        repo_root=repo_root,
        wb_csv=wb_csv,
        nodes=nodes,
        node_by_id=node_by_id,
        zone_by_tex=zone_by_tex,
        extra_tex_to_zone=EXTRA_TEX_TO_ZONE,
        localities_by_zone=localities_by_zone,
        city_and_region_aliases=CITY_AND_REGION_ALIASES,
        zh_to_node_ids=zh_to_node_ids,
        sheets_cache=sheets_cache,
        headers_cache=headers_cache,
        clean_ff14_text=clean_ff14_text,
        restructure_non_client_prose=restructure_non_client_prose,
        compact_i18n=compact_i18n,
        add_node_item=add_node_item,
        add_node_overview=add_node_overview,
        get_akatsuki_text=get_akatsuki_text,
        get_vvd_entry=get_vvd_entry,
        get_mkd_entry=get_mkd_entry,
    )
    raw_node_weathers: dict[str, list[dict]] = cultural_extra["nodeWeathers"]
    raw_node_bgm: dict[str, list[dict[str, str]]] = cultural_extra["nodeBgm"]
    raw_polities: dict[str, dict] = cultural_extra["polities"]
    node_polity_ids: dict[str, list[str]] = cultural_extra["nodePolityIds"]

    all_weathers_by_id: dict[str, dict] = {}
    node_weather_ids: dict[str, list[str]] = {}
    for wnid, wlist in raw_node_weathers.items():
        w_ids: list[str] = []
        for wobj in wlist:
            all_weathers_by_id[wobj["id"]] = wobj
            if wobj["id"] not in w_ids:
                w_ids.append(wobj["id"])
        if w_ids:
            node_weather_ids[wnid] = w_ids

    lore_dir.mkdir(parents=True, exist_ok=True)

    def pick_loc(m: dict[str, str] | None, loc: str) -> str:
        if not m:
            return ""
        return m.get(loc) or m.get("zh-CN") or m.get("en") or m.get("ja") or ""

    # 7. 构建星历通史与《第六星历年表》数据及地区双向索引（所有非客户端概述经 restructure_non_client_prose 重组）
    import sys
    if str(Path(__file__).resolve().parent) not in sys.path:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
    from chronology_seed import CHAPTER_LABELS, CHRONOLOGY_SEEDS

    chronology_raw: list[dict] = []
    node_chronology_ids: dict[str, list[str]] = {}
    for idx_ord, (cid, era_grp, chap_key, y_map, t_map, raw_zh, c_nodes) in enumerate(CHRONOLOGY_SEEDS, 1):
        valid_nodes = [nid for nid in c_nodes if nid in node_by_id]
        shuf_body_zh = restructure_non_client_prose(f"chron-{cid}", raw_zh)
        chronology_raw.append(
            {
                "id": cid,
                "order": idx_ord,
                "eraGroup": era_grp,
                "chapterMap": CHAPTER_LABELS.get(chap_key, {"zh-CN": chap_key}),
                "yearMap": y_map,
                "titleMap": t_map,
                "bodyMap": {"zh-CN": shuf_body_zh},
                "nodeIds": valid_nodes,
            }
        )
        for v_nid in valid_nodes:
            arr_c = node_chronology_ids.setdefault(v_nid, [])
            if cid not in arr_c:
                arr_c.append(cid)

    shard_sizes: list[str] = []
    for loc in ("zh-CN", "ja", "en", "de", "fr"):
        loc_items: dict[str, dict] = {}
        for iid, raw_it in items_by_id.items():
            entry: dict = {
                "id": iid,
                "kind": raw_it["kind"],
                "name": pick_loc(raw_it.get("names"), loc),
                "body": pick_loc(raw_it.get("body"), loc),
            }
            lead_txt = pick_loc(raw_it.get("lead"), loc)
            if lead_txt:
                entry["lead"] = lead_txt
            if raw_it.get("zoneId"):
                entry["zoneId"] = raw_it["zoneId"]
                entry["xPct"] = raw_it.get("xPct")
                entry["yPct"] = raw_it.get("yPct")
            loc_items[iid] = entry

        loc_overviews = {
            nid: [pick_loc(p, loc) for p in paras if pick_loc(p, loc)]
            for nid, paras in node_overviews.items()
        }
        loc_peoples = {
            pid: pick_loc(pmap, loc)
            for pid, pmap in people_overviews.items()
            if pick_loc(pmap, loc)
        }
        loc_chronology = [
            {
                "id": ce["id"],
                "order": ce["order"],
                "eraGroup": ce["eraGroup"],
                "chapter": pick_loc(ce["chapterMap"], loc),
                "year": pick_loc(ce["yearMap"], loc),
                "title": pick_loc(ce["titleMap"], loc),
                "body": pick_loc(ce["bodyMap"], loc),
                "nodeIds": ce["nodeIds"],
            }
            for ce in chronology_raw
        ]
        loc_polities = {
            pid: {
                "id": pid,
                "kind": pobj["kind"],
                "icon": pobj["icon"],
                "name": pick_loc(pobj["names"], loc),
                "body": pick_loc(pobj["body"], loc),
            }
            for pid, pobj in raw_polities.items()
            if pick_loc(pobj["names"], loc) and pick_loc(pobj["body"], loc)
        }
        loc_weathers = {
            wid: {
                "id": wid,
                "icon": wobj["icon"],
                "name": pick_loc(wobj["names"], loc),
            }
            for wid, wobj in all_weathers_by_id.items()
            if pick_loc(wobj["names"], loc)
        }
        loc_node_bgm = {
            bnid: [pick_loc(tmap, loc) for tmap in tlist if pick_loc(tmap, loc)]
            for bnid, tlist in raw_node_bgm.items()
            if any(pick_loc(tmap, loc) for tmap in tlist)
        }
        shard_payload = {
            "schemaVersion": 3,
            "locale": loc,
            "items": loc_items,
            "nodeOverviews": loc_overviews,
            "nodeItemIds": node_item_ids,
            "peopleOverviews": loc_peoples,
            "chronology": loc_chronology,
            "nodeChronologyIds": node_chronology_ids,
            "polities": loc_polities,
            "nodePolityIds": node_polity_ids,
            "weathers": loc_weathers,
            "nodeWeatherIds": node_weather_ids,
            "nodeBgm": loc_node_bgm,
        }
        shard_file = lore_dir / f"{loc}.json"
        shard_file.write_text(
            json.dumps(shard_payload, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
            newline="\n",
        )
        shard_sizes.append(f"{loc}={shard_file.stat().st_size / 1024:.1f}KB")

    has_lore_ids = (
        {nid for nid, paras in node_overviews.items() if paras}
        | {nid for nid, ids in node_item_ids.items() if ids}
        | {nid for nid, ids in node_chronology_ids.items() if ids}
        | {nid for nid, ids in node_polity_ids.items() if ids}
        | {nid for nid, ids in node_weather_ids.items() if ids}
        | {nid for nid, tracks in raw_node_bgm.items() if tracks}
    )
    lore_flag_changed = False
    for nd in nodes:
        should_have = nd["id"] in has_lore_ids
        if should_have and not nd.get("hasLore"):
            nd["hasLore"] = True
            lore_flag_changed = True
        elif not should_have and "hasLore" in nd:
            nd.pop("hasLore", None)
            lore_flag_changed = True
    if lore_flag_changed:
        gaz_path.write_text(
            json.dumps(gaz, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )

    non_loc = [n for n in nodes if n["tier"] != "locality"]
    non_loc_cov = sum(1 for n in non_loc if n["id"] in node_overviews)
    loc_cov = sum(1 for n in nodes if n["tier"] == "locality" and (n["id"] in node_overviews or n["id"] in node_item_ids))
    print(f"[done] wrote 5 locale shards -> {lore_dir.relative_to(repo_root)} ({', '.join(shard_sizes)})")
    print(f"  Unique normalized items: {len(items_by_id)} (Adventure 5-lang: {adv_mapped_count})")
    print(f"  Chronology milestones: {len(chronology_raw)} (linked across {len(node_chronology_ids)} map nodes)")
    print(f"  Main nodes (world/continent/region/zone) with overview prose: {non_loc_cov}/{len(non_loc)}")
    print(f"  Locality nodes with prose or sightseeing items: {loc_cov}/{len(nodes) - len(non_loc)}")
    print(f"  Peoples with cultural overview: {len(people_overviews)}/{len(peoples)}")


if __name__ == "__main__":
    main()
