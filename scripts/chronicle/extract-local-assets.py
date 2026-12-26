#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""只读提取「幻想」（#/ffxiv/atlas）全大陆·全地域多级地理人文图志所需的本机海图与官方六语词表数据。

多级下钻规则：
1. 若目标层级在客户端拥有独立地图纹理（如 region00 拉诺西亚、region08 奥萨德、s1f1 中拉诺西亚等），直接切换为该 2048x2048 详细羊皮纸地图。
2. 若目标层级无独立总图（如阿尔迪纳德次大陆、图拉尔大陆、达尔马斯卡、具体村落聚落），在所属父海图上平滑放大推镜聚焦，并浮现下一级地区锚点。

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
    pal_cache: dict[tuple[int, int], tuple[bytes, bytes, bytes, bytes, bytes]] = {}
    pos = 0

    for by in range(bh):
        py0 = by * 4
        if py0 + 4 <= crop_y0 or py0 >= y1:
            pos += bw * 8
            continue
        for bx in range(bw):
            c0, c1, bits = unpack_block(mv, pos)
            pos += 8
            key = (c0, c1)
            pal = pal_cache.get(key)
            if pal is None:
                r_0 = ((c0 >> 11) & 31) * 255 // 31
                g_0 = ((c0 >> 5) & 63) * 255 // 63
                b_0 = (c0 & 31) * 255 // 31
                r_1 = ((c1 >> 11) & 31) * 255 // 31
                g_1 = ((c1 >> 5) & 63) * 255 // 63
                b_1 = (c1 & 31) * 255 // 31
                p0 = bytes((r_0, g_0, b_0))
                p1 = bytes((r_1, g_1, b_1))
                if c0 > c1:
                    p2 = bytes(((2 * r_0 + r_1) // 3, (2 * g_0 + g_1) // 3, (2 * b_0 + b_1) // 3))
                    p3 = bytes(((r_0 + 2 * r_1) // 3, (g_0 + 2 * g_1) // 3, (b_0 + 2 * b_1) // 3))
                else:
                    p2 = bytes(((r_0 + r_1) // 2, (g_0 + g_1) // 2, (b_0 + b_1) // 2))
                    p3 = b"\x00\x00\x00"
                pal = (p0, p1, p2, p3, p0 * 4)
                if len(pal_cache) > 16384:
                    pal_cache.clear()
                pal_cache[key] = pal

            x_off = bx * 12
            if bits == 0:
                solid_row = pal[4]
                for row_i in range(4):
                    gy = py0 + row_i
                    if crop_y0 <= gy < y1:
                        r_base = (gy - crop_y0) * row_stride + 1 + x_off
                        buf[r_base : r_base + 12] = solid_row
                continue

            for row_i in range(4):
                gy = py0 + row_i
                if crop_y0 <= gy < y1:
                    r_base = (gy - crop_y0) * row_stride + 1 + x_off
                    rb = (bits >> (row_i * 8)) & 0xFF
                    if rb == 0:
                        buf[r_base : r_base + 12] = pal[4]
                    else:
                        buf[r_base : r_base + 12] = (
                            pal[rb & 3]
                            + pal[(rb >> 2) & 3]
                            + pal[(rb >> 4) & 3]
                            + pal[(rb >> 6) & 3]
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
        + chunk(b"IDAT", zlib.compress(scanlines, level=5))
        + chunk(b"IEND", b"")
    )
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(png)


def write_png_rgba(dest: Path, w: int, h: int, scanlines: bytes) -> None:
    def chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(scanlines, level=6))
        + chunk(b"IEND", b"")
    )
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(png)


def decode_rgba_pixels(w: int, h: int, fmt: int, data: bytes) -> bytearray:
    """将 0x1450 (BGRA8888) 或 0x3431 (DXT5) 解码为紧密 RGBA 字节缓冲 (w * h * 4)。"""
    mv = memoryview(data)
    if fmt == 0x1450:
        buf = bytearray(mv[: w * h * 4])
        buf[0::4], buf[2::4] = buf[2::4], buf[0::4]
        return buf
    if fmt == 0x3431:
        bw, bh = w // 4, h // 4
        buf = bytearray(w * h * 4)
        pos = 0
        for by in range(bh):
            for bx in range(bw):
                a0, a1 = mv[pos], mv[pos + 1]
                abits = int.from_bytes(mv[pos + 2 : pos + 8], "little")
                c0, c1, cbits = struct.unpack_from("<HHI", mv, pos + 8)
                pos += 16
                if a0 > a1:
                    apal = (
                        a0, a1,
                        (6 * a0 + a1) // 7, (5 * a0 + 2 * a1) // 7,
                        (4 * a0 + 3 * a1) // 7, (3 * a0 + 4 * a1) // 7,
                        (2 * a0 + 5 * a1) // 7, (a0 + 6 * a1) // 7,
                    )
                else:
                    apal = (
                        a0, a1,
                        (4 * a0 + a1) // 5, (3 * a0 + 2 * a1) // 5,
                        (2 * a0 + 3 * a1) // 5, (a0 + 4 * a1) // 5,
                        0, 255,
                    )
                r0 = ((c0 >> 11) & 31) * 255 // 31
                g0 = ((c0 >> 5) & 63) * 255 // 63
                b0 = (c0 & 31) * 255 // 31
                r1 = ((c1 >> 11) & 31) * 255 // 31
                g1 = ((c1 >> 5) & 63) * 255 // 63
                b1 = (c1 & 31) * 255 // 31
                cpal = (
                    (r0, g0, b0),
                    (r1, g1, b1),
                    ((2 * r0 + r1) // 3, (2 * g0 + g1) // 3, (2 * b0 + b1) // 3),
                    ((r0 + 2 * r1) // 3, (g0 + 2 * g1) // 3, (b0 + 2 * b1) // 3),
                )
                for ry in range(4):
                    gy = by * 4 + ry
                    for rx in range(4):
                        gx = bx * 4 + rx
                        pi = ry * 4 + rx
                        a = apal[(abits >> (3 * pi)) & 7]
                        r, g, b = cpal[(cbits >> (2 * pi)) & 3]
                        off = (gy * w + gx) * 4
                        buf[off : off + 4] = bytes((r, g, b, a))
        return buf
    raise ValueError(f"Unsupported RGBA texture format: 0x{fmt:x}")


def crop_rgba_raw(
    w: int, rgba: bytearray, rect: tuple[int, int, int, int] | None = None
) -> tuple[int, int, bytearray]:
    total_h = len(rgba) // (w * 4)
    x0, y0, x1, y1 = rect if rect is not None else (0, 0, w, total_h)
    cw, ch = x1 - x0, y1 - y0
    out = bytearray(cw * ch * 4)
    for ry in range(ch):
        src_off = ((y0 + ry) * w + x0) * 4
        dst_off = ry * cw * 4
        out[dst_off : dst_off + cw * 4] = rgba[src_off : src_off + cw * 4]
    return cw, ch, out


def rgba_to_scanlines(cw: int, ch: int, buf: bytearray) -> bytes:
    stride = 1 + cw * 4
    out = bytearray(ch * stride)
    for ry in range(ch):
        out[ry * stride + 1 : (ry + 1) * stride] = buf[ry * cw * 4 : (ry + 1) * cw * 4]
    return bytes(out)


def isolate_corner_component(cw: int, ch: int, buf: bytearray, anchor: str) -> None:
    """仅保留与外角框相连的 8-连通非透明像素，剔除 ULD 图集 L 型空腔内拼接的邻近切片碎片。"""
    visited = bytearray(cw * ch)
    queue: list[int] = []
    for y in range(ch):
        for x in range(cw):
            on_seed = (x < 14 or y < 14) if anchor == "tl" else (x < 14 or y >= ch - 14)
            if not on_seed:
                continue
            idx = y * cw + x
            if buf[idx * 4 + 3] > 0 and not visited[idx]:
                visited[idx] = 1
                queue.append(idx)

    head = 0
    while head < len(queue):
        cur = queue[head]
        head += 1
        cx, cy = cur % cw, cur // cw
        for ny in range(max(0, cy - 1), min(ch, cy + 2)):
            for nx in range(max(0, cx - 1), min(cw, cx + 2)):
                nidx = ny * cw + nx
                if not visited[nidx] and buf[nidx * 4 + 3] > 0:
                    visited[nidx] = 1
                    queue.append(nidx)

    for idx in range(cw * ch):
        if not visited[idx]:
            buf[idx * 4 : idx * 4 + 4] = b"\x00\x00\x00\x00"


def backfill_gold_button_plate(cw: int, ch: int, buf: bytearray) -> None:
    """为透明内芯的 FF14 窗口关闭按钮补齐游戏内底层金属拉丝金底板，保留原生立体金框与外阴影。"""
    pad = 3
    rad = 8
    for y in range(pad, ch - pad):
        for x in range(pad, cw - pad):
            dx = 0
            if x < pad + rad:
                dx = (pad + rad) - x
            elif x > (cw - 1 - pad - rad):
                dx = x - (cw - 1 - pad - rad)
            dy = 0
            if y < pad + rad:
                dy = (pad + rad) - y
            elif y > (ch - 1 - pad - rad):
                dy = y - (ch - 1 - pad - rad)
            if dx * dx + dy * dy > rad * rad:
                continue

            t = (x * 0.45 + y * 0.55) / max(1.0, float(cw + ch))
            br = int(206 - 84 * t)
            bg = int(166 - 72 * t)
            bb = int(96 - 48 * t)

            off = (y * cw + x) * 4
            fr, fg, fb, fa = buf[off], buf[off + 1], buf[off + 2], buf[off + 3]
            inv = 255 - fa
            buf[off] = (fr * fa + br * inv) // 255
            buf[off + 1] = (fg * fa + bg * inv) // 255
            buf[off + 2] = (fb * fa + bb * inv) // 255
            buf[off + 3] = 255


def extract_ff14_ui_sprites(sq: MinimalSqPack, ui_dir: Path, force: bool = False) -> int:
    """从客户端 ui/uld 与 ui/icon 提取真实 FF14 地图窗口、无尽古籍、任务日志雪碧图切片与图标。"""
    sheet_slices: dict[str, list[tuple[str, tuple[int, int, int, int] | None]]] = {
        "ui/uld/areamap_hr1.tex": [
            ("map-window-frame.png", (9, 9, 279, 282)),
            ("btn-map-up.png", (295, 63, 337, 105)),
            ("btn-map-reset.png", (295, 231, 337, 273)),
            ("btn-map-text.png", (591, 175, 633, 217)),
        ],
        "ui/uld/navimap_hr1.tex": [
            ("btn-zoom-out.png", (708, 358, 740, 390)),
            ("btn-zoom-in.png", (764, 358, 796, 390)),
        ],
        "ui/uld/characternote_hr1.tex": [
            ("codex-page.png", (20, 259, 1494, 1482)),
            ("codex-flourish-head.png", (434, 4, 1003, 203)),
            ("codex-flourish-divider.png", (1013, 210, 1290, 251)),
            ("codex-corner-br.png", (1497, 1221, 1763, 1487)),
            ("codex-tab-people.png", (1013, 5, 1073, 66)),
            ("codex-tab-lore.png", (1085, 5, 1145, 66)),
            ("codex-tassel.png", (1501, 11, 1691, 824)),
        ],
        "ui/uld/journal_frame_hr1.tex": [
            ("journal-corner-tl.png", (13, 14, 322, 178)),
            ("journal-corner-bl.png", (13, 190, 386, 366)),
        ],
        "ui/uld/journal_hr1.tex": [
            ("btn-search.png", (4, 148, 69, 212)),
        ],
        "ui/uld/teleport_hr1.tex": [
            ("btn-close.png", (3, 3, 69, 69)),
            ("crest-lanoscea.png", (2, 82, 66, 146)),
            ("crest-shroud.png", (70, 82, 134, 146)),
            ("crest-thanalan.png", (138, 82, 202, 146)),
            ("crest-coerthas.png", (342, 82, 406, 146)),
            ("crest-tural.png", (478, 82, 542, 146)),
            ("crest-gyrabania.png", (2, 150, 66, 214)),
            ("crest-othard.png", (70, 150, 134, 214)),
            ("crest-first.png", (138, 150, 202, 214)),
            ("crest-ilsabard.png", (206, 150, 270, 214)),
            ("crest-garlemald.png", (274, 150, 338, 214)),
            ("crest-north.png", (342, 150, 406, 214)),
            ("crest-mordhona.png", (478, 150, 542, 214)),
        ],
        "ui/icon/060000/060339_hr1.tex": [("icon-exit-ferry.png", None)],
        "ui/icon/060000/060352_hr1.tex": [("icon-exit-airship.png", None)],
        "ui/icon/060000/060430_hr1.tex": [("icon-aethernet.png", None)],
        "ui/icon/060000/060441_hr1.tex": [("icon-exit-dot.png", None)],
        "ui/icon/060000/060442_hr1.tex": [("icon-pin-link.png", None)],
        "ui/icon/060000/060446_hr1.tex": [("icon-exit-up.png", None)],
        "ui/icon/060000/060447_hr1.tex": [("icon-exit-down.png", None)],
        "ui/icon/060000/060453_hr1.tex": [("icon-aetheryte.png", None)],
        "ui/icon/060000/060456_hr1.tex": [("icon-exit-boat.png", None)],
        "ui/icon/060000/060465_hr1.tex": [("icon-fish-lore.png", None)],
        "ui/icon/060000/060467_hr1.tex": [("icon-exit-door.png", None)],
        "ui/icon/061000/061838_hr1.tex": [("icon-sightseeing.png", None)],
        "ui/icon/071000/071201_hr1.tex": [("icon-quest-msq.png", None)],
        "ui/icon/071000/071341_hr1.tex": [("icon-quest-plus.png", None)],
        "ui/icon/071000/071221_hr1.tex": [("icon-quest-side.png", None)],
    }
    written = 0
    for vpath, targets in sheet_slices.items():
        pending = [t for t in targets if force or not (ui_dir / t[0]).is_file()]
        if not pending:
            continue
        w, h, fmt, raw = sq.read_tex_mip0(vpath)
        rgba = decode_rgba_pixels(w, h, fmt, raw)
        for fname, rect in pending:
            cw, ch, crop_buf = crop_rgba_raw(w, rgba, rect)
            if fname == "journal-corner-tl.png":
                isolate_corner_component(cw, ch, crop_buf, "tl")
            elif fname == "journal-corner-bl.png":
                isolate_corner_component(cw, ch, crop_buf, "bl")
            elif fname == "btn-close.png":
                backfill_gold_button_plate(cw, ch, crop_buf)
            write_png_rgba(ui_dir / fname, cw, ch, rgba_to_scanlines(cw, ch, crop_buf))
            written += 1
    return written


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


def map_code_to_vpath(map_code: str) -> str:
    folder, sub = map_code.split("/")
    return f"ui/map/{folder}/{sub}/{folder}{sub}_m.tex"


def map_code_to_tex_id(map_code: str) -> str:
    folder, sub = map_code.split("/")
    if folder in ("world", "region"):
        return f"{folder}{sub}"
    if sub == "00":
        return folder
    return f"{folder}_{sub}"


def nudge_overlapping_pins(items: list[dict], name_lookup: dict[str, str] | None = None) -> None:
    """对同级地图上的地名签做二维矩形防重叠松弛（按标签字宽估算包围盒），确保任何海图上锚点绝不互相遮盖。"""
    pinned = [it for it in items if it.get("pin")]
    if len(pinned) <= 1:
        return

    def half_w(it: dict) -> float:
        label = ""
        if name_lookup:
            key = str(it.get("id") or it.get("nodeId") or it.get("placeId") or "")
            label = name_lookup.get(key, "")
        n_chars = max(4, len(label))
        return min(15.5, 4.2 + n_chars * 1.15)

    HALF_H = 2.45
    for _step in range(24):
        moved = False
        for i in range(len(pinned)):
            pi = pinned[i]["pin"]
            wi = half_w(pinned[i])
            for j in range(i + 1, len(pinned)):
                pj = pinned[j]["pin"]
                wj = half_w(pinned[j])
                min_dx = wi + wj
                min_dy = HALF_H * 2.0
                dx = pj["xPct"] - pi["xPct"]
                dy = pj["yPct"] - pi["yPct"]
                if abs(dx) >= min_dx or abs(dy) >= min_dy:
                    continue
                moved = True
                overlap_y = min_dy - abs(dy)
                overlap_x = min_dx - abs(dx)
                # 优先沿所需位移更小的轴推开（标签扁宽，通常纵向推开最自然且不偏离原地理点）
                if overlap_y * 1.35 <= overlap_x:
                    sign_y = 1.0 if (dy > 0 or (dy == 0 and i < j)) else -1.0
                    shift = overlap_y * 0.52 + 0.15
                    pi["yPct"] = max(5.0, min(95.0, pi["yPct"] - sign_y * shift))
                    pj["yPct"] = max(5.0, min(95.0, pj["yPct"] + sign_y * shift))
                else:
                    sign_x = 1.0 if (dx > 0 or (dx == 0 and i < j)) else -1.0
                    shift = overlap_x * 0.52 + 0.2
                    pi["xPct"] = max(8.0, min(92.0, pi["xPct"] - sign_x * shift))
                    pj["xPct"] = max(8.0, min(92.0, pj["xPct"] + sign_x * shift))
        if not moved:
            break

    for it in pinned:
        it["pin"]["xPct"] = round(it["pin"]["xPct"], 2)
        it["pin"]["yPct"] = round(it["pin"]["yPct"], 2)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-images", action="store_true")
    parser.add_argument("--force-images", action="store_true")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    sqpack_dir, wb_csv_root, dm_root, voice_lib_root = discover_paths(repo_root)
    local_out = repo_root / "local-assets" / "chronicle"
    data_out = repo_root / "src" / "lib" / "chronicle" / "data" / "gazetteer.json"

    map_headers, map_rows_raw = read_csv_rows(wb_csv_root / "chs" / "Map.csv")
    m_idx = {h: i for i, h in enumerate(map_headers) if h}
    map_by_row: dict[str, list[str]] = {r[0]: r for r in map_rows_raw if r}
    map_row_by_code: dict[str, str] = {}
    for r in map_rows_raw:
        if r and len(r) > m_idx["Id"] and r[m_idx["Id"]] and r[m_idx["Id"]] not in map_row_by_code:
            map_row_by_code[r[m_idx["Id"]]] = r[0]

    _ph, prows_chs = read_csv_rows(wb_csv_root / "chs" / "PlaceName.csv")
    zh_to_place_id: dict[str, str] = {}
    for r in prows_chs:
        if r and len(r) > 1 and r[1] and r[1] not in zh_to_place_id:
            zh_to_place_id[r[1]] = r[0]

    mm_headers, mm_rows_raw = read_csv_rows(wb_csv_root / "chs" / "MapMarker.csv")
    mm_idx = {h: i for i, h in enumerate(mm_headers) if h}
    markers_by_range: dict[str, list[list[str]]] = {}
    for mm in mm_rows_raw:
        if mm and "." in mm[0]:
            rng = mm[0].split(".", 1)[0]
            markers_by_range.setdefault(rng, []).append(mm)

    lv_headers, lv_rows_raw = read_csv_rows(wb_csv_root / "chs" / "Level.csv")
    lv_idx = {h: i for i, h in enumerate(lv_headers) if h}
    level_by_id: dict[str, list[str]] = {r[0]: r for r in lv_rows_raw if r}

    ae_headers, ae_rows_raw = read_csv_rows(wb_csv_root / "chs" / "Aetheryte.csv")
    ae_idx = {h: i for i, h in enumerate(ae_headers) if h}
    aetheryte_by_id: dict[str, list[str]] = {r[0]: r for r in ae_rows_raw if r}

    # 1. 提取官方八大种族 + 十六部族 + 二十友好部族六语词典
    race_ids = {str(i) for i in range(1, 9)}
    tribe_ids = {str(i) for i in range(1, 17)}
    bt_ids = {str(i) for i in range(1, 21)}

    races_i18n = load_multilang_by_col(wb_csv_root, dm_root, "Race", "Masculine", race_ids)
    tribes_i18n = load_multilang_by_col(wb_csv_root, dm_root, "Tribe", "Masculine", tribe_ids)

    bt_i18n: dict[str, dict[str, str]] = {bid: {} for bid in bt_ids}
    for loc, path in get_sheet_sources(wb_csv_root, dm_root, "BeastTribe"):
        _bh, brows = read_csv_rows(path)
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
            combined = {
                loc: f"{races_i18n[rid][loc]} · {tribes_i18n[tid][loc]}"
                for loc in LOCALES
            }
            peoples_dict[f"tribe-{tid}"] = {"id": f"tribe-{tid}", "kind": "clan", "names": combined}

    for bid in sorted(bt_ids, key=int):
        peoples_dict[f"bt-{bid}"] = {"id": f"bt-{bid}", "kind": "kin", "names": bt_i18n[bid]}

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

    # 2. 定义 18 大官方 Region（每个 Region 拥有独立 2048x2048 羊皮纸区域总图 region00..region17）
    # (nodeId, parentId, mapRowId, parentMapCrop(y0,y1), parentMarkerRange, peoples)
    WORLD01_CROP = (587, 1459)   # height = 872
    WORLD04_CROP = (463, 1585)   # height = 1122
    WORLD02_CROP = (448, 1600)   # height = 1152

    region_specs = [
        # === 阿尔迪纳德次大陆（艾欧泽亚）下辖 8 大地区 ===
        ("la-noscea", "aldenard", "87", WORLD01_CROP, "137", ["tribe-9", "tribe-1", "tribe-5", "tribe-7", "bt-3", "bt-4"]),
        ("black-shroud", "aldenard", "89", WORLD01_CROP, "137", ["tribe-3", "tribe-4", "tribe-1", "tribe-8", "bt-2", "bt-5"]),
        ("thanalan", "aldenard", "88", WORLD01_CROP, "137", ["tribe-6", "tribe-2", "tribe-1", "tribe-10", "bt-1"]),
        ("coerthas", "aldenard", "90", WORLD01_CROP, "137", ["tribe-3", "tribe-1", "bt-5"]),
        ("mor-dhona", "aldenard", "91", WORLD01_CROP, "137", ["tribe-1", "tribe-3", "tribe-6", "tribe-7"]),
        ("abalathia", "aldenard", "258", WORLD01_CROP, "137", ["bt-6", "tribe-3"]),
        ("dravania", "aldenard", "259", WORLD01_CROP, "137", ["bt-7", "bt-8", "tribe-1", "tribe-3"]),
        ("gyr-abania", "aldenard", "385", WORLD01_CROP, "137", ["tribe-2", "tribe-7", "bt-10"]),
        # === 三大洲其余直辖地域（各自拥有独立 region 羊皮纸详图） ===
        ("northern-empty", "three-continents", "732", WORLD01_CROP, "137", ["tribe-1", "tribe-3", "tribe-9"]),
        ("ilsabard", "three-continents", "733", WORLD01_CROP, "137", ["tribe-1", "tribe-13", "tribe-14", "bt-15"]),
        ("othard", "three-continents", "386", WORLD01_CROP, "137", ["tribe-12", "tribe-11", "tribe-1", "tribe-15", "bt-9", "bt-11"]),
        ("hingashi", "three-continents", "387", WORLD01_CROP, "137", ["tribe-1", "tribe-11", "tribe-5"]),
        ("sea-of-stars", "three-continents", "734", WORLD01_CROP, "137", ["bt-16", "bt-17", "kin-ancients"]),
        # === 海德林（world04）-> 图拉尔大陆 & 无失世界 ===
        ("yok-tural", "tural", "920", WORLD04_CROP, "605", ["race-1", "race-7", "race-3", "bt-18", "bt-19", "bt-20"]),
        ("xak-tural", "tural", "921", WORLD04_CROP, "605", ["race-1", "race-8", "race-4", "race-7"]),
        ("unlost-world", "hydaelyn", "922", WORLD04_CROP, "605", ["race-1", "race-3"]),
        # === 第一世界（world02）-> 诺弗兰特 & 古代世界 ===
        ("norvrandt", "first-world", "543", WORLD02_CROP, "382", ["race-1", "race-2", "race-4", "race-7", "race-8", "bt-12", "bt-13", "bt-14", "kin-nu-mou"]),
        ("ancient-world", "first-world", "735", WORLD02_CROP, "382", ["kin-ancients"]),
    ]

    # 跳过主城内部小型指令室与住宅扩建区重复子图
    SKIP_CHILD_MAP_CODES = {
        "s1t1/02", "s1h1/02",
        "f1h1/02",
        "w1t1/02", "w1t2/02", "w1h1/02",
        "r1h1/02",
        "e1h1/02",
        "n4t2/02", "n4t2/03",
        "y6e2/00",
    }

    # 保持稳定可读语义 ID 的已知区域映射
    KNOWN_ZONE_NODE_IDS = {
        "371": "ruby-sea",
        "354": "yanxia",
        "372": "azim-steppe",
        "379": "doman-enclave",
        "370": "kugane",
        "422": "rabanastre",
        "499": "ridorana",
        "512": "golmore",
        "606": "bozja",
        "665": "zadnor",
        "497": "crystarium",
        "498": "eulmore",
        "491": "lakeland",
        "492": "kholusia",
        "493": "amh-araeng",
        "494": "il-mheg",
        "495": "raktika",
        "496": "tempest",
        "15": "middle-la-noscea",
        "16": "lower-la-noscea",
        "17": "eastern-la-noscea",
        "18": "western-la-noscea",
        "19": "upper-la-noscea",
        "30": "outer-la-noscea",
        "11": "limsa-upper",
        "12": "limsa-lower",
    }

    ZONE_PEOPLE_OVERRIDES = {
        "azim-steppe": ["tribe-12"],
        "yanxia": ["tribe-1", "tribe-11", "bt-11"],
        "ruby-sea": ["tribe-1", "tribe-11", "bt-9"],
        "doman-enclave": ["tribe-1", "tribe-11"],
        "rabanastre": ["tribe-1", "tribe-15", "tribe-16"],
        "golmore": ["tribe-15", "tribe-16"],
        "ridorana": ["tribe-1"],
        "bozja": ["tribe-13", "tribe-14", "tribe-1"],
        "zadnor": ["tribe-13", "tribe-14", "tribe-1"],
        "crystarium": ["race-1", "race-2", "race-4", "race-7", "race-8"],
        "eulmore": ["race-1", "race-2", "race-4", "bt-14"],
        "lakeland": ["race-2", "race-1"],
        "kholusia": ["race-1", "bt-14"],
        "amh-araeng": ["race-1", "race-4", "bt-13"],
        "il-mheg": ["bt-12", "kin-nu-mou", "kin-fuath", "kin-amaro"],
        "raktika": ["race-8", "kin-nights-blessed", "race-7"],
        "tempest": ["kin-ondos", "kin-ancients"],
    }

    # 注册需要解码的全部地图纹理：(texId, mapRowId, vpath, (cropY0, cropY1))
    texture_registry: dict[str, tuple[str, str, str, tuple[int, int]]] = {}

    def register_texture(map_row_id: str, crop: tuple[int, int] = (0, 2048)) -> str:
        mrow = map_by_row[map_row_id]
        mcode = mrow[m_idx["Id"]]
        tex_id = map_code_to_tex_id(mcode)
        if tex_id not in texture_registry:
            texture_registry[tex_id] = (tex_id, map_row_id, map_code_to_vpath(mcode), crop)
        return tex_id

    register_texture("384", WORLD01_CROP)  # world01
    register_texture("919", WORLD04_CROP)  # world04
    register_texture("535", WORLD02_CROP)  # world02

    def find_marker_on_parent(mm_range: str, target_map_row: str, crop: tuple[int, int]) -> dict[str, float] | None:
        y0, y1 = crop
        h = float(y1 - y0)
        for mr in markers_by_range.get(mm_range, []):
            if mr[mm_idx["Data{Type}"]] == "1" and mr[mm_idx["Data{Key}"]] == target_map_row:
                x = int(mr[mm_idx["X"]])
                y = int(mr[mm_idx["Y"]])
                if x == 0 and y == 0:
                    continue
                return {
                    "xPct": round(max(3.0, min(97.0, (x / 2048.0) * 100.0)), 2),
                    "yPct": round(max(3.0, min(97.0, ((y - y0) / h) * 100.0)), 2),
                }
        return None

    region_nodes_built: list[dict] = []
    # (nodeId, parentId, texId, mapRowId, pinDict, peoples)
    zone_configs: list[tuple[str, str, str, str, dict[str, float], list[str]]] = []
    seen_zone_map_rows: set[str] = set()

    for r_node_id, r_parent_id, r_mrow_id, p_crop, p_mm_range, r_peoples in region_specs:
        r_tex_id = register_texture(r_mrow_id, (0, 2048))
        r_mrow = map_by_row[r_mrow_id]
        r_pin = find_marker_on_parent(p_mm_range, r_mrow_id, p_crop)
        if r_node_id == "ancient-world":
            r_pin = {"xPct": 72.0, "yPct": 76.0}
        region_nodes_built.append(
            {
                "id": r_node_id,
                "parentId": r_parent_id,
                "tier": "region",
                "mapId": r_tex_id,
                "mapRowId": r_mrow_id,
                "pin": r_pin,
                "focus": {"xPct": 50.0, "yPct": 50.0, "scale": 1.0},
                "peoples": r_peoples,
            }
        )

        # 自动从官方 MapMarker 表提取该 Region 羊皮纸地图下辖的全部详细区域/主城地图
        r_mm_range = r_mrow[m_idx["MapMarkerRange"]]
        region_child_zones: list[dict] = []
        for mr in markers_by_range.get(r_mm_range, []):
            if mr[mm_idx["Data{Type}"]] != "1":
                continue
            child_mrow_id = mr[mm_idx["Data{Key}"]]
            if child_mrow_id not in map_by_row or child_mrow_id in seen_zone_map_rows:
                continue
            cmrow = map_by_row[child_mrow_id]
            cmcode = cmrow[m_idx["Id"]]
            if cmcode.startswith(("region/", "world/", "default/")) or cmcode in SKIP_CHILD_MAP_CODES:
                continue
            x = int(mr[mm_idx["X"]])
            y = int(mr[mm_idx["Y"]])
            if x == 0 and y == 0:
                continue
            seen_zone_map_rows.add(child_mrow_id)
            z_tex_id = register_texture(child_mrow_id, (0, 2048))
            z_node_id = KNOWN_ZONE_NODE_IDS.get(child_mrow_id, f"zone-{z_tex_id.replace('_', '-')}")
            z_peoples = ZONE_PEOPLE_OVERRIDES.get(z_node_id, r_peoples[:4])
            region_child_zones.append(
                {
                    "nodeId": z_node_id,
                    "parentId": r_node_id,
                    "texId": z_tex_id,
                    "mapRowId": child_mrow_id,
                    "pin": {
                        "xPct": round(max(4.0, min(96.0, (x / 2048.0) * 100.0)), 2),
                        "yPct": round(max(4.0, min(96.0, (y / 2048.0) * 100.0)), 2),
                    },
                    "peoples": z_peoples,
                }
            )

        # 补充官方 MapMarker 未直挂在 region 图上、但地理从属明确的特别区域（多玛飞地、博兹雅、扎杜诺尔）
        if r_node_id == "othard" and "379" not in seen_zone_map_rows:
            seen_zone_map_rows.add("379")
            dt_tex = register_texture("379", (0, 2048))
            region_child_zones.append(
                {
                    "nodeId": "doman-enclave",
                    "parentId": "othard",
                    "texId": dt_tex,
                    "mapRowId": "379",
                    "pin": {"xPct": 34.5, "yPct": 72.0},
                    "peoples": ZONE_PEOPLE_OVERRIDES["doman-enclave"],
                }
            )
        elif r_node_id == "ilsabard":
            for b_code, b_id, b_pin in (
                ("n4b4/01", "bozja", {"xPct": 24.5, "yPct": 72.0}),
                ("n4b6/01", "zadnor", {"xPct": 29.0, "yPct": 66.0}),
            ):
                b_mrow_id = map_row_by_code.get(b_code)
                if b_mrow_id and b_mrow_id not in seen_zone_map_rows:
                    seen_zone_map_rows.add(b_mrow_id)
                    b_tex = register_texture(b_mrow_id, (0, 2048))
                    region_child_zones.append(
                        {
                            "nodeId": b_id,
                            "parentId": "ilsabard",
                            "texId": b_tex,
                            "mapRowId": b_mrow_id,
                            "pin": b_pin,
                            "peoples": ZONE_PEOPLE_OVERRIDES[b_id],
                        }
                    )

        nudge_overlapping_pins(region_child_zones)
        for zc in region_child_zones:
            zone_configs.append(
                (zc["nodeId"], zc["parentId"], zc["texId"], zc["mapRowId"], zc["pin"], zc["peoples"])
            )

    # 补充达尔马斯卡下辖三大详细区域（拉巴纳斯塔、瓯博讷/葛尔摩大密林、黎铎拉纳大灯塔）
    for d_code, d_id, d_pin in (
        ("z3r1/01", "rabanastre", {"xPct": 69.8, "yPct": 75.0}),
        ("z3r3/01", "golmore", {"xPct": 65.8, "yPct": 72.0}),
        ("z3r2/01", "ridorana", {"xPct": 73.6, "yPct": 80.2}),
    ):
        d_mrow_id = map_row_by_code.get(d_code)
        if d_mrow_id and d_mrow_id not in seen_zone_map_rows:
            seen_zone_map_rows.add(d_mrow_id)
            d_tex = register_texture(d_mrow_id, (0, 2048))
            zone_configs.append(
                (d_id, "dalmasca", d_tex, d_mrow_id, d_pin, ZONE_PEOPLE_OVERRIDES[d_id])
            )

    # 3. 解码全部地图纹理与原生 FF14 UI 雪碧图切片至 local-assets/chronicle/
    if not args.skip_images:
        sq = MinimalSqPack(sqpack_dir)
        ui_cnt = extract_ff14_ui_sprites(sq, local_out / "ui", force=args.force_images)
        print(f"[ui-sprites] newly extracted={ui_cnt} -> {(local_out / 'ui').relative_to(repo_root)}")
        decoded_cnt = 0
        for tex_id, _mrow_id, vpath, (y0, y1) in texture_registry.values():
            dest = local_out / "maps" / f"{tex_id}.png"
            if dest.is_file() and not args.force_images:
                continue
            w, h, fmt, raw = sq.read_tex_mip0(vpath)
            if fmt != 0x3420:
                raise ValueError(f"Unexpected texture format 0x{fmt:x} for {vpath}")
            cw, ch, scan = decode_dxt1_scanlines(w, h, raw, y0, y1)
            write_png_rgb(dest, cw, ch, scan)
            decoded_cnt += 1
            print(f"[map] {tex_id:<10} <- {vpath} ({cw}x{ch})")
        print(f"[maps] total registered={len(texture_registry)}, newly decoded={decoded_cnt}")

    maps_out = [
        {
            "id": tex_id,
            "file": f"maps/{tex_id}.png",
            "width": 2048,
            "height": y1 - y0,
        }
        for (tex_id, _mrow_id, _vp, (y0, y1)) in texture_registry.values()
    ]

    # 4. 读取 ff14android 已校对六语过场剧本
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

    map_row_to_zone_node: dict[str, str] = {cfg[3]: cfg[0] for cfg in zone_configs}
    folder_to_zone_node: dict[str, str] = {}
    for z_nid, _z_pid, _z_tid, z_mrow_id, _z_pin, _z_peo in zone_configs:
        z_mcode = map_by_row[z_mrow_id][m_idx["Id"]]
        if "/" in z_mcode:
            folder_to_zone_node.setdefault(z_mcode.split("/")[0], z_nid)
    for m_rid, m_r in map_by_row.items():
        if m_rid in map_row_to_zone_node or len(m_r) <= m_idx["Id"]:
            continue
        m_c = m_r[m_idx["Id"]]
        if "/" in m_c and m_c not in SKIP_CHILD_MAP_CODES:
            f_prefix = m_c.split("/")[0]
            if f_prefix in folder_to_zone_node:
                map_row_to_zone_node[m_rid] = folder_to_zone_node[f_prefix]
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
        "74": "limsa-upper",
        "70": "zone-w1t1-01",
        "73": "zone-w1t2-01",
    }
    for k_row, v_node in extra_map_rows.items():
        if any(cfg[0] == v_node for cfg in zone_configs):
            map_row_to_zone_node[k_row] = v_node

    needed_place_ids: set[str] = set()
    for zh_key in (
        "三大洲", "海德林", "第一世界", "诺弗兰特", "古代世界",
        "艾欧泽亚", "奥萨德", "达尔马斯卡", "伊尔萨巴德", "远东之国",
        "北洋地域", "星外天域", "图拉尔", "尤卡图拉尔", "萨卡图拉尔", "无失世界",
    ):
        if zh_key in zh_to_place_id:
            needed_place_ids.add(zh_to_place_id[zh_key])

    for rn in region_nodes_built:
        rmrow = map_by_row[rn["mapRowId"]]
        if rmrow[m_idx["PlaceName"]] != "0":
            needed_place_ids.add(rmrow[m_idx["PlaceName"]])

    def resolve_exit_icon_kind(icon_num: int) -> str:
        if icon_num == 60467:
            return "door"
        if icon_num == 60446:
            return "up"
        if icon_num == 60447:
            return "down"
        if icon_num == 60339:
            return "ferry"
        if icon_num == 60456:
            return "boat"
        if icon_num == 60352:
            return "airship"
        return "dot"

    zh_by_place_id: dict[str, str] = {
        r[0]: r[1] for r in prows_chs if r and len(r) > 1 and r[1]
    }

    # 5. 提取全部详细区域内部的聚落/大水晶/主城小水晶（L5 locality）与相邻地图过图出入口（mapLinks）
    zone_localities: dict[str, list[dict]] = {}
    zone_exit_links: dict[str, list[dict]] = {}
    for node_id, _parent_id, tex_id, mrow_id, _pin, zone_peoples in zone_configs:
        mrow = map_by_row[mrow_id]
        if mrow[m_idx["PlaceName"]] != "0":
            needed_place_ids.add(mrow[m_idx["PlaceName"]])
        mr = mrow[m_idx["MapMarkerRange"]]
        raw_locs: list[tuple[int, int, dict]] = []
        exits_by_target: dict[str, tuple[int, dict]] = {}
        seen_pids: set[str] = set()
        if mr and mr != "0":
            for order_idx, mm in enumerate(markers_by_range.get(mr, [])):
                x = int(mm[mm_idx["X"]])
                y = int(mm[mm_idx["Y"]])
                if x == 0 and y == 0:
                    continue
                pid = mm[mm_idx["PlaceName{Subtext}"]]
                dtype = mm[mm_idx["Data{Type}"]]
                dkey = mm[mm_idx["Data{Key}"]]
                icon = int(mm[mm_idx["Icon"]] or "0")
                x_pct = round((x / 2048.0) * 100.0, 2)
                y_pct = round((y / 2048.0) * 100.0, 2)

                # A. 相邻地图过图连接（Data{Type} == 1 -> 目标 Map 行号；每个相邻目标地图仅保留最具代表性的 1 处主出入口，杜绝主城多层楼梯重复叠字）
                if dtype == "1":
                    target_znode = map_row_to_zone_node.get(dkey)
                    if not target_znode or target_znode == node_id:
                        continue
                    if not (1.2 <= x_pct <= 98.8 and 1.2 <= y_pct <= 98.8):
                        continue
                    ikind = resolve_exit_icon_kind(icon)
                    # 优先保留具象出口图标（门/楼梯/渡轮/飞空艇），其次为边界过渡点
                    exit_prio = 0 if ikind != "dot" else (1 if icon == 60441 else 2)
                    prev = exits_by_target.get(target_znode)
                    if prev is not None and prev[0] <= exit_prio:
                        continue
                    exit_pid = pid if (pid and pid != "0") else ""
                    if exit_pid:
                        needed_place_ids.add(exit_pid)
                    exits_by_target[target_znode] = (
                        exit_prio,
                        {
                            "id": f"exit-{node_id}-{target_znode}",
                            "targetNodeId": target_znode,
                            "iconKind": ikind,
                            "placeId": exit_pid,
                            "pin": {
                                "xPct": max(2.8, min(97.2, x_pct)),
                                "yPct": max(2.8, min(97.2, y_pct)),
                            },
                        },
                    )
                    continue

                # B. 区内大以太之光(60453) / 主城小水晶传送网(60430) / 主要分区地标(icon=0 -> 琥珀图钉 60442)
                marker_kind = ""
                prio = 9
                if dtype == "3" or icon == 60453:
                    marker_kind = "aetheryte"
                    prio = 0
                    if (not pid or pid == "0") and dkey in aetheryte_by_id:
                        ae_row = aetheryte_by_id[dkey]
                        if len(ae_row) > ae_idx["PlaceName"]:
                            pid = ae_row[ae_idx["PlaceName"]]
                elif dtype == "4" and icon == 60430:
                    marker_kind = "aethernet"
                    prio = 1
                    if not pid or pid == "0":
                        pid = dkey
                elif icon == 0:
                    marker_kind = "pin"
                    prio = 2
                else:
                    continue

                if not pid or pid == "0" or pid in seen_pids:
                    continue
                if not (3.5 <= x_pct <= 96.5 and 3.5 <= y_pct <= 96.5):
                    continue
                seen_pids.add(pid)
                needed_place_ids.add(pid)
                raw_locs.append(
                    (
                        prio,
                        order_idx,
                        {
                            "id": f"loc-{node_id}-{pid}",
                            "parentId": node_id,
                            "mapId": tex_id,
                            "placeId": pid,
                            "xPct": x_pct,
                            "yPct": y_pct,
                            "markerKind": marker_kind,
                            "isSettlement": marker_kind == "aetheryte",
                            "peoples": zone_peoples[:2],
                        },
                    )
                )

        raw_locs.sort(key=lambda item: (item[0], item[1]))
        # 按优先级去重同名标签（例如主城既有「萨雷安魔法大学」小水晶又有同名大区文字时，仅保留小水晶）
        deduped_locs: list[dict] = []
        seen_zh_labels: set[str] = set()
        for prio, _oidx, loc_item in raw_locs:
            zh_lbl = zh_by_place_id.get(loc_item["placeId"], "")
            if zh_lbl and zh_lbl in seen_zh_labels:
                continue
            if prio > 1 and len(deduped_locs) >= 16:
                continue
            if zh_lbl:
                seen_zh_labels.add(zh_lbl)
            deduped_locs.append(loc_item)

        zone_localities[node_id] = deduped_locs
        zone_exit_links[node_id] = [v[1] for v in exits_by_target.values()]

    place_names_i18n = load_multilang_by_col(wb_csv_root, dm_root, "PlaceName", "Name", needed_place_ids)

    def place_i18n_or(zh_key: str, fallback: dict[str, str]) -> dict[str, str]:
        pid = zh_to_place_id.get(zh_key)
        if pid and pid in place_names_i18n:
            return place_names_i18n[pid]
        return fallback

    # 6. 扫描 Quest.csv，将代表性官方任务关联到各区域、上级 Region 及内部聚落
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

    raw_quest_meta: dict[str, tuple[str, str, str, int, str | None, float | None, float | None]] = {}
    for r in q_rows_raw:
        if len(r) <= q_idx["Issuer{Location}"]:
            continue
        qid = r[0]
        qname = r[q_idx["Name"]]
        qcode = r[q_idx["Id"]]
        if not qname:
            continue
        eit_val = r[-5] if len(r) >= 6 else "1"
        if eit_val == "3":
            qkind = "msq"
        elif eit_val in ("8", "10"):
            qkind = "plus"
        else:
            qkind = "side"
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
            raw_quest_meta[qid] = (qname, qcode, qkind, qlvl, znode, xp, yp)
            if znode:
                has_dlg = 1 if qname in quest_dialogues else 0
                is_msq = 1 if qkind == "msq" else 0
                is_plus = 1 if qkind == "plus" else 0
                priority = has_dlg * 120 + is_msq * 80 + is_plus * 45 + qlvl
                zone_quest_candidates.setdefault(znode, []).append((priority, qid, qname, qcode, qlvl, xp, yp))

    selected_quest_ids: set[str] = set(special_qids & set(raw_quest_meta.keys()))
    node_quest_ids: dict[str, list[str]] = {
        k: [qid for qid in v if qid in raw_quest_meta] for k, v in special_dalmasca_quests.items()
    }

    for znode, cands in zone_quest_candidates.items():
        cands.sort(key=lambda x: (-x[0], int(x[1])))
        picked = [item[1] for item in cands[:6]]
        existing = node_quest_ids.setdefault(znode, [])
        for qid in picked:
            if qid not in existing:
                existing.append(qid)
            selected_quest_ids.add(qid)

        locs = zone_localities.get(znode, [])
        for item in cands[:20]:
            _prio, qid, _qn, _qc, _ql, qx, qy = item
            if qx is None or qy is None or not locs:
                continue
            nearest = min(locs, key=lambda lc: math.hypot(lc["xPct"] - qx, lc["yPct"] - qy))
            if math.hypot(nearest["xPct"] - qx, nearest["yPct"] - qy) <= 18.0:
                l_arr = node_quest_ids.setdefault(nearest["id"], [])
                if len(l_arr) < 4 and qid not in l_arr:
                    l_arr.append(qid)
                    selected_quest_ids.add(qid)

    # 为每个 Region 汇总其下辖 Zone 的代表任务（最多 5 条）
    zone_parent_map = {cfg[0]: cfg[1] for cfg in zone_configs}
    for znode, qlist in list(node_quest_ids.items()):
        p_id = zone_parent_map.get(znode)
        if p_id:
            p_arr = node_quest_ids.setdefault(p_id, [])
            for qid in qlist[:2]:
                if len(p_arr) < 5 and qid not in p_arr:
                    p_arr.append(qid)

    quest_names_i18n = load_multilang_by_col(wb_csv_root, dm_root, "Quest", "Name", selected_quest_ids)
    quests_dict: dict[str, dict] = {}
    for qid in sorted(selected_quest_ids, key=int):
        qname_zh, qcode, qkind, qlvl, znode, xp, yp = raw_quest_meta[qid]
        quests_dict[qid] = {
            "id": int(qid),
            "code": qcode,
            "kind": qkind,
            "level": qlvl,
            "zoneId": znode,
            "xPct": xp,
            "yPct": yp,
            "names": quest_names_i18n[qid],
            "dialogues": quest_dialogues.get(qname_zh, []),
        }

    # 7. 组装统一多级地理树（世界 -> 次大陆[无单独图则同图推镜] -> 地域[切换 regionXX 详图] -> 区域[切换区域详图] -> 聚落[同图推镜]）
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
        # === 三大洲 -> 阿尔迪纳德次大陆（无独立次大陆总图，同图推镜放大艾欧泽亚全境并展开 8 大 Region 锚点） ===
        {
            "id": "aldenard",
            "parentId": "three-continents",
            "tier": "continent",
            "mapId": "world01",
            "pin": {"xPct": 22.0, "yPct": 68.5},
            "focus": {"xPct": 22.0, "yPct": 68.0, "scale": 2.55},
            "names": i18n_lit("阿尔迪纳德次大陆", "Aldenard", "アルデナード小大陸", "알데나드 소대륙"),
            "peoples": [
                "tribe-1", "tribe-2", "tribe-3", "tribe-4", "tribe-5",
                "tribe-6", "tribe-7", "tribe-8", "tribe-9", "tribe-10",
            ],
            "questIds": [],
        },
        # === 海德林 -> 图拉尔大陆（同图推镜放大西大陆图拉尔，展开尤卡图拉尔与萨卡图拉尔详图入口） ===
        {
            "id": "tural",
            "parentId": "hydaelyn",
            "tier": "continent",
            "mapId": "world04",
            "pin": {"xPct": 17.5, "yPct": 49.5},
            "focus": {"xPct": 17.5, "yPct": 49.0, "scale": 2.35},
            "names": place_i18n_or("图拉尔", i18n_lit("图拉尔大陆", "Tural", "トラル大陸", "투랄 대륙")),
            "peoples": ["race-1", "race-7", "race-4", "race-8", "bt-18", "bt-19", "bt-20"],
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
    ]

    # 追加全部 18 个拥有独立 2048x2048 羊皮纸区域详图的 Region 节点
    for rn in region_nodes_built:
        rmrow = map_by_row[rn["mapRowId"]]
        r_pid = rmrow[m_idx["PlaceName"]]
        r_names = place_names_i18n.get(r_pid)
        if rn["id"] == "othard":
            r_names = i18n_lit("奥萨德次大陆", "Othard", "オサード小大陸", "오사드 소대륙")
        nodes_out.append(
            {
                "id": rn["id"],
                "parentId": rn["parentId"],
                "tier": "region",
                "mapId": rn["mapId"],
                "pin": rn["pin"],
                "focus": rn["focus"],
                "names": r_names,
                "peoples": rn["peoples"],
                "questIds": node_quest_ids.get(rn["id"], []),
            }
        )

    # 追加奥萨德次大陆下辖的达尔马斯卡（在 region08 西南境设入口锚点，点击后在三大洲海图达尔马斯卡城徽处放大展开三张详细区域图）
    nodes_out.append(
        {
            "id": "dalmasca",
            "parentId": "othard",
            "tier": "region",
            "mapId": "world01",
            "pin": {"xPct": 24.0, "yPct": 86.5},
            "focus": {"xPct": 70.2, "yPct": 75.5, "scale": 3.15},
            "names": place_i18n_or("达尔马斯卡", i18n_lit("达尔马斯卡", "Dalmasca", "ダルマスカ", "달마스카")),
            "peoples": ["tribe-1", "tribe-15", "tribe-16"],
            "questIds": node_quest_ids.get("dalmasca", []),
        }
    )

    # 追加全部详细区域地图节点（zone）与其内部聚落节点（locality）
    zone_place_id_by_node = {
        cfg[0]: map_by_row[cfg[3]][m_idx["PlaceName"]]
        for cfg in zone_configs
    }
    for node_id, parent_id, tex_id, mrow_id, pin_dict, zone_peoples in zone_configs:
        mrow = map_by_row[mrow_id]
        pid = mrow[m_idx["PlaceName"]]
        z_qids = [qid for qid in node_quest_ids.get(node_id, []) if qid in quests_dict]
        z_exits_raw = zone_exit_links.get(node_id, [])
        z_exits_built: list[dict] = []
        for ex in z_exits_raw:
            t_pid = ex["placeId"] or zone_place_id_by_node.get(ex["targetNodeId"], "")
            ex_names = place_names_i18n.get(t_pid) or place_names_i18n.get(
                zone_place_id_by_node.get(ex["targetNodeId"], ""),
                i18n_lit("", "", "", ""),
            )
            z_exits_built.append(
                {
                    "id": ex["id"],
                    "targetNodeId": ex["targetNodeId"],
                    "iconKind": ex["iconKind"],
                    "pin": ex["pin"],
                    "names": ex_names,
                }
            )

        loc_nodes_for_zone: list[dict] = []
        for loc in zone_localities.get(node_id, []):
            l_qids = [qid for qid in node_quest_ids.get(loc["id"], []) if qid in quests_dict]
            loc_nodes_for_zone.append(
                {
                    "id": loc["id"],
                    "parentId": node_id,
                    "tier": "locality",
                    "mapId": tex_id,
                    "pin": {"xPct": loc["xPct"], "yPct": loc["yPct"]},
                    "focus": {"xPct": loc["xPct"], "yPct": loc["yPct"], "scale": 2.15},
                    "markerKind": loc["markerKind"],
                    "isSettlement": loc["isSettlement"],
                    "names": place_names_i18n[loc["placeId"]],
                    "peoples": loc["peoples"],
                    "questIds": l_qids,
                }
            )

        # 同一张区域详图内的区内锚点与边缘跨图出入口联合做二维包围盒防重叠松弛
        combined_pins = loc_nodes_for_zone + z_exits_built
        combined_labels = {
            it["id"]: it["names"].get("zh-CN", "")
            for it in combined_pins
        }
        nudge_overlapping_pins(combined_pins, combined_labels)

        map_links_out = [
            {
                "id": ex["id"],
                "targetNodeId": ex["targetNodeId"],
                "iconKind": ex["iconKind"],
                "xPct": ex["pin"]["xPct"],
                "yPct": ex["pin"]["yPct"],
                "names": ex["names"],
            }
            for ex in z_exits_built
        ]

        nodes_out.append(
            {
                "id": node_id,
                "parentId": parent_id,
                "tier": "zone",
                "mapId": tex_id,
                "pin": pin_dict,
                "focus": {"xPct": 50.0, "yPct": 50.0, "scale": 1.0},
                "names": place_names_i18n[pid],
                "peoples": zone_peoples,
                "questIds": z_qids,
                "mapLinks": map_links_out,
            }
        )
        for ln in loc_nodes_for_zone:
            ln["focus"]["xPct"] = ln["pin"]["xPct"]
            ln["focus"]["yPct"] = ln["pin"]["yPct"]
            nodes_out.append(ln)

    for nd in nodes_out:
        nd["questIds"] = [int(q) for q in nd["questIds"] if str(q) in quests_dict]

    # 对世界/大陆/地域层级的兄弟地名签做二维防重叠松弛（zone 内聚落已与过图锚点联合松弛）
    zh_label_by_id = {nd["id"]: nd["names"].get("zh-CN", "") for nd in nodes_out}
    children_by_parent: dict[str, list[dict]] = {}
    for nd in nodes_out:
        if nd["parentId"] and nd.get("pin") and nd["tier"] != "locality":
            children_by_parent.setdefault(nd["parentId"], []).append(nd)
    for sibs in children_by_parent.values():
        nudge_overlapping_pins(sibs, zh_label_by_id)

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
