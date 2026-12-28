#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
「幻想」(#/ffxiv/atlas) 六大人文地理志补充维度五语全量提取器：
1. 气候与天象：TerritoryType -> WeatherRate -> Weather（五语名称 + 原生天气图标 ui/weather-XXXXXX.png）
2. 风土曲目印象：Orchestrion（区域场景1/2 等官方地域/聚落曲名，五语纯文本无音频）
3. 信仰神祇与管辖建制：GuardianDeity 十二神完整五语神话 + 原生圣徽，及各文化圈政体/驻军组织考据
4. 地方物产与水系鱼拓：FishingSpot + FishParameter 垂钓水系、SpearfishingNotebook + SpearfishingItem 304 条刺鱼图鉴、
   GatheringPoint -> Item 风土采集特产与地方料理、MJIItemPouch 无名岛物产、全量 VVD(1..49) & MKD(1..60) 探索手记
5. 民生百态与地方轶事：Leve + LeveClient 理符委托生计短文、Fate 叙事型地方生态/民俗纪事
6. 狩猎魔物与栖息生灵：0a0000..0a0500 exd/custom/* 2.0-7.0 全部狩猎学者 B/A/S 恶名精英五语民间传闻、
   MountTransient + CompanionTransient 产地生灵生态考据
"""

from __future__ import annotations

from collections import Counter
import csv
import re
import struct
import zlib
from pathlib import Path
from typing import Callable

def is_excluded_gathered_produce(
    *,
    item_id: str,
    zh_name: str,
    zh_desc: str,
    search_category: str,
    is_collectable: bool,
    always_collectable: bool,
    excluded_supply_ids: set[str],
    collectables_shop_ids: set[str],
) -> bool:
    """过滤非自然风土物产的玩法系统采集品：伊修加德重建资材、收藏品采集/精选/工具改良素材、老主顾及职能交易素材、非市场任务专用采集物。"""
    if "伊修加德重建" in zh_desc or "重建用的" in zh_name:
        return True
    if item_id in excluded_supply_ids:
        return True
    if always_collectable or (is_collectable and search_category == "0"):
        return True
    if item_id in collectables_shop_ids and (is_collectable or search_category == "0"):
        return True
    if search_category == "0":
        return True
    return False


CLIENT_LANG_MAP = {
    "zh-CN": "chs",
    "ja": "ja",
    "en": "en",
    "de": "de",
    "fr": "fr",
}

GENERIC_PLACE_SKIP = {
    "市场", "广场", "港口", "码头", "神殿", "王宫", "农庄", "牧场", "大桥", "栈桥",
    "灯塔", "矿山", "温泉", "遗迹", "聚落", "村落", "营地", "前哨", "高地", "低地",
    "中点", "北点", "冰点", "正厅", "休息室", "后房", "天际", "入口广场", "圆形广场",
    "以太之光广场", "1", "2", "3", "4", "5", "6", "7", "8",
}

BOILERPLATE_ITEM_PATTERNS = (
    "用于制作",
    "制作材料",
    "炼金术材料",
    "雕金材料",
    "锻铁材料",
    "制革材料",
    "裁衣材料",
    "木工材料",
    "甲胄材料",
    "魔晶石",
    "属性以太结晶化",
    "兑换用",
    "交换用",
    "家具建材",
    "飞空艇部件",
    "潜水艇部件",
)

PRODUCE_CULTURAL_HINTS = (
    "特产", "盛产", "名产", "产自", "原产", "生长在", "栖息", "分布于", "常见于",
    "饮食", "料理", "佳肴", "食用", "烹饪", "风味", "香气", "香甜", "辛辣", "酿造",
    "饮用", "茶", "酒", "汤", "面包", "果实", "药效", "草药", "民间", "传统",
    "居民", "人们", "部族", "渔民", "农夫", "贵族", "宫廷", "祭祀", "仪式", "喜爱",
)


def read_csv_table(path: Path) -> tuple[list[str], dict[str, list[str]]]:
    if not path.is_file():
        return [], {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        _keys = next(reader, [])
        hdr = next(reader, [])
        _types = next(reader, [])
        return hdr, {row[0]: row for row in reader if row}


def load_multilang_sheet(wb_csv: Path, sheet: str, zh_only: bool = False) -> tuple[list[str], dict[str, dict[str, list[str]]]]:
    hdr_out: list[str] = []
    by_loc: dict[str, dict[str, list[str]]] = {}
    for loc, sub in CLIENT_LANG_MAP.items():
        if zh_only and loc != "zh-CN":
            continue
        hdr, rows = read_csv_table(wb_csv / sub / f"{sheet}.csv")
        if loc == "zh-CN":
            hdr_out = hdr
        by_loc[loc] = rows
    return hdr_out, by_loc


def read_custom_exd_lines(
    exd_sq,
    decode_fn: Callable[[bytes, str], tuple[str, bool]],
    script_name: str,
    lang_suffix: str,
) -> list[tuple[str, str]]:
    if exd_sq is None or "_" not in script_name:
        return []
    sub = script_name.split("_")[-1][:3]
    vpath = f"exd/custom/{sub}/{script_name}_0_{lang_suffix}.exd"
    hit = exd_sq.entries.get(exd_sq.hash_vpath(vpath))
    if not hit:
        return []
    dat_p, off = hit
    fp = exd_sq.fps.get(dat_p)
    if fp is None:
        fp = dat_p.open("rb")
        exd_sq.fps[dat_p] = fp
    fp.seek(off)
    hdr_sz, _ftype, raw_sz, _, _, num_blocks = struct.unpack("<IIIIIH", fp.read(22))
    fp.seek(off + 24)
    b_infos = [struct.unpack("<IHH", fp.read(8)) for _ in range(num_blocks)]
    buf = bytearray()
    for boff, _, _ in b_infos:
        fp.seek(off + hdr_sz + boff)
        _bsz, _, csz, usz = struct.unpack("<IIII", fp.read(16))
        if csz < 32000:
            buf.extend(zlib.decompress(fp.read(csz), -15))
        else:
            buf.extend(fp.read(usz))
    exd = bytes(buf[:raw_sz])
    if exd[:4] != b"EXDF":
        return []
    dsz = struct.unpack_from(">I", exd, 8)[0]
    out: list[tuple[str, str]] = []
    for ei in range(dsz // 8):
        _rid, row_off = struct.unpack_from(">II", exd, 0x20 + ei * 8)
        row_len, _ = struct.unpack_from(">IH", exd, row_off)
        fdata = row_off + 6
        sbase = fdata + 8
        rel0, rel1 = struct.unpack_from(">II", exd, fdata)
        limit = row_off + 6 + row_len
        p0, p1 = sbase + rel0, sbase + rel1
        e0 = exd.find(b"\x00", p0, limit)
        e1 = exd.find(b"\x00", p1, limit)
        k = exd[p0 : (e0 if e0 != -1 else limit)].decode("utf-8", errors="replace")
        v, _ = decode_fn(exd[p1 : (e1 if e1 != -1 else limit)], lang_suffix)
        if v:
            out.append((k, v))
    return out


def strip_hunt_option_prefix(text: str, loc: str) -> str:
    s = text.strip()
    if loc == "zh-CN":
        s = re.sub(r"^关于", "", s)
    elif loc == "ja":
        s = re.sub(r"について聞く$", "", s)
        s = re.sub(r"^「|」$", "", s)
    elif loc == "en":
        s = re.sub(r"^(?:Ask about|Inquire about)\s+", "", s, flags=re.IGNORECASE)
        s = s.rstrip("?.")
    elif loc == "de":
        s = re.sub(r"^Über\s+", "", s, flags=re.IGNORECASE)
        s = re.sub(r"\s+informieren$", "", s, flags=re.IGNORECASE)
    elif loc == "fr":
        s = re.sub(r"^Se renseigner sur\s+", "", s, flags=re.IGNORECASE)
    return s.strip()


def extract_all_cultural_dimensions(
    *,
    repo_root: Path,
    wb_csv: Path,
    nodes: list[dict],
    node_by_id: dict[str, dict],
    zone_by_tex: dict[str, dict],
    extra_tex_to_zone: dict[str, str],
    localities_by_zone: dict[str, list[dict]],
    city_and_region_aliases: dict[str, list[str]],
    zh_to_node_ids: dict[str, list[str]],
    sheets_cache: dict[str, dict[str, dict[str, list[str]]]],
    headers_cache: dict[str, list[str]],
    clean_ff14_text: Callable[[str], str],
    restructure_non_client_prose: Callable[[str, str], str],
    compact_i18n: Callable[[dict[str, str]], dict[str, str]],
    add_node_item: Callable[..., None],
    add_node_overview: Callable[..., None],
    get_akatsuki_text: Callable[[str], dict[str, str]],
    get_vvd_entry: Callable[[str], tuple[dict[str, str], dict[str, str]]],
    get_mkd_entry: Callable[[str], tuple[dict[str, str], dict[str, str]]],
) -> dict:
    """提取六大维度并注入 add_node_item / add_node_overview，同时返回天气、曲目、信仰建制结构。"""
    m_hdr = headers_cache["Map"]
    m_idx = {h: i for i, h in enumerate(m_hdr) if h}
    map_rows = sheets_cache["Map"]["zh-CN"]
    lv_hdr = headers_cache["Level"]
    lv_idx = {h: i for i, h in enumerate(lv_hdr) if h}
    lv_rows = sheets_cache["Level"]["zh-CN"]
    item_hdr = headers_cache["Item"]
    item_name_col = item_hdr.index("Name") if "Name" in item_hdr else 10
    item_desc_col = item_hdr.index("Description") if "Description" in item_hdr else 9
    item_cat_col = item_hdr.index("ItemSearchCategory") if "ItemSearchCategory" in item_hdr else 17
    item_is_coll_col = item_hdr.index("IsCollectable") if "IsCollectable" in item_hdr else 38
    item_alw_coll_col = item_hdr.index("AlwaysCollectable") if "AlwaysCollectable" in item_hdr else 39

    tt_hdr, tt_by_loc = load_multilang_sheet(wb_csv, "TerritoryType", zh_only=True)
    tt_rows = tt_by_loc["zh-CN"]
    tt_idx = {h: i for i, h in enumerate(tt_hdr) if h}

    def map_row_to_zone_id(mrow_id: str) -> str | None:
        mrow = map_rows.get(mrow_id)
        if not mrow or len(mrow) <= m_idx["Id"]:
            return None
        mcode = mrow[m_idx["Id"]]
        if "/" not in mcode:
            return None
        f0, s0 = mcode.split("/", 1)
        tex_id = f0 if s0 == "00" else f"{f0}_{s0}"
        if tex_id in zone_by_tex:
            return zone_by_tex[tex_id]["id"]
        if tex_id in extra_tex_to_zone and extra_tex_to_zone[tex_id] in node_by_id:
            return extra_tex_to_zone[tex_id]
        if f0 in extra_tex_to_zone and extra_tex_to_zone[f0] in node_by_id:
            return extra_tex_to_zone[f0]
        if f0 in zone_by_tex:
            return zone_by_tex[f0]["id"]
        return None

    # 建立 TerritoryType -> zone_node_id 映射（优先主城/野外/住宅区 TerritoryIntendedUse in 0,1,13,47,48,49,60,61）
    tt_use_col = tt_idx.get("TerritoryIntendedUse", 10)
    tt_to_zone: dict[str, str] = {}
    zone_primary_tts: dict[str, list[list[str]]] = {}
    sorted_tts = sorted(
        tt_rows.values(),
        key=lambda r: (
            0
            if (
                len(r) > tt_use_col
                and r[tt_use_col].isdigit()
                and int(r[tt_use_col]) in (0, 1, 13, 41, 44, 47, 48, 60, 61)
            )
            else 1,
            int(r[0]) if r[0].isdigit() else 999999,
        ),
    )
    for tr in sorted_tts:
        if len(tr) <= tt_idx["Map"]:
            continue
        znid = map_row_to_zone_id(tr[tt_idx["Map"]])
        if znid:
            tt_to_zone[tr[0]] = znid
            zone_primary_tts.setdefault(znid, []).append(tr)

    # 建立 PlaceName ID -> locality / zone 索引
    place_id_to_nodes: dict[str, list[str]] = {}
    for nd in nodes:
        if nd.get("jumpNodeId"):
            continue
        nid = nd["id"]
        if nid.startswith("loc-"):
            raw_pid = nid.rsplit("-", 1)[-1]
            if raw_pid.isdigit():
                place_id_to_nodes.setdefault(raw_pid, []).append(nid)
        zh_n = nd["names"].get("zh-CN", "")
        if zh_n:
            # 反查 PlaceName 表
            pass
    for pid, prow in sheets_cache["PlaceName"]["zh-CN"].items():
        if len(prow) > 1 and prow[1]:
            pzh = clean_ff14_text(prow[1])
            if pzh in zh_to_node_ids:
                arr = place_id_to_nodes.setdefault(pid, [])
                for matched_nid in zh_to_node_ids[pzh]:
                    if matched_nid not in arr and not node_by_id[matched_nid].get("jumpNodeId"):
                        arr.append(matched_nid)

    def get_place_i18n(pid: str) -> dict[str, str]:
        if not pid or pid == "0":
            return {}
        out: dict[str, str] = {}
        for loc in CLIENT_LANG_MAP:
            prow = sheets_cache["PlaceName"][loc].get(pid)
            if prow and len(prow) > 1 and prow[1]:
                out[loc] = clean_ff14_text(prow[1])
        return compact_i18n(out)

    def world_xz_to_pct(mrow_id: str, wx: float, wz: float) -> tuple[float, float] | None:
        mrow = map_rows.get(mrow_id)
        if not mrow:
            return None
        sf = float(mrow[m_idx["SizeFactor"]] or "100") / 100.0
        ox = float(mrow[m_idx["Offset{X}"]] or "0")
        oy = float(mrow[m_idx["Offset{Y}"]] or "0")
        xp = round(max(2.0, min(98.0, ((1024.0 + (wx + ox) * sf) / 2048.0) * 100.0)), 2)
        yp = round(max(2.0, min(98.0, ((1024.0 + (wz + oy) * sf) / 2048.0) * 100.0)), 2)
        return xp, yp

    def nearest_locality(zone_id: str, xp: float, yp: float, max_dist: float = 8.5) -> str | None:
        best_id: str | None = None
        best_d = max_dist
        for ln in localities_by_zone.get(zone_id, []):
            pin = ln.get("pin")
            if not pin:
                continue
            d = ((pin["xPct"] - xp) ** 2 + (pin["yPct"] - yp) ** 2) ** 0.5
            if d < best_d:
                best_d = d
                best_id = ln["id"]
        return best_id

    # =========================================================================
    # 1. 气候与天象（WeatherRate + Weather，五语名称 + 原生天气小图标）
    # =========================================================================
    _wr_h, wr_by_loc = load_multilang_sheet(wb_csv, "WeatherRate", zh_only=True)
    wr_rows = wr_by_loc["zh-CN"]
    _w_h, weather_by_loc = load_multilang_sheet(wb_csv, "Weather")

    weather_meta: dict[str, dict] = {}
    for wid, wrow_zh in weather_by_loc["zh-CN"].items():
        if len(wrow_zh) <= 2 or not wrow_zh[1].isdigit() or int(wrow_zh[1]) <= 0 or not wrow_zh[2].strip():
            continue
        ic_num = int(wrow_zh[1])
        names_w: dict[str, str] = {}
        for loc in CLIENT_LANG_MAP:
            wr_l = weather_by_loc[loc].get(wid)
            if wr_l and len(wr_l) > 2 and wr_l[2].strip():
                names_w[loc] = clean_ff14_text(wr_l[2])
        if names_w:
            weather_meta[wid] = {
                "id": f"w-{wid}",
                "icon": f"ui/weather-{ic_num:06d}.png",
                "names": compact_i18n(names_w),
            }

    node_weathers: dict[str, list[dict]] = {}
    wr_col = tt_idx.get("WeatherRate", 13)
    for znid, tr_list in zone_primary_tts.items():
        chosen_wids: list[str] = []
        for tr in tr_list:
            if len(tr) <= wr_col:
                continue
            wr = wr_rows.get(tr[wr_col])
            if not wr:
                continue
            wids: list[str] = []
            seen_zh_w: set[str] = set()
            for ci in range(1, min(17, len(wr)), 2):
                wid = wr[ci]
                rate = wr[ci + 1] if ci + 1 < len(wr) else "0"
                if wid != "0" and rate != "0" and wid in weather_meta:
                    w_zh = weather_meta[wid]["names"].get("zh-CN", "")
                    if w_zh and w_zh not in seen_zh_w:
                        seen_zh_w.add(w_zh)
                        wids.append(wid)
            if wids:
                chosen_wids = wids
                break
        if chosen_wids:
            node_weathers[znid] = [weather_meta[w] for w in chosen_wids]

    # 大区（region）汇总下辖区域的典型气候天象（按出现频次取前 6 种）
    children_by_parent: dict[str, list[str]] = {}
    for nd in nodes:
        if nd.get("parentId") and not nd.get("jumpNodeId"):
            children_by_parent.setdefault(nd["parentId"], []).append(nd["id"])

    for nd in nodes:
        if nd["tier"] == "region" and nd["id"] not in node_weathers:
            counts: Counter[str] = Counter()
            first_meta: dict[str, dict] = {}
            for cid in children_by_parent.get(nd["id"], []):
                for wm in node_weathers.get(cid, []):
                    zh_w = wm["names"].get("zh-CN", wm["id"])
                    counts[zh_w] += 1
                    first_meta.setdefault(zh_w, wm)
            if counts:
                top_ws = [first_meta[k] for k, _ in counts.most_common(6)]
                node_weathers[nd["id"]] = top_ws

    # =========================================================================
    # 2. 风土曲目印象（Orchestrion 区域场景曲 + 探索地区主题曲，五语纯文本无音频）
    # =========================================================================
    _or_h, orch_by_loc = load_multilang_sheet(wb_csv, "Orchestrion")
    _ou_h, ou_by_loc = load_multilang_sheet(wb_csv, "OrchestrionUiparam", zh_only=True)
    ou_rows = ou_by_loc["zh-CN"]

    # 构建地名匹配表（按长度降序，优先精确命中具体聚落或区域）
    bgm_place_keys: list[tuple[str, list[str]]] = []
    seen_bgm_keys: set[str] = set()
    for alias_k, alias_nids in city_and_region_aliases.items():
        if len(alias_k) >= 2 and alias_k not in GENERIC_PLACE_SKIP:
            bgm_place_keys.append((alias_k, list(alias_nids)))
            seen_bgm_keys.add(alias_k)
    for nd in nodes:
        if nd.get("jumpNodeId") or nd["tier"] == "world":
            continue
        zh_n = nd["names"].get("zh-CN", "").strip()
        if len(zh_n) >= 2 and zh_n not in GENERIC_PLACE_SKIP and zh_n not in seen_bgm_keys:
            bgm_place_keys.append((zh_n, [nd["id"]]))
            seen_bgm_keys.add(zh_n)
    bgm_place_keys.sort(key=lambda pair: len(pair[0]), reverse=True)

    node_bgm: dict[str, list[dict[str, str]]] = {}
    for oid, ou_row in sorted(ou_rows.items(), key=lambda kv: int(kv[0]) if kv[0].isdigit() else 999999):
        if len(ou_row) <= 1:
            continue
        cat_id = ou_row[1]
        # 类别 2(区域场景1)、9(区域场景2) 全收；类别 6(其他，含优雷卡/博兹雅/无人岛/金碟) 仅收明确匹配地名的场景曲
        if cat_id not in ("2", "9", "6"):
            continue
        or_zh = orch_by_loc["zh-CN"].get(oid)
        if not or_zh or len(or_zh) <= 2 or not or_zh[1].strip():
            continue
        title_zh = clean_ff14_text(or_zh[1])
        desc_zh = clean_ff14_text(or_zh[2])
        if not title_zh or title_zh == "（无）":
            continue
        if cat_id == "6" and not any(
            kw in desc_zh for kw in ("优雷卡", "博兹雅", "扎杜诺尔", "无名岛", "无人岛", "金碟", "新月岛", "六根山", "阿罗阿罗", "水道")
        ):
            continue

        matched_nids: list[str] = []
        search_hay = f"{desc_zh} {title_zh}"
        if "无人岛" in search_hay or "无名岛" in search_hay:
            matched_nids.append("unnamed-island")
        for pk, pnids in bgm_place_keys:
            if pk in search_hay:
                for mn in pnids:
                    if mn not in matched_nids:
                        matched_nids.append(mn)
                if len(matched_nids) >= 3:
                    break
        if not matched_nids:
            continue

        track_i18n: dict[str, str] = {}
        for loc in CLIENT_LANG_MAP:
            or_l = orch_by_loc[loc].get(oid)
            if or_l and len(or_l) > 1 and or_l[1].strip():
                track_i18n[loc] = clean_ff14_text(or_l[1])
        track_clean = compact_i18n(track_i18n)
        if not track_clean:
            continue

        for mn in matched_nids:
            lst = node_bgm.setdefault(mn, [])
            if len(lst) < 4 and not any(x.get("zh-CN") == track_clean.get("zh-CN") for x in lst):
                lst.append(track_clean)

    # =========================================================================
    # 3. 信仰神祇与管辖建制（GuardianDeity 十二神五语原文 + 各文化圈城邦/政体驻防建制）
    # =========================================================================
    _gd_h, gd_by_loc = load_multilang_sheet(wb_csv, "GuardianDeity")
    _gc_h, gc_by_loc = load_multilang_sheet(wb_csv, "GrandCompany")

    polities_by_id: dict[str, dict] = {}
    node_polity_ids: dict[str, list[str]] = {}

    def register_polity(pid: str, kind: str, icon: str, names_map: dict[str, str], body_map: dict[str, str], target_nodes: list[str]) -> None:
        c_names = compact_i18n(names_map)
        c_body = compact_i18n(body_map)
        if not c_names or not c_body:
            return
        polities_by_id[pid] = {
            "id": pid,
            "kind": kind,
            "icon": icon,
            "names": c_names,
            "body": c_body,
        }
        for tn in target_nodes:
            if tn in node_by_id:
                arr = node_polity_ids.setdefault(tn, [])
                if pid not in arr:
                    arr.append(pid)

    DEITY_TERRITORIES: dict[str, list[str]] = {
        "1": ["coerthas", "zone-r2t1", "zone-r2t2", "zone-r1f1", "zone-r2f1", "zone-r1h1-01", "firmament"],
        "2": ["eastern-la-noscea", "coerthas"],
        "3": ["sharlayan", "zone-k5t1", "zone-k5f1", "zone-d2f2", "isle-of-val"],
        "4": ["limsa-upper", "limsa-lower", "zone-d2f2"],
        "5": ["la-noscea", "limsa-upper", "limsa-lower", "middle-la-noscea", "lower-la-noscea", "western-la-noscea", "zone-s1h1-01"],
        "6": ["abalathia", "upper-la-noscea", "outer-la-noscea", "zone-a2f1"],
        "7": ["zone-w1t1-01", "limsa-upper"],
        "8": ["gyr-abania", "zone-g3t1", "zone-g3f1", "zone-g3f2", "zone-g3f3"],
        "9": ["thanalan", "zone-w1f4", "sildihn-subterrane"],
        "10": ["thanalan", "zone-w1t1-01", "zone-w1t2-01", "zone-w1f1", "zone-w1f2", "zone-w1f3", "zone-w1h1-01"],
        "11": ["black-shroud", "zone-f1t1", "zone-f1t2", "zone-f1f1", "zone-f1f2", "zone-f1f3", "zone-f1f4", "zone-f1h1-01"],
        "12": ["aldenard", "mor-dhona"],
    }
    for did in [str(i) for i in range(1, 13)]:
        d_names: dict[str, str] = {}
        d_bodies: dict[str, str] = {}
        for loc in CLIENT_LANG_MAP:
            drow = gd_by_loc[loc].get(did)
            if drow and len(drow) > 2 and drow[1].strip():
                d_names[loc] = clean_ff14_text(drow[1])
                d_bodies[loc] = clean_ff14_text(drow[2])
        register_polity(
            f"deity-{int(did):02d}",
            "deity",
            f"ui/deity-{int(did):02d}.png",
            d_names,
            d_bodies,
            DEITY_TERRITORIES.get(did, []),
        )

    def gc_names_of(gc_id: str) -> dict[str, str]:
        out: dict[str, str] = {}
        for loc in CLIENT_LANG_MAP:
            grow = gc_by_loc[loc].get(gc_id)
            if grow and len(grow) > 1 and grow[1].strip():
                out[loc] = clean_ff14_text(grow[1])
        return out

    POLITY_SEEDS: list[tuple[str, dict[str, str], dict[str, str] | str, list[str]]] = [
        (
            "polity-maelstrom",
            gc_names_of("1") or {"zh-CN": "黑涡团", "en": "The Maelstrom", "ja": "黒渦団"},
            "海洋都市利姆萨·罗敏萨统合公认海盗船团与正规海军“梭鱼骑士团”组建的大国防联军，司令部设于上层甲板珊瑚塔后方的黑涡军令部，由提督梅尔维布·布鲁菲斯维因兼任最高统帅，负责防卫罗塔诺海航路与威尔布兰德岛沿岸聚落。",
            ["la-noscea", "limsa-upper", "limsa-lower", "middle-la-noscea", "lower-la-noscea", "eastern-la-noscea", "western-la-noscea", "upper-la-noscea", "outer-la-noscea", "zone-s1p1"],
        ),
        (
            "polity-twin-adder",
            gc_names_of("2") or {"zh-CN": "双蛇党", "en": "The Order of the Twin Adder", "ja": "双蛇党"},
            "森林都市格里达尼亚在第七灵灾前夕复兴的大国防联军，统合神勇队与鬼哭队两大常备武力并吸纳森林冒险者，由嘉恩·艾·神纳领衔幻术三皇执掌，致力于守护黑衣森林水网、元灵秩序与各林区哨所。",
            ["black-shroud", "zone-f1t1", "zone-f1t2", "zone-f1f1", "zone-f1f2", "zone-f1f3", "zone-f1f4"],
        ),
        (
            "polity-immortal-flames",
            gc_names_of("3") or {"zh-CN": "恒辉队", "en": "The Immortal Flames", "ja": "不滅隊"},
            "沙漠商业城邦乌尔达哈依托王室与沙蝎众财力重建的大国防联军，由总帅劳班·阿尔丁奠定军制，协同铜刃团、银胄团与自由佣兵驻防萨纳兰各大矿山、商路驿站与青磷水精炼设施。",
            ["thanalan", "zone-w1t1-01", "zone-w1t2-01", "zone-w1f1", "zone-w1f2", "zone-w1f3", "zone-w1f4", "zone-w1f5"],
        ),
        (
            "polity-ishgard-see",
            {"zh-CN": "伊修加德正教与神殿骑士团", "en": "Ishgardian Orthodox Church & Temple Knights", "ja": "イシュガルド正教・神殿騎士団", "de": "Ishgarder Orthodoxie & Tempelritter", "fr": "Orthodoxie ishgardaise & Chevaliers du Temple"},
            "世代统治库尔札斯高地的教皇厅神权与四大名门贵族体制，在漫长的千年龙诗战争中构筑起严密城防；龙诗战争终结后废除教皇专制，改设由上议院与下议院共治的共和政体并推进天穹街复兴。",
            ["coerthas", "zone-r2t1", "zone-r2t2", "zone-r1f1", "zone-r2f1", "firmament", "diadem"],
        ),
        (
            "polity-sharlayan-forum",
            {"zh-CN": "萨雷安哲学家议会", "en": "The Forum of Sharlayan", "ja": "シャーレアン哲学者議会", "de": "Das Forum von Sharlayan", "fr": "Le Forum de Sharlayan"},
            "由九十九名民选学者与市民代表组成的学术城邦最高合议机构，长期奉行非干涉和平主义与求知至上原则，统筹旧萨雷安内政、萨雷安魔法大学与迷津地下生态储藏设施。",
            ["sharlayan", "zone-k5t1", "zone-k5f1", "zone-d2t1", "zone-d2f2"],
        ),
        (
            "polity-baldesion",
            get_akatsuki_text("96") or {"zh-CN": "巴尔德西昂委员会", "en": "Students of Baldesion", "ja": "バルデシオン委員会"},
            get_akatsuki_text("97") or "由萨雷安名门加拉夫·巴尔德西昂创立的跨国以太学与遗迹调查机构，曾以瓦尔岛为大本营援助世界各地对抗蛮神与灵灾，现以旧萨雷安分馆为据点重建。",
            ["isle-of-val", "eureka-anemos", "eureka-pagos", "eureka-pyros", "eureka-hydatos", "zone-k5t1"],
        ),
        (
            "polity-ala-mhigo",
            {"zh-CN": "阿拉米格解放军与共和政府", "en": "Ala Mhigan Resistance & Republic", "ja": "アラミゴ解放軍・共和派", "de": "Mhigischer Widerstand", "fr": "Résistance mhigoise"},
            "历经末代暴君泰奥德里克苛政与加雷马帝国二十年占领后光复基拉巴尼亚的自治政体，由阿拉米格解放军与各聚落代表共商国政，并在神拳痕、盐湖产业与周边异族间推进战后和解。",
            ["gyr-abania", "zone-g3t1", "zone-g3f1", "zone-g3f2", "zone-g3f3"],
        ),
        (
            "polity-doma",
            {"zh-CN": "多玛国政与多玛飞地", "en": "Principality of Doma", "ja": "ドマ国・ドマ町人地", "de": "Doma", "fr": "Doma"},
            "沿无二江流域兴起的东方农耕与武士古国，脱离加雷马帝国属州统治后由国主利刃飞燕重整百业，以多玛飞地为中心恢复稻作水网、书院教育及与太阳神草原、红玉海的通商。",
            ["othard", "yanxia", "doman-enclave"],
        ),
        (
            "polity-hingashi-bakufu",
            {"zh-CN": "远东幕府与赤诚组", "en": "Hingan Bakufu & Sekiseigumi", "ja": "ひんがしの国幕府・赤誠組", "de": "Hinganisches Bakufu & Sekiseigumi", "fr": "Bakufu de Hingashi & Sekiseigumi"},
            "以红州武京幕府为中枢的远东之国列岛封建政权，长期施行严苛锁国令，仅开放黄金港一处自由贸易港，并派驻武士治安组织“赤诚组”严防异国势力在港内挑起武装冲突。",
            ["hingashi", "kugane", "zone-e1h1-01", "koshu", "bukyo", "shishu", "mount-rokkon"],
        ),
        (
            "polity-steppe-faith",
            {"zh-CN": "太阳神阿吉木与月神娜玛信仰", "en": "Faith of Azim & Nhaama", "ja": "太陽神アジムと月神ナーマの信仰", "de": "Glaube an Azim und Nhaama", "fr": "Culte d'Azim et Nhaama"},
            "太阳神草原与月神沙漠暮晖之民世代尊奉的创世双神传承，敬奉创造“晨曦之父”的太阳神阿吉木与创造“暮晖之母”的月神娜玛，并通过部族大会战“那达慕”决出统领草原诸部的霸者。",
            ["azim-steppe", "nhaama-desert"],
        ),
        (
            "polity-radz-at-han",
            {"zh-CN": "拉札罕总督府与星战士团", "en": "Satrapy of Radz-at-Han", "ja": "ラザハン太守府・星戦士団", "de": "Satrapie von Radz-at-Han", "fr": "Satrapie de Radz-at-Han"},
            "萨维奈岛传承千年的中立商业与炼金术城邦政体，由七大天龙之一的弗栗多在幕后与总督一族协作守护拉札罕，炼金术士与星战士团共同维系全岛香料织锦贸易与城防。",
            ["zone-m5t1", "zone-m5f1"],
        ),
        (
            "polity-garlemald",
            get_akatsuki_text("87") or {"zh-CN": "加雷马帝国", "en": "Garlean Empire", "ja": "ガレマール帝国"},
            get_akatsuki_text("88") or "发源于北伊尔萨巴德严寒荒原的魔导军事强权，凭借青磷水魔导科技建立军团管区制度扩张至三大洲；帝都内乱覆灭后，幸存市民与各国救援团正在废墟与地铁站间重建家园。",
            ["ilsabard", "zone-m5f2", "werlyt", "dalmasca", "rabanastre", "corvos", "landis"],
        ),
        (
            "polity-bozja",
            {"zh-CN": "博兹雅义军与女王之刃", "en": "Bozjan Resistance & Gunnhildr's Blades", "ja": "ボズヤ・レジスタンス", "de": "Bozja-Widerstand", "fr": "Résistance bozjienne"},
            "为驱逐加雷马帝国第四军团并光复博兹雅故土而集结的解放组织，由白沙恩·乌尔嘉失统率并重振古代贡希尔德女王亲卫队“女王之刃”的传承；光复后与各大氏族族长组建“博兹雅临时评议会”，商讨重塑多氏族联邦体制。",
            ["bozja", "zadnor", "delubrum-reginae"],
        ),
        (
            "polity-werlyt",
            {"zh-CN": "维尔利特临时政府", "en": "Provisional Government of Werlyt", "ja": "ウェルリット臨時政府", "de": "Provisorische Regierung von Werlyt", "fr": "Gouvernement provisoire de Werlyt"},
            "摆脱加雷马帝国军团统治后由各反帝国抵抗派系联合组建的过渡政权，由临时国民代表塔尔波特·亨特主持。因旧王室血脉断绝，各方已确立迈向共和制的新国策，正致力于弥合本土人族与科尔沃迁入敖龙族间的族群隔阂并重振酪农乳业与矿山经济。",
            ["werlyt"],
        ),
        (
            "polity-dalmasca",
            {"zh-CN": "旧达尔马斯卡王国与苍政厅", "en": "Kingdom of Dalmasca", "ja": "旧ダルマスカ王国・蒼政庁", "de": "Königreich Dalmasca", "fr": "Royaume de Dalmasca"},
            "博纳甘王朝统治达尔马斯卡沙漠绿洲与瓦尔奈海港逾千年的君主政体，以饰有蓝砖的“苍政厅”理政并奉行多民族互不干涉准则；帝国军越过斯卡提山脉攻陷王都设达尔马斯卡管区后，各地义军仍持续为复国而战。",
            ["dalmasca", "rabanastre", "valnain", "nalbina", "golmore-jungle", "golmore", "ridorana"],
        ),
        (
            "polity-crystarium",
            {"zh-CN": "水晶都与卫兵团", "en": "The Crystarium", "ja": "クリスタリウム", "de": "Crystarium", "fr": "Cristarium"},
            "围绕穿越时空降临第一世界的水晶塔建立的自由都市共同体，设有卫兵团、博物陈列馆、中庸工艺馆与观星室，在光之泛滥后庇护诺弗兰特各族居民守望互助。",
            ["norvrandt", "crystarium", "lakeland"],
        ),
        (
            "polity-eulmore",
            {"zh-CN": "游末邦自由市民都市", "en": "Free City of Eulmore", "ja": "自由市民都市ユールモア", "de": "Freie Stadt Eulmore", "fr": "Cité libre d'Eulmore"},
            "盘踞于珂露西亚岛南端海岬巨塔上的城邦，曾一度沦为食罪灵控制下的享乐特权阶层孤岛；暗夜重临后选举采·努兹出任新元首，转型为连通诺弗兰特海陆物资的自由市民贸易枢纽。",
            ["eulmore", "kholusia"],
        ),
        (
            "polity-ancients",
            {
                "zh-CN": "十四人委员会与创造管理局",
                "en": "Convocation of Fourteen & Bureau of the Architect",
                "ja": "十四人委員会・創造管理局",
                "de": "Konvokation der Vierzehn",
                "fr": "Convocation des Quatorze",
            },
            get_akatsuki_text("10") or "未分割古代世界以亚马乌罗提为中枢的合议体制，由十四人委员会统筹星辰事务，下设审查创造魔法概念的创造管理局与厄尔庇斯极北造物院。",
            ["ancient-world", "zone-n5f1", "tempest"],
        ),
        (
            "polity-tuliyollal",
            {
                "zh-CN": "图莱尤拉联合王国",
                "en": "Kingdom of Tuliyollal",
                "ja": "トライヨラ連王国",
                "de": "Königreich Tuliyollal",
                "fr": "Royaume de Tuliyollal",
            },
            get_akatsuki_text("146") or "初代联王古鲁加加统一图拉尔大陆诸部族建立的多民族联合王国，现由武王与理王共治，维护尤卡图拉尔与萨卡图拉尔各族文化共生。",
            ["tural", "yok-tural", "xak-tural", "zone-y6t1", "zone-y6f1", "zone-y6f2", "zone-y6f3", "zone-x6f1"],
        ),
        (
            "polity-alexandria",
            {
                "zh-CN": "新生亚历山德里亚联合王国",
                "en": "Kingdom of Alexandria",
                "ja": "新生アレクサンドリア連王国",
                "de": "Königreich Alexandria",
                "fr": "Royaume d'Alexandrie",
            },
            get_akatsuki_text("152") or "源自镜像世界雷光大战后的摩天雷力文明，在永生终端统治瓦解后，九号解决方案市民、遗产之地聚落与图莱尤拉开启跨次元共存。",
            ["zone-x6t1", "zone-x6f2", "unlost-world", "zone-x6f3"],
        ),
    ]
    for p_id, p_names, p_body_raw, p_targets in POLITY_SEEDS:
        if isinstance(p_body_raw, dict) and p_body_raw:
            p_body_map = p_body_raw
        else:
            raw_str = p_body_raw if isinstance(p_body_raw, str) else ""
            p_body_map = {"zh-CN": restructure_non_client_prose(f"polity-{p_id}", raw_str)}
        register_polity(p_id, "polity", "ui/icon-polity.png", p_names, p_body_map, p_targets)

    # =========================================================================
    # 4A. 补全全量 VVDNotebookContents(1..49) + MKDLore(1..60) + MJI 无名岛物产
    # =========================================================================
    vvd_chs = sheets_cache["VVDNotebookContents"]["zh-CN"]
    for vid in sorted(vvd_chs.keys(), key=lambda x: int(x) if x.isdigit() else 999999):
        if not vid.isdigit():
            continue
        v_num = int(vid)
        v_names, v_bodies = get_vvd_entry(vid)
        if not v_names or not v_bodies:
            continue
        if 1 <= v_num <= 12:
            v_targets = ["sildihn-subterrane"]
        elif 13 <= v_num <= 24:
            v_targets = ["mount-rokkon"]
        elif 25 <= v_num <= 36:
            v_targets = ["aloalo-island"]
        else:
            v_targets = ["near-east", "zone-m5f1"]
        for tn in v_targets:
            add_node_item(
                tn,
                {
                    "id": f"vvd-{vid}",
                    "kind": "codex",
                    "names": compact_i18n(v_names),
                    "body": compact_i18n(v_bodies),
                },
                limit=64,
            )

    mkd_chs = sheets_cache["MKDLore"]["zh-CN"]
    for mkd_id in sorted(mkd_chs.keys(), key=lambda x: int(x) if x.isdigit() else 999999):
        if not mkd_id.isdigit() or int(mkd_id) <= 0:
            continue
        mk_names, mk_bodies = get_mkd_entry(mkd_id)
        if not mk_names or not mk_bodies:
            continue
        zh_t = mk_names.get("zh-CN", "")
        zh_b = mk_bodies.get("zh-CN", "")
        if "幻境村" in zh_t or "柯坦拉姆" in zh_t or "幻境村" in zh_b:
            mk_targets = ["phantom-village", "crescent-south"]
        elif "北" in zh_b or "新月岛北部" in zh_b:
            mk_targets = ["crescent-north", "crescent-south"]
        else:
            mk_targets = ["crescent-south", "crescent-north"]
        for tn in mk_targets:
            add_node_item(
                tn,
                {
                    "id": f"mkd-{mkd_id}",
                    "kind": "codex",
                    "names": compact_i18n(mk_names),
                    "body": compact_i18n(mk_bodies),
                },
                limit=72,
            )

    # 无名岛 (MJIItemPouch -> Item 五语风土物产与开拓手记)
    _mji_h, mji_by_loc = load_multilang_sheet(wb_csv, "MJIItemPouch", zh_only=True)
    for mji_id, mrow in sorted(mji_by_loc["zh-CN"].items(), key=lambda kv: int(kv[0]) if kv[0].isdigit() else 999999):
        if len(mrow) <= 1 or not mrow[1].isdigit() or int(mrow[1]) <= 0:
            continue
        iid = mrow[1]
        irow_zh = sheets_cache["Item"]["zh-CN"].get(iid)
        if not irow_zh or len(irow_zh) <= max(item_name_col, item_desc_col):
            continue
        zh_desc = clean_ff14_text(irow_zh[item_desc_col])
        if len(zh_desc) < 20:
            continue
        inames: dict[str, str] = {}
        ibodies: dict[str, str] = {}
        for loc in CLIENT_LANG_MAP:
            ir = sheets_cache["Item"][loc].get(iid)
            if ir and len(ir) > max(item_name_col, item_desc_col):
                if ir[item_name_col]:
                    inames[loc] = clean_ff14_text(ir[item_name_col])
                if ir[item_desc_col]:
                    ibodies[loc] = clean_ff14_text(ir[item_desc_col])
        if inames and ibodies:
            add_node_item(
                "unnamed-island",
                {
                    "id": f"mji-item-{iid}",
                    "kind": "produce",
                    "names": compact_i18n(inames),
                    "body": compact_i18n(ibodies),
                },
                limit=48,
            )

    # =========================================================================
    # 4B. 垂钓水系（FishingSpot 576 处钓场 + FishParameter）与刺鱼图鉴（SpearfishingItem 304 条）
    # =========================================================================
    fs_hdr, fs_by_loc = load_multilang_sheet(wb_csv, "FishingSpot", zh_only=True)
    fs_idx = {h: i for i, h in enumerate(fs_hdr) if h}
    fs_rows = fs_by_loc["zh-CN"]

    def resolve_spot_localities(
        znid: str,
        cand_pids: tuple[str, ...],
        xp: float | None,
        yp: float | None,
        max_dist: float,
    ) -> list[str]:
        """
        将钓场 / 刺鱼渔场 / 采集点关联至所属地图地标（河流、湖泊、海湾、聚落）：
        1. 优先精确匹配同区域 PlaceName ID / 同名 locality；
        2. 匹配带上下游、方位、沿岸、湖底等后缀的水系子钓场（如「亚特卡勒河上游/下游」→「亚特卡勒河」、
           「太阳湖底东部」→「太阳湖」、「无二江东/西」→「无二江」、「西永恒川」→「永恒川」）；
        3. 若无命名水系匹配，再按地图坐标就近吸附 locality。
        """
        targets: list[str] = []
        for cpid in cand_pids:
            if not cpid or cpid == "0":
                continue
            for mn in place_id_to_nodes.get(cpid, []):
                if node_by_id[mn]["tier"] == "locality" and node_by_id[mn]["parentId"] == znid and mn not in targets:
                    targets.append(mn)
        if not targets:
            for cpid in cand_pids:
                if not cpid or cpid == "0":
                    continue
                prow_zh = sheets_cache["PlaceName"]["zh-CN"].get(cpid)
                sp_zh = clean_ff14_text(prow_zh[1]) if prow_zh and len(prow_zh) > 1 else ""
                if not sp_zh:
                    continue
                sp_stripped = re.sub(r"^[东西南北上下内外]+", "", sp_zh)
                cands = [
                    ln
                    for ln in localities_by_zone.get(znid, [])
                    if not ln.get("jumpNodeId")
                    and len(ln["names"].get("zh-CN", "")) >= 2
                    and (
                        sp_zh.startswith(ln["names"]["zh-CN"])
                        or (len(sp_stripped) >= 2 and sp_stripped.startswith(ln["names"]["zh-CN"]))
                    )
                ]
                if cands:
                    best_len = max(len(ln["names"]["zh-CN"]) for ln in cands)
                    for ln in cands:
                        if len(ln["names"]["zh-CN"]) == best_len and ln["id"] not in targets:
                            targets.append(ln["id"])
                    if targets:
                        break
        if not targets and xp is not None and yp is not None:
            near_loc = nearest_locality(znid, xp, yp, max_dist=max_dist)
            if near_loc:
                targets.append(near_loc)
        return targets

    # Item -> FishParameter 反查表 + FishingSpot -> FishParameter 反查表
    fp_by_item: dict[str, str] = {}
    fp_by_spot: dict[str, list[str]] = {}
    for fid, frow in sheets_cache["FishParameter"]["zh-CN"].items():
        if len(frow) > 5 and frow[1].strip() and frow[5] != "0":
            fp_by_item[frow[5]] = fid
            if len(frow) > 11 and frow[11] != "0":
                fp_by_spot.setdefault(frow[11], []).append(fid)

    fish_count_added = 0
    for fsid, fsrow in sorted(fs_rows.items(), key=lambda kv: int(kv[0]) if kv[0].isdigit() else 999999):
        if len(fsrow) <= fs_idx.get("PlaceName", 24):
            continue
        tt_id = fsrow[fs_idx["TerritoryType"]]
        znid = tt_to_zone.get(tt_id)
        if not znid:
            continue
        spot_pid = fsrow[fs_idx["PlaceName"]]
        sub_pid = fsrow[fs_idx["PlaceName{Sub}"]]
        spot_lead = get_place_i18n(spot_pid) or get_place_i18n(sub_pid)

        spot_xp: float | None = None
        spot_yp: float | None = None
        fx_raw = fsrow[fs_idx["X"]]
        fz_raw = fsrow[fs_idx["Z"]]
        if fx_raw.lstrip("-").isdigit() and fz_raw.lstrip("-").isdigit():
            fx, fz = int(fx_raw), int(fz_raw)
            if fx > 0 or fz > 0:
                spot_xp = round(max(2.0, min(98.0, (fx / 2048.0) * 100.0)), 2)
                spot_yp = round(max(2.0, min(98.0, (fz / 2048.0) * 100.0)), 2)

        loc_targets = resolve_spot_localities(znid, (spot_pid, sub_pid), spot_xp, spot_yp, max_dist=6.8)

        cand_fish_ids: list[str] = []
        for col_i in range(fs_idx.get("Item[0]", 14), fs_idx.get("Item[9]", 23) + 1):
            if col_i < len(fsrow):
                it_id = fsrow[col_i]
                if it_id in fp_by_item and fp_by_item[it_id] not in cand_fish_ids:
                    cand_fish_ids.append(fp_by_item[it_id])
        for extra_fid in fp_by_spot.get(fsid, []):
            if extra_fid not in cand_fish_ids:
                cand_fish_ids.append(extra_fid)

        for fid in cand_fish_ids:
            frow_zh = sheets_cache["FishParameter"]["zh-CN"].get(fid)
            if not frow_zh or len(frow_zh) <= 5 or len(clean_ff14_text(frow_zh[1])) < 12:
                continue
            item_id = frow_zh[5]
            f_names: dict[str, str] = {}
            f_bodies: dict[str, str] = {}
            for loc in CLIENT_LANG_MAP:
                fr = sheets_cache["FishParameter"][loc].get(fid)
                ir = sheets_cache["Item"][loc].get(item_id)
                if fr and len(fr) > 1 and fr[1]:
                    f_bodies[loc] = clean_ff14_text(fr[1])
                if ir and len(ir) > item_name_col and ir[item_name_col]:
                    f_names[loc] = clean_ff14_text(ir[item_name_col])
            if not f_names or not f_bodies:
                continue
            fish_obj: dict = {
                "id": f"fish-{fsid}-{fid}",
                "kind": "fish",
                "names": compact_i18n(f_names),
                "body": compact_i18n(f_bodies),
            }
            if spot_lead:
                fish_obj["lead"] = spot_lead
            if spot_xp is not None and spot_yp is not None:
                fish_obj["zoneId"] = znid
                fish_obj["xPct"] = spot_xp
                fish_obj["yPct"] = spot_yp

            add_node_item(znid, fish_obj)
            for l_nid in loc_targets:
                add_node_item(l_nid, fish_obj)
            fish_count_added += 1

    # 刺鱼水系（SpearfishingNotebook 64 处 + SpearfishingItem 304 条）
    sn_hdr, sn_by_loc = load_multilang_sheet(wb_csv, "SpearfishingNotebook", zh_only=True)
    sn_idx = {h: i for i, h in enumerate(sn_hdr) if h}
    _si_h, si_by_loc = load_multilang_sheet(wb_csv, "SpearfishingItem")
    _gpb_h, gpb_by_loc = load_multilang_sheet(wb_csv, "GatheringPointBase", zh_only=True)
    gpb_rows = gpb_by_loc["zh-CN"]

    spear_count_added = 0
    for sn_id, sn_row in sorted(sn_by_loc["zh-CN"].items(), key=lambda kv: int(kv[0]) if kv[0].isdigit() else 999999):
        if len(sn_row) <= sn_idx.get("GatheringPointBase", 10):
            continue
        znid = tt_to_zone.get(sn_row[sn_idx["TerritoryType"]])
        if not znid:
            continue
        sp_pid = sn_row[sn_idx["PlaceName"]]
        sp_lead = get_place_i18n(sp_pid)
        gpb = gpb_rows.get(sn_row[sn_idx["GatheringPointBase"]])
        if not gpb:
            continue
        sp_xp: float | None = None
        sp_yp: float | None = None
        if sn_row[sn_idx["X"]].lstrip("-").isdigit() and sn_row[sn_idx["Y"]].lstrip("-").isdigit():
            sx, sy = int(sn_row[sn_idx["X"]]), int(sn_row[sn_idx["Y"]])
            if sx > 0 or sy > 0:
                sp_xp = round(max(2.0, min(98.0, (sx / 2048.0) * 100.0)), 2)
                sp_yp = round(max(2.0, min(98.0, (sy / 2048.0) * 100.0)), 2)

        loc_targets = resolve_spot_localities(znid, (sp_pid,), sp_xp, sp_yp, max_dist=7.0)

        for ci in range(3, min(11, len(gpb))):
            si_id = gpb[ci]
            si_zh = si_by_loc["zh-CN"].get(si_id)
            if not si_zh or len(si_zh) <= 2 or len(clean_ff14_text(si_zh[1])) < 12:
                continue
            item_id = si_zh[2]
            s_names: dict[str, str] = {}
            s_bodies: dict[str, str] = {}
            for loc in CLIENT_LANG_MAP:
                sr = si_by_loc[loc].get(si_id)
                ir = sheets_cache["Item"][loc].get(item_id)
                if sr and len(sr) > 1 and sr[1]:
                    s_bodies[loc] = clean_ff14_text(sr[1])
                if ir and len(ir) > item_name_col and ir[item_name_col]:
                    s_names[loc] = clean_ff14_text(ir[item_name_col])
            if not s_names or not s_bodies:
                continue
            sp_obj: dict = {
                "id": f"spear-{sn_id}-{si_id}",
                "kind": "fish",
                "names": compact_i18n(s_names),
                "body": compact_i18n(s_bodies),
            }
            if sp_lead:
                sp_obj["lead"] = sp_lead
            if sp_xp is not None and sp_yp is not None:
                sp_obj["zoneId"] = znid
                sp_obj["xPct"] = sp_xp
                sp_obj["yPct"] = sp_yp
            add_node_item(znid, sp_obj)
            for l_nid in loc_targets:
                add_node_item(l_nid, sp_obj)
            spear_count_added += 1

    # =========================================================================
    # 4C. 地方采集风土物产与特色料理（GatheringPoint -> Item + 产地饮食特产）
    # =========================================================================
    _gp_hdr, gp_by_loc = load_multilang_sheet(wb_csv, "GatheringPoint", zh_only=True)
    _egp_hdr, egp_by_loc = load_multilang_sheet(wb_csv, "ExportedGatheringPoint", zh_only=True)
    egp_rows = egp_by_loc["zh-CN"]
    _gi_h, gi_by_loc = load_multilang_sheet(wb_csv, "GatheringItem", zh_only=True)
    gi_rows = gi_by_loc["zh-CN"]
    _hwd_h, hwd_g_by_loc = load_multilang_sheet(wb_csv, "HWDGathererInspection", zh_only=True)
    _sat_h, sat_by_loc = load_multilang_sheet(wb_csv, "SatisfactionSupply", zh_only=True)
    _scw_h, sharlayan_cw_by_loc = load_multilang_sheet(wb_csv, "SharlayanCraftWorksSupply", zh_only=True)
    _bcw_h, banka_cw_by_loc = load_multilang_sheet(wb_csv, "BankaCraftWorksSupply", zh_only=True)
    _cs_h, cshop_by_loc = load_multilang_sheet(wb_csv, "CollectablesShopItem", zh_only=True)

    excluded_supply_item_ids: set[str] = set()
    for r in hwd_g_by_loc["zh-CN"].values():
        for v in r[1:80]:
            if v.isdigit() and v != "0":
                excluded_supply_item_ids.add(v)
    for r in sat_by_loc["zh-CN"].values():
        if len(r) > 3 and r[3].isdigit() and r[3] != "0":
            excluded_supply_item_ids.add(r[3])
    for cw_rows in (sharlayan_cw_by_loc["zh-CN"], banka_cw_by_loc["zh-CN"]):
        for r in cw_rows.values():
            for v in r[5:9]:
                if v.isdigit() and v != "0":
                    excluded_supply_item_ids.add(v)
    collectables_shop_item_ids = {
        r[1] for r in cshop_by_loc["zh-CN"].values() if len(r) > 1 and r[1].isdigit() and r[1] != "0"
    }

    def is_lore_worthy_item_desc(zh_desc: str) -> bool:
        if len(zh_desc) < 22:
            return False
        if any(bp in zh_desc for bp in BOILERPLATE_ITEM_PATTERNS) and not any(
            ch in zh_desc for ch in PRODUCE_CULTURAL_HINTS
        ):
            return False
        return any(ch in zh_desc for ch in PRODUCE_CULTURAL_HINTS) or len(zh_desc) >= 34

    # GatheringPoint.csv 实际列位（第 3 列为未命名布尔列，导致后续列顺延 1 位）：
    # [4]=GatheringPointBase, [8]=TerritoryType, [9]=PlaceName
    produce_count_added = 0
    seen_zone_produce: dict[str, set[str]] = {}
    for _gpid, gprow in sorted(gp_by_loc["zh-CN"].items(), key=lambda kv: int(kv[0]) if kv[0].isdigit() else 999999):
        if len(gprow) <= 9:
            continue
        gpb_id = gprow[4]
        tt_val = gprow[8]
        gp_pid = gprow[9]
        znid = tt_to_zone.get(tt_val)
        if not znid:
            continue
        gpb = gpb_rows.get(gpb_id)
        if not gpb:
            continue
        gp_lead = get_place_i18n(gp_pid)

        gp_xp: float | None = None
        gp_yp: float | None = None
        egp_r = egp_rows.get(gpb_id)
        tt_r = tt_rows.get(tt_val)
        if egp_r and len(egp_r) > 2 and tt_r and len(tt_r) > tt_idx["Map"]:
            try:
                xy = world_xz_to_pct(tt_r[tt_idx["Map"]], float(egp_r[1]), float(egp_r[2]))
                if xy:
                    gp_xp, gp_yp = xy
            except ValueError:
                pass

        loc_targets = resolve_spot_localities(znid, (gp_pid,), gp_xp, gp_yp, max_dist=6.2)
        z_seen = seen_zone_produce.setdefault(znid, set())

        for ci in range(3, min(11, len(gpb))):
            gi_id = gpb[ci]
            if gi_id == "0" or gi_id not in gi_rows:
                continue
            item_id = gi_rows[gi_id][1]
            if item_id in z_seen or item_id in fp_by_item:
                continue
            ir_zh = sheets_cache["Item"]["zh-CN"].get(item_id)
            if not ir_zh or len(ir_zh) <= max(item_name_col, item_desc_col, item_cat_col, item_alw_coll_col):
                continue
            zh_name = clean_ff14_text(ir_zh[item_name_col])
            zh_desc = clean_ff14_text(ir_zh[item_desc_col])
            if is_excluded_gathered_produce(
                item_id=item_id,
                zh_name=zh_name,
                zh_desc=zh_desc,
                search_category=ir_zh[item_cat_col],
                is_collectable=ir_zh[item_is_coll_col] == "True",
                always_collectable=ir_zh[item_alw_coll_col] == "True",
                excluded_supply_ids=excluded_supply_item_ids,
                collectables_shop_ids=collectables_shop_item_ids,
            ):
                continue
            if not is_lore_worthy_item_desc(zh_desc):
                continue
            z_seen.add(item_id)
            p_names: dict[str, str] = {}
            p_bodies: dict[str, str] = {}
            for loc in CLIENT_LANG_MAP:
                ir = sheets_cache["Item"][loc].get(item_id)
                if ir and len(ir) > max(item_name_col, item_desc_col):
                    if ir[item_name_col]:
                        p_names[loc] = clean_ff14_text(ir[item_name_col])
                    if ir[item_desc_col]:
                        p_bodies[loc] = clean_ff14_text(ir[item_desc_col])
            if not p_names or not p_bodies:
                continue
            prod_obj: dict = {
                "id": f"prod-{gpb_id}-{item_id}",
                "kind": "produce",
                "names": compact_i18n(p_names),
                "body": compact_i18n(p_bodies),
            }
            if gp_lead:
                prod_obj["lead"] = gp_lead
            if gp_xp is not None and gp_yp is not None:
                prod_obj["zoneId"] = znid
                prod_obj["xPct"] = gp_xp
                prod_obj["yPct"] = gp_yp
            if len(z_seen) <= 10:
                add_node_item(znid, prod_obj)
                produce_count_added += 1
            for l_nid in loc_targets:
                add_node_item(l_nid, prod_obj)

    # 地方特色料理与食材（ItemSearchCategory 44=食材, 45=食品料理, 46=水产；描述明确点名地域/城邦风俗）
    CULINARY_PLACE_ANCHORS: list[tuple[str, list[str]]] = [
        ("萨维奈", ["zone-m5f1", "zone-m5t1"]),
        ("拉札罕", ["zone-m5t1"]),
        ("旧萨雷安", ["zone-k5t1"]),
        ("萨雷安", ["sharlayan", "zone-k5t1"]),
        ("伊修加德", ["coerthas", "zone-r2t1"]),
        ("库尔札斯", ["coerthas"]),
        ("格里达尼亚", ["black-shroud", "zone-f1t1"]),
        ("黑衣森林", ["black-shroud"]),
        ("利姆萨·罗敏萨", ["la-noscea", "limsa-upper"]),
        ("拉诺西亚", ["la-noscea"]),
        ("乌尔达哈", ["thanalan", "zone-w1t1-01"]),
        ("萨纳兰", ["thanalan"]),
        ("阿拉米格", ["gyr-abania", "zone-g3f3"]),
        ("基拉巴尼亚", ["gyr-abania"]),
        ("多玛", ["yanxia", "doman-enclave"]),
        ("黄金港", ["kugane"]),
        ("远东之国", ["hingashi"]),
        ("大草原", ["azim-steppe"]),
        ("水晶都", ["crystarium"]),
        ("诺弗兰特", ["norvrandt"]),
        ("伊尔美格", ["il-mheg"]),
        ("图莱尤拉", ["zone-y6t1"]),
        ("图拉尔", ["tural"]),
        ("奥阔帕恰", ["zone-y6f1"]),
        ("夏劳尼", ["zone-x6f1"]),
        ("九号解决方案", ["zone-x6t1"]),
        ("亚历山德里亚", ["zone-x6t1", "zone-x6f3"]),
    ]
    culinary_per_node: Counter[str] = Counter()
    for item_id, ir_zh in sheets_cache["Item"]["zh-CN"].items():
        if len(ir_zh) <= max(item_name_col, item_desc_col, item_cat_col):
            continue
        if ir_zh[item_cat_col] not in ("44", "45"):
            continue
        zh_desc = clean_ff14_text(ir_zh[item_desc_col])
        # 去除料理属性加成尾部（如 "经验值获得量+3%" 之前的叙事段）
        zh_narr = zh_desc.split("经验值获得量")[0].strip()
        if len(zh_narr) < 28 or not any(k in zh_narr for k in ("传统", "地方", "家常", "名菜", "特产", "风味", "喜爱", "流行", "名产", "饮品", "佳肴")):
            continue
        hit_nodes: list[str] = []
        for kw, t_nids in CULINARY_PLACE_ANCHORS:
            if kw in zh_narr or kw in ir_zh[item_name_col]:
                hit_nodes = [n for n in t_nids if culinary_per_node[n] < 5]
                break
        if not hit_nodes:
            continue
        c_names: dict[str, str] = {}
        c_bodies: dict[str, str] = {}
        for loc in CLIENT_LANG_MAP:
            ir = sheets_cache["Item"][loc].get(item_id)
            if ir and len(ir) > max(item_name_col, item_desc_col):
                if ir[item_name_col]:
                    c_names[loc] = clean_ff14_text(ir[item_name_col])
                if ir[item_desc_col]:
                    raw_b = clean_ff14_text(ir[item_desc_col])
                    # 仅保留首段饮食风物介绍，剥离末尾食物数值词条
                    paras_b = [ln for ln in raw_b.split("\n") if not re.search(r"EXP|Bonus|\+\d+%|経験値|经验值", ln)]
                    if paras_b:
                        c_bodies[loc] = "\n".join(paras_b[:2])
        if c_names and c_bodies:
            c_obj = {
                "id": f"dish-{item_id}",
                "kind": "produce",
                "names": compact_i18n(c_names),
                "body": compact_i18n(c_bodies),
            }
            for hn in hit_nodes:
                add_node_item(hn, c_obj)
                culinary_per_node[hn] += 1

    # =========================================================================
    # 5. 理符委托（Leve + LeveClient）与叙事型 FATE 民生轶事
    # =========================================================================
    lv_sheet_hdr, leve_by_loc = load_multilang_sheet(wb_csv, "Leve")
    l_idx = {h: i for i, h in enumerate(lv_sheet_hdr) if h}
    _lc_h, lc_by_loc = load_multilang_sheet(wb_csv, "LeveClient")

    leve_per_node: Counter[str] = Counter()
    seen_leve_desc: set[str] = set()
    for lid, lrow_zh in sorted(leve_by_loc["zh-CN"].items(), key=lambda kv: int(kv[0]) if kv[0].isdigit() else 999999):
        if len(lrow_zh) <= l_idx.get("PlaceName{StartZone}", 16):
            continue
        zh_name = clean_ff14_text(lrow_zh[1])
        zh_desc = clean_ff14_text(lrow_zh[2])
        if len(zh_desc) < 34 or zh_desc in seen_leve_desc:
            continue
        seen_leve_desc.add(zh_desc)

        p_start = lrow_zh[l_idx["PlaceName{Start}"]]
        p_issued = lrow_zh[l_idx["PlaceName{Issued}"]]
        p_zone = lrow_zh[l_idx["PlaceName{StartZone}"]]

        target_nids: list[str] = []
        for pid_cand in (p_start, p_issued, p_zone):
            for mn in place_id_to_nodes.get(pid_cand, []):
                if mn not in target_nids:
                    target_nids.append(mn)
        # 补充 Level{Levemete} / Level{Start} 坐标定位到聚落与区域
        l_xp: float | None = None
        l_yp: float | None = None
        l_znid: str | None = None
        for lv_col_name in ("Level{Start}", "Level{Levemete}"):
            c_pos = l_idx.get(lv_col_name, -1)
            if 0 <= c_pos < len(lrow_zh) and lrow_zh[c_pos] in lv_rows:
                lv_r = lv_rows[lrow_zh[c_pos]]
                mrow_id = lv_r[lv_idx["Map"]]
                z_hit = map_row_to_zone_id(mrow_id)
                if z_hit:
                    l_znid = z_hit
                    xy = world_xz_to_pct(mrow_id, float(lv_r[lv_idx["X"]]), float(lv_r[lv_idx["Z"]]))
                    if xy:
                        l_xp, l_yp = xy
                        nl = nearest_locality(z_hit, l_xp, l_yp, max_dist=6.5)
                        if nl and nl not in target_nids:
                            target_nids.insert(0, nl)
                    if z_hit not in target_nids:
                        target_nids.append(z_hit)
                    break

        eligible_targets = [
            tn
            for tn in target_nids
            if leve_per_node[tn] < (5 if node_by_id[tn]["tier"] == "locality" else 7)
        ]
        if not eligible_targets:
            continue

        lc_id = lrow_zh[l_idx["LeveClient"]]
        lv_names: dict[str, str] = {}
        lv_leads: dict[str, str] = {}
        lv_bodies: dict[str, str] = {}
        for loc in CLIENT_LANG_MAP:
            lr = leve_by_loc[loc].get(lid)
            if lr and len(lr) > 2:
                if lr[1]:
                    lv_names[loc] = clean_ff14_text(lr[1])
                if lr[2]:
                    lv_bodies[loc] = clean_ff14_text(lr[2])
            lcr = lc_by_loc[loc].get(lc_id)
            if lcr and len(lcr) > 1 and lcr[1]:
                lv_leads[loc] = clean_ff14_text(lcr[1])

        if not lv_names or not lv_bodies:
            continue
        leve_obj: dict = {
            "id": f"leve-{lid}",
            "kind": "leve",
            "names": compact_i18n(lv_names),
            "body": compact_i18n(lv_bodies),
        }
        if lv_leads:
            leve_obj["lead"] = compact_i18n(lv_leads)
        if l_znid and l_xp is not None and l_yp is not None:
            leve_obj["zoneId"] = l_znid
            leve_obj["xPct"] = l_xp
            leve_obj["yPct"] = l_yp
        for tn in eligible_targets:
            add_node_item(tn, leve_obj)
            leve_per_node[tn] += 1

    # FATE 临危受命全量接入：直接解包客户端 sqpack 02* 各区域 planevent.lgb / planmap.lgb / planlive.lgb 中的 LGB1 实体层，
    # 100% 精确还原全游戏每一条 FATE（含 2.0-7.0 野外、优雷卡四岛及博兹雅/扎杜诺尔 DynamicEvent）所在的真实地图与三维世界坐标 -> 地图百分比坐标
    fate_hdr, fate_by_loc = load_multilang_sheet(wb_csv, "Fate")
    f_idx = {h: i for i, h in enumerate(fate_hdr) if h}
    f_loc_col = f_idx.get("Location", 10)
    f_lvl_col = f_idx.get("ClassJobLevel", 11)

    lgb_instance_to_coord: dict[int, tuple[str, float, float]] = {}
    try:
        from importlib.machinery import SourceFileLoader as _LgbLoader

        _ela_lgb = _LgbLoader(
            "_ela_lgb",
            str(Path(__file__).resolve().parent / "extract-local-assets.py"),
        ).load_module()
        cn_sq_root, _, _, _ = _ela_lgb.discover_paths(repo_root)

        index02: dict[int, tuple[Path, int]] = {}
        for idx_p in sorted(cn_sq_root.rglob("02*.win32.index")):
            raw_idx = idx_p.read_bytes()
            hs = struct.unpack_from("<I", raw_idx, 12)[0]
            _, _, doff, dsz = struct.unpack_from("<IIII", raw_idx, hs)
            stem = idx_p.name.split(".")[0]
            for i_e in range(dsz // 16):
                eh, d_val = struct.unpack_from("<QI", raw_idx, doff + i_e * 16)
                dat_p = idx_p.parent / f"{stem}.win32.dat{(d_val & 0b1110) >> 1}"
                index02[eh] = (dat_p, (d_val & ~0xF) * 8)

        def read_cat02_file(vpath: str) -> bytes:
            hit = index02.get(_ela_lgb.path_hash64(vpath))
            if not hit:
                return b""
            dat_p, off = hit
            with dat_p.open("rb") as fp:
                fp.seek(off)
                hsz, _ftype, rawsz, _, _, nblk = struct.unpack("<IIIIII", fp.read(24))
                blks = [struct.unpack("<II", fp.read(8))[0] for _ in range(nblk)]
                out_b = bytearray()
                for boff in blks:
                    fp.seek(off + hsz + boff)
                    _, _, bcomp, bdec = struct.unpack("<IIII", fp.read(16))
                    pl = fp.read(bcomp)
                    out_b.extend(zlib.decompress(pl, -15) if bcomp < bdec else pl)
                return bytes(out_b[:rawsz])

        def parse_lgb1_coords(buf: bytes) -> dict[int, tuple[float, float]]:
            if len(buf) < 40 or buf[:4] != b"LGB1":
                return {}
            pos = buf.find(b"LGP1", 8, 32)
            if pos < 0:
                return {}
            _tag, _chdr, _gid, _noff, layers_rel, layer_cnt = struct.unpack_from(
                "<4sIIIII", buf, pos
            )
            layers_base = pos + 8 + layers_rel
            coords_out: dict[int, tuple[float, float]] = {}
            for li in range(layer_cnt):
                if layers_base + li * 4 + 4 > len(buf):
                    break
                loff = layers_base + struct.unpack_from("<I", buf, layers_base + li * 4)[0]
                if loff + 16 > len(buf):
                    continue
                _lid, _lnoff, obj_rel, obj_cnt = struct.unpack_from("<IIII", buf, loff)
                arr_base = loff + obj_rel
                for oi in range(obj_cnt):
                    if arr_base + oi * 4 + 4 > len(buf):
                        break
                    eoff = arr_base + struct.unpack_from("<I", buf, arr_base + oi * 4)[0]
                    if eoff + 24 <= len(buf):
                        _atype, iid, _enoff, wx, _wy, wz = struct.unpack_from(
                            "<IIIfff", buf, eoff
                        )
                        if iid:
                            coords_out[iid] = (wx, wz)
            return coords_out

        seen_bg_dirs: set[str] = set()
        for znid, tr_list in zone_primary_tts.items():
            for tr in tr_list:
                if len(tr) <= max(2, tt_idx["Map"]) or not tr[2] or "/" not in tr[2]:
                    continue
                mrow_id = tr[tt_idx["Map"]]
                bg_dir = tr[2].rsplit("/", 1)[0]
                if bg_dir in seen_bg_dirs:
                    continue
                seen_bg_dirs.add(bg_dir)
                for lgb_name in ("planevent.lgb", "planmap.lgb", "planlive.lgb"):
                    lgb_coords = parse_lgb1_coords(read_cat02_file(f"bg/{bg_dir}/{lgb_name}"))
                    for iid, (wx, wz) in lgb_coords.items():
                        if iid not in lgb_instance_to_coord:
                            xy = world_xz_to_pct(mrow_id, wx, wz)
                            if xy:
                                lgb_instance_to_coord[iid] = (znid, xy[0], xy[1])
    except Exception as exc:
        print(f"[warn] LGB1 FATE coordinate scan warning: {exc}")

    fate_per_node: Counter[str] = Counter()
    for fid, frow_zh in sorted(
        fate_by_loc["zh-CN"].items(),
        key=lambda kv: int(kv[0]) if kv[0].isdigit() else 999999,
    ):
        if len(frow_zh) <= max(2, f_loc_col) or not frow_zh[1].strip() or not frow_zh[2].strip():
            continue
        loc_raw = frow_zh[f_loc_col]
        if not loc_raw.isdigit() or int(loc_raw) not in lgb_instance_to_coord:
            continue
        znid, f_xp, f_yp = lgb_instance_to_coord[int(loc_raw)]
        f_lvl = frow_zh[f_lvl_col] if len(frow_zh) > f_lvl_col and frow_zh[f_lvl_col].isdigit() else ""

        f_names: dict[str, str] = {}
        f_bodies: dict[str, str] = {}
        for loc in CLIENT_LANG_MAP:
            fr = fate_by_loc[loc].get(fid)
            if fr and len(fr) > 2:
                if fr[1]:
                    f_names[loc] = clean_ff14_text(fr[1])
                if fr[2]:
                    f_bodies[loc] = clean_ff14_text(fr[2])
        if not f_names or not f_bodies:
            continue

        near_loc_id = nearest_locality(znid, f_xp, f_yp, max_dist=6.8)
        f_leads: dict[str, str] = {}
        for loc in CLIENT_LANG_MAP:
            lvl_prefix = f"Lv.{f_lvl}" if f_lvl and f_lvl != "0" else ""
            loc_lbl = (
                node_by_id[near_loc_id]["names"].get(loc)
                or node_by_id[near_loc_id]["names"].get("zh-CN", "")
                if near_loc_id
                else ""
            )
            if lvl_prefix and loc_lbl:
                f_leads[loc] = f"{lvl_prefix} | {loc_lbl}"
            elif lvl_prefix:
                f_leads[loc] = lvl_prefix
            elif loc_lbl:
                f_leads[loc] = loc_lbl

        fate_obj: dict = {
            "id": f"fate-{fid}",
            "kind": "fate",
            "names": compact_i18n(f_names),
            "body": compact_i18n(f_bodies),
            "zoneId": znid,
            "xPct": f_xp,
            "yPct": f_yp,
        }
        if f_leads:
            fate_obj["lead"] = compact_i18n(f_leads)

        add_node_item(znid, fate_obj)
        fate_per_node[znid] += 1
        if near_loc_id:
            add_node_item(near_loc_id, fate_obj)
            fate_per_node[near_loc_id] += 1

    # 博兹雅与扎杜诺尔冲突战/关键战（DynamicEvent.csv，同样通过 LGB1 还原精确战场坐标）
    _de_h, de_by_loc = load_multilang_sheet(wb_csv, "DynamicEvent")
    for de_id, derow_zh in sorted(
        de_by_loc["zh-CN"].items(),
        key=lambda kv: int(kv[0]) if kv[0].isdigit() else 999999,
    ):
        if len(derow_zh) <= 13 or not derow_zh[12].strip() or not derow_zh[13].strip():
            continue
        hit_coord: tuple[str, float, float] | None = None
        for col_c in (7, 6):
            if derow_zh[col_c].isdigit() and int(derow_zh[col_c]) in lgb_instance_to_coord:
                hit_coord = lgb_instance_to_coord[int(derow_zh[col_c])]
                break
        if not hit_coord:
            continue
        znid, d_xp, d_yp = hit_coord
        de_names: dict[str, str] = {}
        de_bodies: dict[str, str] = {}
        for loc in CLIENT_LANG_MAP:
            dr = de_by_loc[loc].get(de_id)
            if dr and len(dr) > 13:
                if dr[12]:
                    de_names[loc] = clean_ff14_text(dr[12])
                if dr[13]:
                    de_bodies[loc] = clean_ff14_text(dr[13])
        if de_names and de_bodies:
            de_obj: dict = {
                "id": f"dynev-{de_id}",
                "kind": "fate",
                "names": compact_i18n(de_names),
                "body": compact_i18n(de_bodies),
                "zoneId": znid,
                "xPct": d_xp,
                "yPct": d_yp,
            }
            add_node_item(znid, de_obj)
            fate_per_node[znid] += 1

    # =========================================================================
    # 6. 2.0–7.0 全部狩猎学者 B/A/S 恶名精英民间传闻 + 产地坐骑/伴侣生灵考据
    # =========================================================================
    hunt_lore_added = 0
    try:
        from importlib.machinery import SourceFileLoader as _Loader
        import sys as _sys

        if str(Path(__file__).resolve().parent) not in _sys.path:
            _sys.path.insert(0, str(Path(__file__).resolve().parent))
        _ela = _Loader("_ela_hunt", str(Path(__file__).resolve().parent / "extract-local-assets.py")).load_module()
        from quest_lore_matcher import FastExdSqPack, decode_sestring_bytes

        cn_sq_dir, gl_sq_dir, _, _ = _ela.discover_paths(repo_root)
        cn_exd = FastExdSqPack(cn_sq_dir)
        gl_exd = FastExdSqPack(gl_sq_dir) if gl_sq_dir else None

        try:
            _ct_h, ct_by_loc = load_multilang_sheet(wb_csv, "CustomTalk", zh_only=True)
            _eb_h, eb_by_loc = load_multilang_sheet(wb_csv, "ENpcBase", zh_only=True)
            _er_h, er_by_loc = load_multilang_sheet(wb_csv, "ENpcResident")

            # CustomTalk rowId -> ENpc ID -> Level (zone_id, locality_id, NPC 5-lang name)
            enpc_levels: dict[str, tuple[str, str | None]] = {}
            for lrow in lv_rows.values():
                if len(lrow) > lv_idx["Map"] and lrow[lv_idx["Type"]] == "8":
                    zn = map_row_to_zone_id(lrow[lv_idx["Map"]])
                    if zn:
                        xy = world_xz_to_pct(lrow[lv_idx["Map"]], float(lrow[lv_idx["X"]]), float(lrow[lv_idx["Z"]]))
                        nl = nearest_locality(zn, xy[0], xy[1], max_dist=6.5) if xy else None
                        enpc_levels.setdefault(lrow[lv_idx["Object"]], (zn, nl))

            ct_to_enpc: dict[str, str] = {}
            for eid, ebrow in eb_by_loc["zh-CN"].items():
                for cell in ebrow[2:]:
                    if cell != "0":
                        ct_to_enpc.setdefault(cell, eid)

            SCRIPT_ZONE_OVERRIDES: dict[str, str] = {
                "CtsHnt40CastrumOriens_00425": "zone-g3f1",
                "CtsHnt40AlaGhiri_00429": "zone-g3f2",
                "CtsHnt40RhalgrsReach_00430": "zone-g3f3",
                "CtsHnt40Kugane1_00426": "ruby-sea",
                "CtsHnt40Kugane2_00428": "yanxia",
                "CtsHnt40Reunion_00427": "azim-steppe",
                "CtsHnt50RiskyMobLakeland_00614": "lakeland",
                "CtsHnt50RiskyMobKholusia_00615": "kholusia",
                "CtsHnt50RiskyMobAmhAraeng_00616": "amh-araeng",
                "CtsHnt50RiskyMobIlMheg_00617": "il-mheg",
                "CtsHnt50RiskyMobRaktika_00618": "raktika",
                "CtsHnt50RiskyMobTempest_00619": "tempest",
                "CtsHnt60RiskyMobLabyrinthos_00761": "zone-d2f2",
                "CtsHnt60RiskyMobThavnair_00762": "zone-m5f1",
                "CtsHnt60RiskyMobMareLamentorum_00764": "zone-u5f1",
                "CtsHnt60RiskyMobElpis_00765": "zone-n5f1",
                "CtsHnt70RiskyMobUrqopacha_00898": "zone-y6f1",
                "CtsHnt70RiskyMobKozamauka_00899": "zone-y6f2",
                "CtsHnt70RiskyMobYakTel_00900": "zone-y6f3",
                "CtsHnt70RiskyMobShaaloani_00901": "zone-x6f1",
                "CtsHnt70RiskyMobHeritageFound_00902": "zone-x6f2",
                "CtsHnt70RiskyMobLivingMemory_00903": "zone-x6f3",
                "RegRoc2NotoriousMonsterHintT1A_00264": "zone-r2f1",
                "RegRoc2NotoriousMonsterHintT1B_00269": "zone-a2f1",
                "RegRoc2NotoriousMonsterHintT1C_00270": "zone-a2f2",
                "RegDra2NotoriousMonsterHintT1_00267": "zone-d2f2",
            }
            # 确认 6.0 加雷马 / 天外天垓 狩猎脚本
            for ctid, ctrow in sorted(ct_by_loc["zh-CN"].items(), key=lambda kv: int(kv[0]) if kv[0].isdigit() else 999999):
                script = next(
                    (
                        c
                        for c in ctrow[1:]
                        if "_" in c
                        and (
                            "NotoriousMonsterHint" in c
                            or c.startswith("CtsHnt")
                        )
                    ),
                    "",
                )
                if not script:
                    continue
                chs_lines = read_custom_exd_lines(cn_exd, decode_sestring_bytes, script, "chs")
                if not chs_lines:
                    continue

                gl_maps: dict[str, dict[str, str]] = {}
                if gl_exd is not None:
                    for loc, sfx in (("ja", "ja"), ("en", "en"), ("de", "de"), ("fr", "fr")):
                        gl_maps[loc] = dict(read_custom_exd_lines(gl_exd, decode_sestring_bytes, script, sfx))

                eid = ct_to_enpc.get(ctid, "")
                npc_zone, npc_loc = enpc_levels.get(eid, (None, None))
                target_zone = SCRIPT_ZONE_OVERRIDES.get(script) or npc_zone
                if "Garlemald" in script:
                    target_zone = "zone-m5f2"
                elif "UltimaThule" in script:
                    target_zone = "zone-u5f2"
                if script == "RegDra2NotoriousMonsterHintT1_00267" and "zone-d2f2" in node_by_id:
                    # 3.0 田园郡猎人讲的是龙堡内陆低地 (d2f2 在 3.0 为 zone-d2f2? 核查 d2f2 编码)
                    for cand_z in nodes:
                        if cand_z["tier"] == "zone" and "龙堡内陆低地" in cand_z["names"].get("zh-CN", ""):
                            target_zone = cand_z["id"]
                            break
                if script == "CtsHnt60RiskyMobLabyrinthos_00761":
                    for cand_z in nodes:
                        if cand_z["tier"] == "zone" and cand_z["names"].get("zh-CN") == "迷津":
                            target_zone = cand_z["id"]
                            break
                if not target_zone or target_zone not in node_by_id:
                    continue

                npc_names: dict[str, str] = {}
                if eid:
                    for loc in CLIENT_LANG_MAP:
                        er = er_by_loc[loc].get(eid)
                        if er and len(er) > 1 and er[1]:
                            npc_names[loc] = clean_ff14_text(er[1])

                # 解析选项行 (*_A1_000_*) 与按十位分组的正文块 (*_<SPEAKER>_000_<NNN>)
                option_rows: list[tuple[str, str, str]] = []
                buckets: dict[int, list[tuple[str, str]]] = {}
                for rk, rv in chs_lines:
                    parts = rk.split("_")
                    if len(parts) < 4 or not parts[-1].isdigit():
                        continue
                    num = int(parts[-1])
                    tag = parts[-3]
                    if tag in ("A1", "A2"):
                        if any(k in rv for k in ("级怪物", "恶名精英", "关于")) and "取消" not in rv and "你是做" not in rv:
                            title_clean = strip_hunt_option_prefix(clean_ff14_text(rv), "zh-CN")
                            core_mob = title_clean.split("——")[-1].split("：")[-1].strip()
                            option_rows.append((rk, title_clean, core_mob))
                    elif tag not in ("Q1", "Q2") and num >= 10:
                        buckets.setdefault(num // 10, []).append((rk, clean_ff14_text(rv)))

                if not option_rows or not buckets:
                    continue

                used_buckets: set[int] = set()
                sorted_bkeys = sorted(buckets.keys())
                for opt_idx, (opt_key, opt_zh_title, core_mob) in enumerate(option_rows):
                    matched_b: int | None = None
                    if core_mob:
                        for bk in sorted_bkeys:
                            if bk in used_buckets:
                                continue
                            b_text = "\n".join(v for _, v in buckets[bk])
                            if core_mob in b_text:
                                matched_b = bk
                                break
                    if matched_b is None:
                        # 跳过猎人自我介绍块后按序配对
                        remaining = [
                            bk
                            for bk in sorted_bkeys
                            if bk not in used_buckets
                            and not any("专门追捕扰乱地区治安" in v or "同盟徽章" in v for _, v in buckets[bk])
                        ]
                        if remaining:
                            matched_b = remaining[0]
                    if matched_b is None:
                        continue
                    used_buckets.add(matched_b)
                    b_line_keys = [lk for lk, _ in buckets[matched_b]]

                    h_names: dict[str, str] = {"zh-CN": opt_zh_title}
                    h_bodies: dict[str, str] = {
                        "zh-CN": "\n".join(v for _, v in buckets[matched_b] if v)
                    }
                    for loc, lmap in gl_maps.items():
                        if opt_key in lmap:
                            h_names[loc] = strip_hunt_option_prefix(clean_ff14_text(lmap[opt_key]), loc)
                        b_parts = [clean_ff14_text(lmap[lk]) for lk in b_line_keys if lk in lmap and lmap[lk]]
                        if b_parts:
                            h_bodies[loc] = "\n".join(b_parts)

                    hunt_item: dict = {
                        "id": f"hunt-{script.lower()}-{matched_b}",
                        "kind": "hunt",
                        "names": compact_i18n(h_names),
                        "body": compact_i18n(h_bodies),
                    }
                    if npc_names:
                        hunt_item["lead"] = compact_i18n(npc_names)
                    add_node_item(target_zone, hunt_item)
                    if npc_loc and npc_zone == target_zone:
                        add_node_item(npc_loc, hunt_item)
                    hunt_lore_added += 1
        finally:
            cn_exd.close()
            if gl_exd is not None:
                gl_exd.close()
    except Exception as exc:
        print(f"[warn] Hunt Scholar custom EXD extraction warning: {exc}")

    # 产地坐骑（MountTransient）与栖息伴侣生灵（CompanionTransient）五语生态考据
    _m_h, mount_by_loc = load_multilang_sheet(wb_csv, "Mount")
    _mt_h, mt_by_loc = load_multilang_sheet(wb_csv, "MountTransient")
    _c_h, comp_by_loc = load_multilang_sheet(wb_csv, "Companion")
    _ct2_h, ct2_by_loc = load_multilang_sheet(wb_csv, "CompanionTransient")

    fauna_per_node: Counter[str] = Counter()

    def attach_fauna_entries(
        prefix: str,
        name_sheets: dict[str, dict[str, list[str]]],
        trans_sheets: dict[str, dict[str, list[str]]],
    ) -> int:
        added_f = 0
        for rid, trow_zh in sorted(trans_sheets["zh-CN"].items(), key=lambda kv: int(kv[0]) if kv[0].isdigit() else 999999):
            nrow_zh = name_sheets["zh-CN"].get(rid)
            if not nrow_zh or len(nrow_zh) <= 1 or not nrow_zh[1].strip():
                continue
            if len(trow_zh) <= 2 or not trow_zh[2].strip():
                continue
            enh_zh = clean_ff14_text(trow_zh[2])
            if len(enh_zh) < 32:
                continue
            hit_nids: list[str] = []
            for pk, pnids in bgm_place_keys:
                if len(pk) >= 3 and pk in enh_zh:
                    for mn in pnids:
                        if node_by_id[mn]["tier"] in ("region", "zone", "locality") and fauna_per_node[mn] < 5 and mn not in hit_nids:
                            hit_nids.append(mn)
                    if hit_nids:
                        break
            if not hit_nids:
                continue
            f_names: dict[str, str] = {}
            f_leads: dict[str, str] = {}
            f_bodies: dict[str, str] = {}
            for loc in CLIENT_LANG_MAP:
                nr = name_sheets[loc].get(rid)
                tr = trans_sheets[loc].get(rid)
                if nr and len(nr) > 1 and nr[1]:
                    f_names[loc] = clean_ff14_text(nr[1])
                if tr and len(tr) > 2:
                    if tr[2]:
                        f_bodies[loc] = clean_ff14_text(tr[2])
                    if len(tr) > 3 and tr[3]:
                        quote_one = clean_ff14_text(tr[3]).replace("\n", " ")
                        if quote_one:
                            f_leads[loc] = quote_one
            if f_names and f_bodies:
                f_obj: dict = {
                    "id": f"{prefix}-{rid}",
                    "kind": "fauna",
                    "names": compact_i18n(f_names),
                    "body": compact_i18n(f_bodies),
                }
                if f_leads:
                    f_obj["lead"] = compact_i18n(f_leads)
                for hn in hit_nids[:2]:
                    add_node_item(hn, f_obj)
                    fauna_per_node[hn] += 1
                added_f += 1
        return added_f

    mount_added = attach_fauna_entries("mount", mount_by_loc, mt_by_loc)
    comp_added = attach_fauna_entries("comp", comp_by_loc, ct2_by_loc)

    print(
        f"[cultural-6dim] weathers={len(node_weathers)} nodes, bgm={len(node_bgm)} nodes, "
        f"polities={len(polities_by_id)} (across {len(node_polity_ids)} nodes), "
        f"fish={fish_count_added}, spear={spear_count_added}, produce={produce_count_added}, "
        f"culinary={sum(culinary_per_node.values())}, leves={sum(leve_per_node.values())}, "
        f"fates={sum(fate_per_node.values())}, hunt_folklore={hunt_lore_added}, "
        f"fauna={mount_added + comp_added}"
    )

    return {
        "nodeWeathers": node_weathers,
        "nodeBgm": node_bgm,
        "polities": polities_by_id,
        "nodePolityIds": node_polity_ids,
    }
