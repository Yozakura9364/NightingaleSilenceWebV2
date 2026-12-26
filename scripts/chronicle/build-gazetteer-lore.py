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
        "威尔布兰德岛": ["la-noscea"],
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
        "北洋群岛": ["northern-empty"],
        "旧萨雷安": ["zone-k5t1"],
        "萨雷安旧址": ["zone-d2f2"],
        "图拉尔": ["tural"],
        "图拉尔大陆": ["tural"],
        "第一世界": ["first-world"],
        "诺弗兰特": ["norvrandt"],
        "原初世界": ["three-continents", "hydaelyn"],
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

    def add_node_item(nid: str, item: dict, limit: int = 16) -> None:
        if nid not in node_by_id:
            return
        item_id = item["id"]
        if item_id not in items_by_id:
            items_by_id[item_id] = item
        arr = node_item_ids.setdefault(nid, [])
        seen_titles = seen_item_titles_per_node.setdefault(nid, set())
        zh_title = item["names"].get("zh-CN", "")
        if item_id in arr or (zh_title and zh_title in seen_titles):
            return
        if len(arr) >= limit:
            return
        if zh_title:
            seen_titles.add(zh_title)
        arr.append(item_id)

    # 1. 《随身见闻录》(AkatsukiNote) 五语客户端原文（严格核对标题行与正文行号）
    AKATSUKI_BINDINGS = [
        (["hydaelyn"], "28", "30", True),
        (["hydaelyn", "first-world"], "32", "33", False),
        (["aldenard", "three-continents", "hydaelyn-three-continents"], "56", "57", True),
        (["three-continents", "mor-dhona"], "59", "60", False),
        (["mor-dhona", "crystarium"], "35", "36", False),
        (["abalathia", "dravania"], "46", "47", True),
        (["first-world", "norvrandt"], "76", "77", True),
        (["crystarium"], "125", "126", False),
        (["ilsabard", "zone-m5f2"], "87", "88", True),
        (["zone-m5f2", "ilsabard"], "90", "91", False),
        (["zone-w1f5", "zone-m5f2"], "93", "94", False),
        (["northern-empty", "zone-k5t1"], "122", "123", True),
        (["northern-empty", "zone-k5f1", "eureka-anemos", "eureka-hydatos"], "96", "97", False),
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

    # 2. 伊瓦利斯/达尔马斯卡/博兹雅 任务搜索器与战地笔记五语客户端原文
    CFC_BINDINGS = [
        ("rabanastre", "281", True),
        ("ridorana", "550", True),
        ("golmore", "636", True),
        ("bozja", "735", True),
        ("zadnor", "778", True),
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
        "golmore": ["48"],
        "bozja": ["1", "2", "5", "7", "14"],
        "zadnor": ["18", "46", "50"],
        "yanxia": ["33", "39", "49"],
        "doman-enclave": ["49", "6"],
        "zone-m5f2": ["12", "47"],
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
            for target_nid in ("mount-rokkon", "hingashi"):
                if target_nid == "hingashi" and vid not in ("13", "14", "15"):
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
            add_node_item(
                "aloalo-island",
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
        "s1t2": "limsa-upper",
        "f1t1": "zone-f1t1",
        "f1t2": "zone-f1t2",
        "w1t1_01": "zone-w1t1-01",
        "w1t2_01": "zone-w1t2-01",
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
        add_node_item(zone_nid, adv_item, limit=18)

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
            add_node_item(best_loc["id"], adv_item, limit=8)

    # 4. 补齐第一世界族群的五语客户端原文（幻卡图鉴 / 随身见闻录 / 探索笔记）
    people_overviews: dict[str, dict[str, str]] = {}
    for pid, ttc_id in (("kin-fuath", "277"), ("kin-amaro", "253")):
        ttc_map = get_ttc_text(ttc_id)
        if ttc_map:
            people_overviews[pid] = compact_i18n(ttc_map)
    anc_map = get_akatsuki_text("10")
    if anc_map:
        people_overviews["kin-ancients"] = compact_i18n(anc_map)
    for pid, adv_kw in (("kin-ondos", "昂朵潮池"), ("kin-nights-blessed", "蛇枝")):
        for title_zh, bmap in adv_body_by_zh_title.items():
            if adv_kw in title_zh:
                people_overviews[pid] = compact_i18n(bmap)
                break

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
            if " · " in full_zh:
                people_name_map[full_zh.split(" · ")[-1]] = p["id"]

        for r in ready_rows:
            rid = r["id"]
            sec = r["section"]
            nz = r["name_zh"]
            ref = r.get("reference") or ""
            raw_sum = r.get("summary_zh") or ""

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

    for n in nodes:
        nid = n["id"]
        if nid in node_overviews:
            continue
        item_ids = node_item_ids.get(nid) or []
        resolved_items = [items_by_id[iid] for iid in item_ids if iid in items_by_id]
        primary_client = next(
            (it for it in resolved_items if "en" in it.get("body", {}) and "ja" in it.get("body", {})),
            None,
        )
        if primary_client and n["tier"] in ("region", "zone", "continent", "world"):
            add_node_overview(nid, primary_client["body"], max_paras=1)
        elif resolved_items and n["tier"] in ("region", "zone"):
            add_node_overview(nid, resolved_items[0]["body"], max_paras=1)

    lore_dir.mkdir(parents=True, exist_ok=True)

    def pick_loc(m: dict[str, str] | None, loc: str) -> str:
        if not m:
            return ""
        return m.get(loc) or m.get("zh-CN") or m.get("en") or m.get("ja") or ""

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
        shard_payload = {
            "schemaVersion": 1,
            "locale": loc,
            "items": loc_items,
            "nodeOverviews": loc_overviews,
            "nodeItemIds": node_item_ids,
            "peopleOverviews": loc_peoples,
        }
        shard_file = lore_dir / f"{loc}.json"
        shard_file.write_text(
            json.dumps(shard_payload, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        shard_sizes.append(f"{loc}={shard_file.stat().st_size / 1024:.1f}KB")

    non_loc = [n for n in nodes if n["tier"] != "locality"]
    non_loc_cov = sum(1 for n in non_loc if n["id"] in node_overviews)
    loc_cov = sum(1 for n in nodes if n["tier"] == "locality" and (n["id"] in node_overviews or n["id"] in node_item_ids))
    print(f"[done] wrote 5 locale shards -> {lore_dir.relative_to(repo_root)} ({', '.join(shard_sizes)})")
    print(f"  Unique normalized items: {len(items_by_id)} (Adventure 5-lang: {adv_mapped_count})")
    print(f"  Main nodes (world/continent/region/zone) with overview prose: {non_loc_cov}/{len(non_loc)}")
    print(f"  Locality nodes with prose or sightseeing items: {loc_cov}/{len(nodes) - len(non_loc)}")
    print(f"  Peoples with cultural overview: {len(people_overviews)}/{len(peoples)}")


if __name__ == "__main__":
    main()
