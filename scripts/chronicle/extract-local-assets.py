#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""只读提取「幻想」（#/ffxiv/atlas）多级地理人文图志所需的本机海图与官方六语词表数据。

安全与边界约束：
1. 对游戏客户端 sqpack、FF14DataWorkbench 快照和 ff14android 文本库完全只读。
2. 解码出的海图/区域羊皮纸图只写入 .gitignore 忽略的 local-assets/chronicle/maps/。
3. 写入 src/lib/chronicle/data/gazetteer.json 的空间树与官方人种/任务索引不含任何本机路径或私有 URL。
4. AI 不编写正式地理/气候设定长文，自定义手写说明由独立 custom-notes.json 承载。
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import struct
import zlib
from pathlib import Path

LOCALES = ("zh-CN", "en", "ja", "ko", "fr", "de")
CSV_LANG_MAP = {
    "zh-CN": "chs",
    "en": "en",
    "ja": "ja",
    "fr": "fr",
    "de": "de",
}


def ffxiv_crc32(text: str) -> int:
    return (~zlib.crc32(text.lower().encode("ascii"))) & 0xFFFFFFFF


def path_hash64(vpath: str) -> int:
    folder, filename = vpath.rsplit("/", 1)
    return (ffxiv_crc32(folder) << 32) | ffxiv_crc32(filename)


class MinimalSqPack:
    def __init__(self, sqpack_root: Path):
        self.root = sqpack_root
        if not self.root.is_dir():
            raise FileNotFoundError(f"SqPack directory not found: {self.root}")
        self.index06: dict[int, tuple[int, int, int]] = {}
        self._load_category(0x06)

    def _repo_dir(self, ex: int) -> Path:
        return self.root / ("ffxiv" if ex == 0 else f"ex{ex}")

    def _load_category(self, category: int) -> None:
        for repo_dir in sorted(self.root.iterdir()):
            if repo_dir.name == "ffxiv":
                ex = 0
            elif repo_dir.name.startswith("ex") and repo_dir.name[2:].isdigit():
                ex = int(repo_dir.name[2:])
            else:
                continue
            idx_path = repo_dir / f"{category:02x}0000.win32.index"
            if not idx_path.is_file():
                continue
            raw = idx_path.read_bytes()
            header_size = struct.unpack_from("<I", raw, 12)[0]
            _, _, data_offset, data_size = struct.unpack_from("<IIII", raw, header_size)
            for i in range(data_size // 16):
                base = data_offset + i * 16
                hash64, data = struct.unpack_from("<QI", raw, base)
                dat = (data & 0b1110) >> 1
                offset = (data & ~0xF) * 8
                self.index06[hash64] = (ex, dat, offset)

    def read_tex_mip0(self, vpath: str) -> tuple[int, int, int, bytes]:
        entry = self.index06.get(path_hash64(vpath))
        if entry is None:
            raise FileNotFoundError(f"Virtual path not in sqpack index: {vpath}")
        ex, dat, offset = entry
        dat_path = self._repo_dir(ex) / f"060000.win32.dat{dat}"
        with dat_path.open("rb") as fp:
            fp.seek(offset)
            finfo = fp.read(0x18)
            header_size, ftype, _raw_sz, _u1, _u2, num_blocks = struct.unpack_from("<IIIIII", finfo, 0)
            if ftype != 4:
                raise ValueError(f"Expected texture ftype=4 for {vpath}, got {ftype}")
            mip_table = fp.read(20 * num_blocks)
            comp_off, _comp_sz, _dec_sz, first_sub, sub_cnt = struct.unpack_from("<IIIII", mip_table, 0)
            fp.seek(offset + 0x18 + 20 * num_blocks + 2 * first_sub)
            sub_sizes = struct.unpack(f"<{sub_cnt}H", fp.read(2 * sub_cnt))
            data_base = offset + header_size
            fp.seek(data_base)
            texhdr = fp.read(0x50)
            _attrs, t_fmt, t_w, t_h, _d, _mip = struct.unpack_from("<IIHHHH", texhdr, 0)
            fp.seek(data_base + comp_off)
            out = bytearray()
            for csz in sub_sizes:
                bhdr = fp.read(0x10)
                _bh_sz, _bh_unk, b_comp, b_dec = struct.unpack_from("<IIII", bhdr, 0)
                payload = fp.read(csz - 0x10)[:b_comp]
                out.extend(zlib.decompress(payload, -15) if b_comp < b_dec else payload)
            return t_w, t_h, t_fmt, bytes(out)


def decode_dxt1_scanlines(
    w: int, h: int, data: bytes, crop_y0: int = 0, crop_y1: int | None = None
) -> tuple[int, int, bytes]:
    y1 = h if crop_y1 is None else crop_y1
    out_h = y1 - crop_y0
    bw = w // 4
    bh = h // 4
    row_stride = 1 + w * 3
    buf = bytearray(out_h * row_stride)
    mv = memoryview(data)
    unpack_block = struct.Struct("<HHI").unpack_from
    pos = 0
    for by in range(bh):
        py0 = by * 4
        if py0 + 4 <= crop_y0 or py0 >= y1:
            pos += bw * 8
            continue
        for bx in range(bw):
            c0, c1, bits = unpack_block(mv, pos)
            pos += 8
            r_0 = ((c0 >> 11) & 31) * 255 // 31
            g_0 = ((c0 >> 5) & 63) * 255 // 63
            b_0 = (c0 & 31) * 255 // 31
            r_1 = ((c1 >> 11) & 31) * 255 // 31
            g_1 = ((c1 >> 5) & 63) * 255 // 63
            b_1 = (c1 & 31) * 255 // 31
            if c0 > c1:
                pal = (
                    bytes((r_0, g_0, b_0)),
                    bytes((r_1, g_1, b_1)),
                    bytes(((2 * r_0 + r_1) // 3, (2 * g_0 + g_1) // 3, (2 * b_0 + b_1) // 3)),
                    bytes(((r_0 + 2 * r_1) // 3, (g_0 + 2 * g_1) // 3, (b_0 + 2 * b_1) // 3)),
                )
            else:
                pal = (
                    bytes((r_0, g_0, b_0)),
                    bytes((r_1, g_1, b_1)),
                    bytes(((r_0 + r_1) // 2, (g_0 + g_1) // 2, (b_0 + b_1) // 2)),
                    b"\x00\x00\x00",
                )
            x_off = bx * 12
            for row_i in range(4):
                gy = py0 + row_i
                if crop_y0 <= gy < y1:
                    r_base = (gy - crop_y0) * row_stride + 1 + x_off
                    shift = row_i * 8
                    buf[r_base : r_base + 12] = (
                        pal[(bits >> shift) & 3]
                        + pal[(bits >> (shift + 2)) & 3]
                        + pal[(bits >> (shift + 4)) & 3]
                        + pal[(bits >> (shift + 6)) & 3]
                    )
    return w, out_h, bytes(buf)


def write_png_rgb(dest: Path, w: int, h: int, scanlines: bytes) -> None:
    def chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(scanlines, level=6))
        + chunk(b"IEND", b"")
    )
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(png)


def read_csv_rows(csv_path: Path) -> tuple[list[str], list[list[str]]]:
    with csv_path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        _keys = next(reader)
        headers = next(reader)
        _types = next(reader)
        return headers, list(reader)


def get_sheet_sources(wb_csv_root: Path, dm_root: Path, sheet: str) -> list[tuple[str, Path]]:
    sources: list[tuple[str, Path]] = []
    for loc, sub in CSV_LANG_MAP.items():
        p = wb_csv_root / sub / f"{sheet}.csv"
        if not p.is_file():
            p = dm_root / "mixed" / sub / f"{sheet}.csv"
        if p.is_file():
            sources.append((loc, p))
    ko_p = dm_root / "ko" / f"{sheet}.csv"
    if ko_p.is_file():
        sources.append(("ko", ko_p))
    return sources


def load_multilang_by_col(
    wb_csv_root: Path,
    dm_root: Path,
    sheet: str,
    col_selector: str | int,
    target_ids: set[str],
) -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {tid: {} for tid in target_ids}
    for loc, path in get_sheet_sources(wb_csv_root, dm_root, sheet):
        headers, rows = read_csv_rows(path)
        if isinstance(col_selector, int):
            col_idx = col_selector
        else:
            col_idx = headers.index(col_selector) if col_selector in headers else 1
        for row in rows:
            if row and row[0] in target_ids and len(row) > col_idx and row[col_idx]:
                val = row[col_idx].replace("\r\n", " ").replace("\n", " ").strip()
                result[row[0]][loc] = val

    for _tid, names in result.items():
        fallback = names.get("zh-CN") or names.get("en") or names.get("ja") or ""
        for loc in LOCALES:
            if not names.get(loc):
                names[loc] = fallback
    return result


def discover_paths(repo_root: Path) -> tuple[Path, Path, Path, Path]:
    candidates_parent = [repo_root.parent, Path("H:/NightingaleSilenceWeb")]
    wb_root = None
    android_root = None
    for base in candidates_parent:
        if (base / "FF14DataWorkbench" / "sources.json").is_file():
            wb_root = base / "FF14DataWorkbench"
            android_root = base / "ff14android"
            break
    if wb_root is None or android_root is None:
        raise FileNotFoundError("Could not locate sibling FF14DataWorkbench / ff14android directories.")

    sources_cfg = json.loads((wb_root / "sources.json").read_text(encoding="utf-8"))
    cn_src = next(s for s in sources_cfg["sources"] if s["id"] == "cn")
    sqpack_dir = Path(cn_src["game"]) / "sqpack"
    cur_snap = json.loads((wb_root / "data" / "current.json").read_text(encoding="utf-8"))["snapshot"]
    wb_csv_root = wb_root / "data" / "snapshots" / cur_snap / "csv"
    dm_root = android_root / "data" / "imports" / "datamining"
    voice_lib_root = android_root / "data" / "generated" / "voice-library"
    return sqpack_dir, wb_csv_root, dm_root, voice_lib_root


def i18n_lit(zh: str, en: str, ja: str, ko: str, fr: str | None = None, de: str | None = None) -> dict[str, str]:
    return {
        "zh-CN": zh,
        "en": en,
        "ja": ja,
        "ko": ko,
        "fr": fr or en,
        "de": de or en,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-images", action="store_true")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    sqpack_dir, wb_csv_root, dm_root, voice_lib_root = discover_paths(repo_root)
    local_out = repo_root / "local-assets" / "chronicle"
    data_out = repo_root / "src" / "lib" / "chronicle" / "data" / "gazetteer.json"

    # 1. 需要解码落盘的全部海图与区域羊皮纸底图
    map_textures = [
        ("world01", "384", "ui/map/world/01/world01_m.tex", (587, 1459)),
        ("world04", "919", "ui/map/world/04/world04_m.tex", (463, 1585)),
        ("world02", "535", "ui/map/world/02/world02_m.tex", (448, 1600)),
        ("region08", "386", "ui/map/region/08/region08_m.tex", (0, 2048)),
        ("region10", "543", "ui/map/region/10/region10_m.tex", (0, 2048)),
        # 奥萨德与远东区域图
        ("e3f1", "371", "ui/map/e3f1/00/e3f100_m.tex", (0, 2048)),
        ("e3f2", "354", "ui/map/e3f2/00/e3f200_m.tex", (0, 2048)),
        ("e3f3", "372", "ui/map/e3f3/00/e3f300_m.tex", (0, 2048)),
        ("e3ea", "379", "ui/map/e3ea/00/e3ea00_m.tex", (0, 2048)),
        ("e3t1", "370", "ui/map/e3t1/00/e3t100_m.tex", (0, 2048)),
        # 达尔马斯卡与博兹雅毗邻区域图
        ("z3r1", "422", "ui/map/z3r1/01/z3r101_m.tex", (0, 2048)),
        ("z3r2", "499", "ui/map/z3r2/01/z3r201_m.tex", (0, 2048)),
        ("z3r3", "512", "ui/map/z3r3/01/z3r301_m.tex", (0, 2048)),
        ("n4b4", "606", "ui/map/n4b4/01/n4b401_m.tex", (0, 2048)),
        ("n4b6", "665", "ui/map/n4b6/01/n4b601_m.tex", (0, 2048)),
        # 第一世界诺弗兰特 8 大区域羊皮纸图
        ("n4t1", "497", "ui/map/n4t1/00/n4t100_m.tex", (0, 2048)),
        ("n4t2", "498", "ui/map/n4t2/01/n4t201_m.tex", (0, 2048)),
        ("n4f1", "491", "ui/map/n4f1/00/n4f100_m.tex", (0, 2048)),
        ("n4f2", "492", "ui/map/n4f2/00/n4f200_m.tex", (0, 2048)),
        ("n4f3", "493", "ui/map/n4f3/00/n4f300_m.tex", (0, 2048)),
        ("n4f4", "494", "ui/map/n4f4/00/n4f400_m.tex", (0, 2048)),
        ("n4f5", "495", "ui/map/n4f5/00/n4f500_m.tex", (0, 2048)),
        ("n4f6", "496", "ui/map/n4f6/00/n4f600_m.tex", (0, 2048)),
    ]

    map_headers, map_rows_raw = read_csv_rows(wb_csv_root / "chs" / "Map.csv")
    m_idx = {h: i for i, h in enumerate(map_headers) if h}
    map_by_row: dict[str, list[str]] = {r[0]: r for r in map_rows_raw if r}
    # 核对 z3r2/01 实际 Map 行号
    for r in map_rows_raw:
        if r and r[m_idx["Id"]] == "z3r2/01":
            map_textures = [
                (mid, r[0] if mid == "z3r2" else mrow, vp, cy)
                for (mid, mrow, vp, cy) in map_textures
            ]
            break

    if not args.skip_images:
        sq = MinimalSqPack(sqpack_dir)
        for mid, _mrow, vpath, (y0, y1) in map_textures:
            dest = local_out / "maps" / f"{mid}.png"
            if dest.is_file():
                continue
            w, h, fmt, raw = sq.read_tex_mip0(vpath)
            if fmt != 0x3420:
                raise ValueError(f"Unexpected texture format 0x{fmt:x} for {vpath}")
            cw, ch, scan = decode_dxt1_scanlines(w, h, raw, y0, y1)
            write_png_rgb(dest, cw, ch, scan)
            print(f"[map] {mid:<8} <- {vpath} ({cw}x{ch})")

    maps_out = [
        {
            "id": mid,
            "file": f"maps/{mid}.png",
            "width": 2048,
            "height": y1 - y0,
        }
        for (mid, _mrow, _vp, (y0, y1)) in map_textures
    ]

    # 2. 提取官方八大种族 + 十六部族 + 友好部族六语词典
    race_ids = {str(i) for i in range(1, 9)}
    tribe_ids = {str(i) for i in range(1, 17)}
    bt_ids = {str(i) for i in range(1, 21)}

    races_i18n = load_multilang_by_col(wb_csv_root, dm_root, "Race", "Masculine", race_ids)
    tribes_i18n = load_multilang_by_col(wb_csv_root, dm_root, "Tribe", "Masculine", tribe_ids)

    # BeastTribe 名称在不同源表表头位置不一，统一按简中第 12 列含种族名的前缀提取或查 Name 列
    bt_i18n: dict[str, dict[str, str]] = {bid: {} for bid in bt_ids}
    for loc, path in get_sheet_sources(wb_csv_root, dm_root, "BeastTribe"):
        bh, brows = read_csv_rows(path)
        # 找首个在 row=12 (仙子族/Pixie/ピクシー) 非纯数字/布尔的文本列
        sample_row = next((r for r in brows if r and r[0] == "12"), None)
        text_col = 12
        if sample_row:
            for ci, cell in enumerate(sample_row):
                if ci > 0 and cell and cell not in ("True", "False") and not cell.isdigit():
                    text_col = ci
                    break
        for row in brows:
            if row and row[0] in bt_ids and len(row) > text_col and row[text_col]:
                val = row[text_col].split("：")[0].split(":")[0].strip()
                bt_i18n[row[0]][loc] = val
    for _bid, names in bt_i18n.items():
        fb = names.get("zh-CN") or names.get("en") or ""
        for loc in LOCALES:
            if not names.get(loc):
                names[loc] = fb

    peoples_dict: dict[str, dict] = {}
    race_to_tribes = {
        "1": ("1", "2"),
        "2": ("3", "4"),
        "3": ("5", "6"),
        "4": ("7", "8"),
        "5": ("9", "10"),
        "6": ("11", "12"),
        "7": ("13", "14"),
        "8": ("15", "16"),
    }
    for rid, (t1, t2) in race_to_tribes.items():
        peoples_dict[f"race-{rid}"] = {"id": f"race-{rid}", "kind": "race", "names": races_i18n[rid]}
        for tid in (t1, t2):
            combined = {}
            for loc in LOCALES:
                sep = " · "
                combined[loc] = f"{races_i18n[rid][loc]}{sep}{tribes_i18n[tid][loc]}"
            peoples_dict[f"tribe-{tid}"] = {"id": f"tribe-{tid}", "kind": "clan", "names": combined}

    for bid in sorted(bt_ids, key=int):
        peoples_dict[f"bt-{bid}"] = {"id": f"bt-{bid}", "kind": "kin", "names": bt_i18n[bid]}

    # 补充第一世界等常见人文族群官方译名标签
    extra_peoples = {
        "kin-nights-blessed": i18n_lit("夜之民", "The Night's Blessed", "夜の民", "밤의 주민"),
        "kin-nu-mou": i18n_lit("恩莫族", "Nu Mou", "ン・モゥ族", "은모우족"),
        "kin-fuath": i18n_lit("水妖族", "Fuath", "フーア族", "푸아족"),
        "kin-amaro": i18n_lit("阿马罗", "Amaro", "アマロ", "아마로"),
        "kin-ondos": i18n_lit("昂朵族", "Ondo", "オンド族", "온도족"),
        "kin-ancients": i18n_lit("古代人", "Ancients", "古代人", "고대인"),
    }
    for pid, pnames in extra_peoples.items():
        peoples_dict[pid] = {"id": pid, "kind": "kin", "names": pnames}

    # 3. 建立简中地名 -> PlaceName RowId 反查，以及读取 MapMarker / Level / Quest
    _ph, prows_chs = read_csv_rows(wb_csv_root / "chs" / "PlaceName.csv")
    zh_to_place_id: dict[str, str] = {}
    for r in prows_chs:
        if r and len(r) > 1 and r[1] and r[1] not in zh_to_place_id:
            zh_to_place_id[r[1]] = r[0]

    mm_headers, mm_rows_raw = read_csv_rows(wb_csv_root / "chs" / "MapMarker.csv")
    mm_idx = {h: i for i, h in enumerate(mm_headers) if h}

    lv_headers, lv_rows_raw = read_csv_rows(wb_csv_root / "chs" / "Level.csv")
    lv_idx = {h: i for i, h in enumerate(lv_headers) if h}
    level_by_id: dict[str, list[str]] = {r[0]: r for r in lv_rows_raw if r}

    # 读取 ff14android 已校对六语过场剧本（按任务中文名聚合，仅作展开任务详情时的文字佐证）
    reader_path = voice_lib_root / "wiki-publication" / "reader.json"
    quest_dialogues: dict[str, list[dict]] = {}
    if reader_path.is_file():
        reader_data = json.loads(reader_path.read_text(encoding="utf-8"))
        for _zh_char, char_cats in reader_data.get("rows", {}).items():
            for line in char_cats.get("story", []):
                scenes = line.get("scenes") or []
                if not scenes or len(scenes[0]) < 2:
                    continue
                q_zh = scenes[0][0]
                texts = line.get("text") or []
                if len(texts) < 6:
                    continue
                norm = [
                    (t[0] if isinstance(t, list) and t else (t if isinstance(t, str) else "")).replace("\r\n", "\n").strip()
                    for t in texts[:6]
                ]
                if not norm[0] or len(norm[0]) > 130:
                    continue
                arr = quest_dialogues.setdefault(q_zh, [])
                if len(arr) >= 4:
                    continue
                arr.append(
                    {
                        "speaker": line.get("actor") or _zh_char,
                        "lines": {
                            "zh-CN": norm[0],
                            "ja": norm[1] or norm[0],
                            "en": norm[2] or norm[0],
                            "de": norm[3] or norm[2] or norm[0],
                            "fr": norm[4] or norm[2] or norm[0],
                            "ko": norm[5] or norm[0],
                        },
                    }
                )

    # 4. 构建详细区域地图（zone）与其内部聚落（locality），以及按坐标就近归属的相关任务
    zone_configs = [
        # (nodeId, parentId, mapId, mapRow, pinOnParent(xPct,yPct), peoples[])
        # 达尔马斯卡下属详细区域
        ("rabanastre", "dalmasca", "z3r1", "422", (69.8, 76.2), ["tribe-1", "tribe-15", "tribe-16"]),
        ("golmore", "dalmasca", "z3r3", "512", (66.4, 73.2), ["tribe-15", "tribe-16"]),
        ("ridorana", "dalmasca", "z3r2", next(m[1] for m in map_textures if m[0] == "z3r2"), (73.4, 80.5), ["tribe-1"]),
        # 奥萨德次大陆其他详细区域
        ("azim-steppe", "othard", "e3f3", "372", (69.2, 34.5), ["tribe-11"]),
        ("yanxia", "othard", "e3f2", "354", (76.2, 53.8), ["tribe-1", "tribe-12", "bt-11", "bt-9"]),
        ("doman-enclave", "othard", "e3ea", "379", (78.4, 51.5), ["tribe-1", "tribe-12"]),
        ("ruby-sea", "othard", "e3f1", "371", (83.2, 54.0), ["tribe-1", "tribe-12", "bt-9"]),
        # 远东之国详细区域
        ("kugane", "hingashi", "e3t1", "370", (86.4, 59.8), ["tribe-1", "tribe-12", "tribe-5"]),
        # 伊尔萨巴德南境 / 博兹雅详细区域
        ("bozja", "ilsabard", "n4b4", "606", (51.5, 62.5), ["tribe-13", "tribe-14", "tribe-1"]),
        ("zadnor", "ilsabard", "n4b6", "665", (54.2, 59.2), ["tribe-13", "tribe-14", "tribe-1"]),
        # 第一世界·诺弗兰特 8 大区域
        ("crystarium", "first-world", "n4t1", "497", (52.8, 57.5), ["race-1", "race-2", "race-4", "race-7", "race-8"]),
        ("eulmore", "first-world", "n4t2", "498", (24.5, 74.0), ["race-1", "race-2", "race-4", "bt-14"]),
        ("lakeland", "first-world", "n4f1", "491", (45.8, 47.2), ["race-2", "race-1"]),
        ("kholusia", "first-world", "n4f2", "492", (29.8, 57.2), ["race-1", "bt-14"]),
        ("amh-araeng", "first-world", "n4f3", "493", (49.5, 72.5), ["race-1", "race-4", "bt-13"]),
        ("il-mheg", "first-world", "n4f4", "494", (41.2, 29.5), ["bt-12", "kin-nu-mou", "kin-fuath", "kin-amaro"]),
        ("raktika", "first-world", "n4f5", "495", (59.8, 34.5), ["race-8", "kin-nights-blessed", "race-7"]),
        ("tempest", "first-world", "n4f6", "496", (50.0, 86.2), ["kin-ondos", "kin-ancients"]),
    ]

    map_row_to_zone_node: dict[str, str] = {cfg[3]: cfg[0] for cfg in zone_configs}
    # 补充多子层映射（如拉巴纳斯塔/瓯博讷/游末邦的多张子图归入同一区域节点）
    extra_map_rows = {
        "423": "rabanastre",
        "424": "rabanastre",
        "513": "golmore",
        "514": "golmore",
        "554": "eulmore",
        "555": "eulmore",
        "437": "doman-enclave",
        "463": "doman-enclave",
        "672": "zadnor",
    }
    map_row_to_zone_node.update(extra_map_rows)

    needed_place_ids: set[str] = set()
    for zh_key in ("三大洲", "海德林", "第一世界", "诺弗兰特", "奥萨德", "达尔马斯卡", "伊尔萨巴德", "远东之国", "北洋地域", "艾欧泽亚", "图拉尔", "尤卡图拉尔", "萨卡图拉尔"):
        if zh_key in zh_to_place_id:
            needed_place_ids.add(zh_to_place_id[zh_key])

    zone_localities: dict[str, list[dict]] = {}
    for node_id, _parent_id, map_id, mrow_id, _pin, zone_peoples in zone_configs:
        mrow = map_by_row[mrow_id]
        if mrow[m_idx["PlaceName"]] != "0":
            needed_place_ids.add(mrow[m_idx["PlaceName"]])
        mr = mrow[m_idx["MapMarkerRange"]]
        locs: list[dict] = []
        seen_pids: set[str] = set()
        if mr and mr != "0":
            for mm in mm_rows_raw:
                if not mm or not mm[0].startswith(mr + "."):
                    continue
                x = int(mm[mm_idx["X"]])
                y = int(mm[mm_idx["Y"]])
                pid = mm[mm_idx["PlaceName{Subtext}"]]
                dtype = mm[mm_idx["Data{Type}"]]
                icon = int(mm[mm_idx["Icon"]] or "0")
                if (x == 0 and y == 0) or not pid or pid == "0" or pid in seen_pids:
                    continue
                # 排除跨区出口箭头，只保留本区域内部聚落、部族驻地与地标
                if dtype == "1":
                    continue
                if icon not in (0, 60453):
                    continue
                x_pct = round((x / 2048.0) * 100.0, 2)
                y_pct = round((y / 2048.0) * 100.0, 2)
                if not (4.0 <= x_pct <= 96.0 and 4.0 <= y_pct <= 96.0):
                    continue
                seen_pids.add(pid)
                needed_place_ids.add(pid)
                locs.append(
                    {
                        "id": f"loc-{node_id}-{pid}",
                        "parentId": node_id,
                        "mapId": map_id,
                        "placeId": pid,
                        "xPct": x_pct,
                        "yPct": y_pct,
                        "isSettlement": icon == 60453,
                        "peoples": zone_peoples[:2],
                    }
                )
        zone_localities[node_id] = locs[:14]

    place_names_i18n = load_multilang_by_col(wb_csv_root, dm_root, "PlaceName", "Name", needed_place_ids)

    def place_i18n_or(zh_key: str, fallback: dict[str, str]) -> dict[str, str]:
        pid = zh_to_place_id.get(zh_key)
        if pid and pid in place_names_i18n:
            return place_names_i18n[pid]
        return fallback

    # 5. 扫描 Quest.csv，将官方任务关联到对应详细区域（及最近的内部聚落）与专题邦国（如达尔马斯卡）
    q_headers, q_rows_raw = read_csv_rows(wb_csv_root / "chs" / "Quest.csv")
    q_idx = {h: i for i, h in enumerate(q_headers) if h}

    zone_quest_candidates: dict[str, list[tuple[int, str, str, str, int, float | None, float | None]]] = {}
    special_dalmasca_quests: dict[str, list[str]] = {
        "dalmasca": ["68539", "68540", "68625", "68628", "68723", "68724", "68725"],
        "rabanastre": ["68539", "68540", "68625"],
        "ridorana": ["68626", "68627", "68628"],
        "golmore": ["68723", "68724", "68725"],
        "bozja": ["69370", "69371", "69372"],
        "zadnor": ["69632"],
    }
    special_qids = {qid for qlist in special_dalmasca_quests.values() for qid in qlist}

    raw_quest_meta: dict[str, tuple[str, str, int, str | None, float | None, float | None]] = {}
    for r in q_rows_raw:
        if len(r) <= q_idx["Issuer{Location}"]:
            continue
        qid = r[0]
        qname = r[q_idx["Name"]]
        qcode = r[q_idx["Id"]]
        if not qname:
            continue
        qlvl = int(r[q_idx["ClassJobLevel[0]"]] or "1")
        loc_id = r[q_idx["Issuer{Location}"]]
        lv_row = level_by_id.get(loc_id)
        znode = None
        xp = None
        yp = None
        if lv_row:
            mrow_id = lv_row[lv_idx["Map"]]
            znode = map_row_to_zone_node.get(mrow_id)
            if znode and mrow_id in map_by_row:
                mrow = map_by_row[mrow_id]
                sf = float(mrow[m_idx["SizeFactor"]] or "100") / 100.0
                ox = float(mrow[m_idx["Offset{X}"]] or "0")
                oy = float(mrow[m_idx["Offset{Y}"]] or "0")
                wx = float(lv_row[lv_idx["X"]])
                wz = float(lv_row[lv_idx["Z"]])
                xp = round(max(2.0, min(98.0, ((1024.0 + (wx + ox) * sf) / 2048.0) * 100.0)), 2)
                yp = round(max(2.0, min(98.0, ((1024.0 + (wz + oy) * sf) / 2048.0) * 100.0)), 2)

        if qid in special_qids or znode:
            raw_quest_meta[qid] = (qname, qcode, qlvl, znode, xp, yp)
            if znode:
                # 优先排有过场剧本或主线/编年史编码的任务
                has_dlg = 1 if qname in quest_dialogues else 0
                is_main_or_chron = 1 if re.match(r"^(Stm|Luc| Akt|Hea|Ex)", qcode) else 0
                priority = has_dlg * 100 + is_main_or_chron * 50 + qlvl
                zone_quest_candidates.setdefault(znode, []).append((priority, qid, qname, qcode, qlvl, xp, yp))

    selected_quest_ids: set[str] = set(special_qids & set(raw_quest_meta.keys()))
    node_quest_ids: dict[str, list[str]] = {
        k: [qid for qid in v if qid in raw_quest_meta] for k, v in special_dalmasca_quests.items()
    }

    for znode, cands in zone_quest_candidates.items():
        cands.sort(key=lambda x: (-x[0], int(x[1])))
        picked = [item[1] for item in cands[:10]]
        existing = node_quest_ids.setdefault(znode, [])
        for qid in picked:
            if qid not in existing:
                existing.append(qid)
            selected_quest_ids.add(qid)

        # 同时按距离把该区域的任务分配给最近的内部聚落（<= 18% 画幅半径）
        locs = zone_localities.get(znode, [])
        for item in cands[:28]:
            _prio, qid, _qn, _qc, _ql, qx, qy = item
            if qx is None or qy is None or not locs:
                continue
            nearest = min(locs, key=lambda lc: math.hypot(lc["xPct"] - qx, lc["yPct"] - qy))
            if math.hypot(nearest["xPct"] - qx, nearest["yPct"] - qy) <= 18.0:
                l_arr = node_quest_ids.setdefault(nearest["id"], [])
                if len(l_arr) < 5 and qid not in l_arr:
                    l_arr.append(qid)
                    selected_quest_ids.add(qid)

    quest_names_i18n = load_multilang_by_col(wb_csv_root, dm_root, "Quest", "Name", selected_quest_ids)
    quests_dict: dict[str, dict] = {}
    for qid in sorted(selected_quest_ids, key=int):
        qname_zh, qcode, qlvl, znode, xp, yp = raw_quest_meta[qid]
        quests_dict[qid] = {
            "id": int(qid),
            "code": qcode,
            "level": qlvl,
            "zoneId": znode,
            "xPct": xp,
            "yPct": yp,
            "names": quest_names_i18n[qid],
            "dialogues": quest_dialogues.get(qname_zh, []),
        }

    # 6. 组装统一多级地理树（L1 世界图卷 -> L2 次大陆 -> L3 邦国/地区 -> L4 详细区域 -> L5 聚落）
    nodes_out: list[dict] = [
        # === 顶层三大图卷根 ===
        {
            "id": "three-continents",
            "parentId": None,
            "tier": "world",
            "mapId": "world01",
            "pin": None,
            "focus": {"xPct": 50.0, "yPct": 50.0, "scale": 1.0},
            "names": place_i18n_or("三大洲", i18n_lit("三大洲", "The Three Great Continents", "三大州", "삼대주")),
            "peoples": [f"race-{i}" for i in range(1, 9)],
            "questIds": [],
        },
        {
            "id": "hydaelyn",
            "parentId": None,
            "tier": "world",
            "mapId": "world04",
            "pin": None,
            "focus": {"xPct": 50.0, "yPct": 50.0, "scale": 1.0},
            "names": place_i18n_or("海德林", i18n_lit("海德林", "Hydaelyn", "ハイデリン", "하이델린")),
            "peoples": [f"race-{i}" for i in range(1, 9)],
            "questIds": [],
        },
        {
            "id": "first-world",
            "parentId": None,
            "tier": "world",
            "mapId": "world02",
            "pin": None,
            "focus": {"xPct": 50.0, "yPct": 50.0, "scale": 1.0},
            "names": place_i18n_or("第一世界", i18n_lit("第一世界", "The First", "第一世界", "제1세계")),
            "peoples": ["race-1", "race-2", "bt-14", "race-4", "race-7", "race-8", "bt-12", "kin-nu-mou"],
            "questIds": [],
        },
        # === 三大洲下辖次大陆（L2） ===
        {
            "id": "aldenard",
            "parentId": "three-continents",
            "tier": "continent",
            "mapId": "world01",
            "pin": {"xPct": 22.0, "yPct": 68.5},
            "focus": {"xPct": 22.0, "yPct": 66.0, "scale": 2.15},
            "names": i18n_lit("阿尔迪纳德次大陆", "Aldenard", "アルデナード小大陸", "알데나드 소대륙"),
            "peoples": ["tribe-1", "tribe-2", "tribe-3", "tribe-5", "tribe-6", "tribe-7", "tribe-8", "tribe-9", "tribe-10"],
            "questIds": [],
        },
        {
            "id": "northern-empty",
            "parentId": "three-continents",
            "tier": "continent",
            "mapId": "world01",
            "pin": {"xPct": 9.2, "yPct": 37.5},
            "focus": {"xPct": 11.5, "yPct": 38.0, "scale": 2.6},
            "names": place_i18n_or("北洋地域", i18n_lit("北洋地域", "The Northern Empty", "北洋地域", "북양 지역")),
            "peoples": ["tribe-1", "tribe-3", "tribe-9"],
            "questIds": [],
        },
        {
            "id": "ilsabard",
            "parentId": "three-continents",
            "tier": "continent",
            "mapId": "world01",
            "pin": {"xPct": 47.0, "yPct": 44.5},
            "focus": {"xPct": 49.0, "yPct": 54.0, "scale": 1.95},
            "names": place_i18n_or("伊尔萨巴德", i18n_lit("伊尔萨巴德大陆", "Ilsabard", "イルサバード大陸", "일사바드 대륙")),
            "peoples": ["tribe-1", "tribe-13", "tribe-14", "bt-10", "bt-15"],
            "questIds": node_quest_ids.get("bozja", [])[:3],
        },
        {
            "id": "othard",
            "parentId": "three-continents",
            "tier": "continent",
            "mapId": "world01",
            "pin": {"xPct": 72.8, "yPct": 51.5},
            "focus": {"xPct": 72.5, "yPct": 56.0, "scale": 2.05},
            "names": i18n_lit("奥萨德次大陆", "Othard", "オサード小大陸", "오사드 소대륙"),
            "peoples": ["tribe-1", "tribe-11", "tribe-12", "tribe-15", "tribe-16", "bt-9", "bt-11"],
            "questIds": ["68166", "68677", "68540", "68723"],
        },
        {
            "id": "hingashi",
            "parentId": "three-continents",
            "tier": "continent",
            "mapId": "world01",
            "pin": {"xPct": 88.5, "yPct": 56.2},
            "focus": {"xPct": 87.5, "yPct": 58.0, "scale": 2.65},
            "names": place_i18n_or("远东之国", i18n_lit("远东之国", "Hingashi", "ひんがしの国", "동방 나라")),
            "peoples": ["tribe-1", "tribe-12", "tribe-5"],
            "questIds": node_quest_ids.get("kugane", [])[:4],
        },
        # === 全海德林图卷（world04）下辖大洲入口 ===
        {
            "id": "tural",
            "parentId": "hydaelyn",
            "tier": "continent",
            "mapId": "world04",
            "pin": {"xPct": 17.5, "yPct": 49.5},
            "focus": {"xPct": 18.5, "yPct": 50.0, "scale": 2.2},
            "names": place_i18n_or("图拉尔", i18n_lit("图拉尔大陆", "Tural", "トラル大陸", "투랄 대륙")),
            "peoples": ["race-1", "race-7", "race-4", "bt-18", "bt-19", "bt-20"],
            "questIds": [],
        },
        {
            "id": "hydaelyn-three-continents",
            "parentId": "hydaelyn",
            "tier": "continent",
            "mapId": "world04",
            "pin": {"xPct": 57.5, "yPct": 41.5},
            "focus": {"xPct": 59.0, "yPct": 44.0, "scale": 1.85},
            "names": place_i18n_or("三大洲", i18n_lit("三大洲", "The Three Great Continents", "三大州", "삼대주")),
            "peoples": [f"race-{i}" for i in range(1, 9)],
            "questIds": [],
            "jumpNodeId": "three-continents",
        },
        # === 奥萨德次大陆下辖：达尔马斯卡（L3 邦国/地理区，同图进一步推镜聚焦南境） ===
        {
            "id": "dalmasca",
            "parentId": "othard",
            "tier": "region",
            "mapId": "world01",
            "pin": {"xPct": 70.0, "yPct": 75.8},
            "focus": {"xPct": 70.2, "yPct": 75.5, "scale": 3.15},
            "names": place_i18n_or("达尔马斯卡", i18n_lit("达尔马斯卡", "Dalmasca", "ダルマスカ", "달마스카")),
            "peoples": ["tribe-1", "tribe-15", "tribe-16"],
            "questIds": node_quest_ids.get("dalmasca", []),
        },
    ]

    # 追加全部 L3/L4 详细区域节点及其内部 L5 聚落节点
    for node_id, parent_id, map_id, mrow_id, (px, py), zone_peoples in zone_configs:
        mrow = map_by_row[mrow_id]
        pid = mrow[m_idx["PlaceName"]]
        z_qids = [qid for qid in node_quest_ids.get(node_id, []) if qid in quests_dict]
        nodes_out.append(
            {
                "id": node_id,
                "parentId": parent_id,
                "tier": "zone",
                "mapId": map_id,
                "pin": {"xPct": px, "yPct": py},
                "focus": {"xPct": 50.0, "yPct": 50.0, "scale": 1.0},
                "names": place_names_i18n[pid],
                "peoples": zone_peoples,
                "questIds": z_qids,
            }
        )
        for loc in zone_localities.get(node_id, []):
            l_qids = [qid for qid in node_quest_ids.get(loc["id"], []) if qid in quests_dict]
            nodes_out.append(
                {
                    "id": loc["id"],
                    "parentId": node_id,
                    "tier": "locality",
                    "mapId": map_id,
                    "pin": {"xPct": loc["xPct"], "yPct": loc["yPct"]},
                    "focus": {"xPct": loc["xPct"], "yPct": loc["yPct"], "scale": 2.15},
                    "isSettlement": loc["isSettlement"],
                    "names": place_names_i18n[loc["placeId"]],
                    "peoples": loc["peoples"],
                    "questIds": l_qids,
                }
            )

    # 过滤掉不存在于 quests_dict 的父级引用 ID
    for nd in nodes_out:
        nd["questIds"] = [int(q) for q in nd["questIds"] if str(q) in quests_dict]

    payload = {
        "schemaVersion": 2,
        "rootIds": ["three-continents", "hydaelyn", "first-world"],
        "maps": maps_out,
        "peoples": list(peoples_dict.values()),
        "nodes": nodes_out,
        "quests": list(quests_dict.values()),
    }
    data_out.parent.mkdir(parents=True, exist_ok=True)
    data_out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"[done] maps={len(maps_out)}, peoples={len(peoples_dict)}, "
        f"nodes={len(nodes_out)}, quests={len(quests_dict)} -> {data_out.relative_to(repo_root)}"
    )


if __name__ == "__main__":
    main()
