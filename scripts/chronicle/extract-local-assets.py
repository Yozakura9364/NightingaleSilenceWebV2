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
import json
import math
import re
import struct
import zlib
from pathlib import Path
from typing import Iterable

from check_chronicle_data import check_gazetteer, check_quests, require_clean
from client_text import ClientText
from csv_inputs import (
    BASE as CSV_BASE,
    LOADING_IMAGE_FILE_COLUMN,
    CsvTables,
    check_client,
    compare,
    confirm_code,
    load_optional_locale_tables,
    load_registry as load_csv_registry,
    load_tables,
    read_layouts,
    review,
    write_registry as write_csv_registry,
)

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
    """将 0x1450 (BGRA8888)、0x1441 (A1R5G5B5)、0x3420 (DXT1) 或 0x3431 (DXT5) 解码为紧密 RGBA 字节缓冲 (w * h * 4)。"""
    mv = memoryview(data)
    if fmt == 0x1450:
        buf = bytearray(mv[: w * h * 4])
        buf[0::4], buf[2::4] = buf[2::4], buf[0::4]
        return buf
    if fmt == 0x1441:
        buf = bytearray(w * h * 4)
        unpack_u16 = struct.Struct("<H").unpack_from
        for i in range(w * h):
            v = unpack_u16(mv, i * 2)[0]
            off = i * 4
            buf[off] = ((v >> 10) & 0x1F) * 255 // 31
            buf[off + 1] = ((v >> 5) & 0x1F) * 255 // 31
            buf[off + 2] = (v & 0x1F) * 255 // 31
            buf[off + 3] = 255 if (v & 0x8000) else 0
        return buf
    if fmt == 0x3420:
        bw, bh = w // 4, h // 4
        buf = bytearray(w * h * 4)
        unpack_block = struct.Struct("<HHI").unpack_from
        pal_cache: dict[tuple[int, int], tuple[bytes, bytes, bytes, bytes]] = {}
        pos = 0
        for by in range(bh):
            py0 = by * 4
            for bx in range(bw):
                c0, c1, bits = unpack_block(mv, pos)
                pos += 8
                key = (c0, c1)
                pal = pal_cache.get(key)
                if pal is None:
                    r0 = ((c0 >> 11) & 31) * 255 // 31
                    g0 = ((c0 >> 5) & 63) * 255 // 63
                    b0 = (c0 & 31) * 255 // 31
                    r1 = ((c1 >> 11) & 31) * 255 // 31
                    g1 = ((c1 >> 5) & 63) * 255 // 63
                    b1 = (c1 & 31) * 255 // 31
                    p0 = bytes((r0, g0, b0, 255))
                    p1 = bytes((r1, g1, b1, 255))
                    if c0 > c1:
                        p2 = bytes(((2 * r0 + r1) // 3, (2 * g0 + g1) // 3, (2 * b0 + b1) // 3, 255))
                        p3 = bytes(((r0 + 2 * r1) // 3, (g0 + 2 * g1) // 3, (b0 + 2 * b1) // 3, 255))
                    else:
                        p2 = bytes(((r0 + r1) // 2, (g0 + g1) // 2, (b0 + b1) // 2, 255))
                        p3 = b"\x00\x00\x00\x00"
                    pal = (p0, p1, p2, p3)
                    if len(pal_cache) > 16384:
                        pal_cache.clear()
                    pal_cache[key] = pal
                x_off = bx * 16
                for ry in range(4):
                    r_base = (py0 + ry) * w * 4 + x_off
                    rb = (bits >> (ry * 8)) & 0xFF
                    buf[r_base : r_base + 16] = (
                        pal[rb & 3]
                        + pal[(rb >> 2) & 3]
                        + pal[(rb >> 4) & 3]
                        + pal[(rb >> 6) & 3]
                    )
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


def apply_rounded_corner_mask(cw: int, ch: int, buf: bytearray, radius: float = 14.0) -> None:
    """为 DXT1 方形物品/风景画图标裁出平滑抗锯齿圆角，消除四角底色黑边。"""
    for y in range(ch):
        cy = y + 0.5
        dy = 0.0
        if cy < radius:
            dy = radius - cy
        elif cy > ch - radius:
            dy = cy - (ch - radius)
        if dy == 0.0:
            continue
        for x in range(cw):
            cx = x + 0.5
            dx = 0.0
            if cx < radius:
                dx = radius - cx
            elif cx > cw - radius:
                dx = cx - (cw - radius)
            if dx == 0.0:
                continue
            dist = math.hypot(dx, dy)
            if dist <= radius - 0.6:
                continue
            off = (y * cw + x) * 4
            if dist >= radius + 0.6:
                buf[off + 3] = 0
            else:
                cov = (radius + 0.6 - dist) / 1.2
                buf[off + 3] = int(buf[off + 3] * max(0.0, min(1.0, cov)))


def extract_ff14_loading_images(
    sq: MinimalSqPack,
    li_rows: Iterable[list[str]],
    loading_dir: Path,
    force: bool = False,
    target_width: int = 2560,
) -> int:
    """从客户端 ui/loadingimage 解包 36 张原生 16:9 区域手绘概念插画（排除 #1 纯黑通用底板）并编码为高清 WebP。"""
    try:
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError(
            "Pillow is required to encode LoadingImage WebP assets. "
            "Run via: uv run --with pillow python scripts/chronicle/extract-local-assets.py"
        ) from exc

    loading_dir.mkdir(parents=True, exist_ok=True)
    written = 0
    file_col = LOADING_IMAGE_FILE_COLUMN
    for row in li_rows:
        if not row or not row[0].isdigit():
            continue
        lid = int(row[0])
        if lid <= 1 or len(row) <= file_col or not row[file_col]:
            continue
        tex_base = row[file_col].strip()
        dst = loading_dir / f"loading-{lid:02d}.webp"
        if dst.is_file() and not force:
            continue
        vpath = f"ui/loadingimage/{tex_base}_hr1.tex"
        if path_hash64(vpath) not in sq.index06:
            vpath = f"ui/loadingimage/{tex_base}.tex"
            if path_hash64(vpath) not in sq.index06:
                continue
        w, h, fmt, raw = sq.read_tex_mip0(vpath)
        rgba = decode_rgba_pixels(w, h, fmt, raw)
        im = Image.frombytes("RGBA", (w, h), bytes(rgba)).convert("RGB")
        if w > target_width:
            target_height = round(h * (target_width / float(w)))
            im = im.resize((target_width, target_height), Image.Resampling.LANCZOS)
        im.save(dst, format="WEBP", quality=88, method=4)
        written += 1
        print(f"[loading] #{lid:02d} <- {vpath} ({w}x{h} 0x{fmt:x}) -> {dst.name}")
    return written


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
        "ui/uld/buttona_hr1.tex": [
            ("btn-capsule-charcoal.png", (4, 3, 196, 47)),
        ],
        "ui/uld/buttonb_hr1.tex": [
            ("btn-capsule-gold.png", (4, 5, 156, 63)),
        ],
        "ui/uld/teleport_hr1.tex": [
            ("btn-close.png", (3, 3, 69, 69)),
            ("crest-lanoscea.png", (2, 82, 66, 146)),
            ("crest-shroud.png", (70, 82, 134, 146)),
            ("crest-thanalan.png", (138, 82, 202, 146)),
            ("crest-coerthas.png", (342, 82, 406, 146)),
            ("crest-tural.png", (478, 82, 542, 146)),
            ("crest-gyrabania.png", (2, 150, 66, 214)),
            ("crest-hingashi.png", (70, 150, 134, 214)),
            ("crest-first.png", (138, 150, 202, 214)),
            ("crest-radzathan.png", (206, 150, 270, 214)),
            ("crest-garlemald.png", (274, 150, 338, 214)),
            ("crest-sharlayan.png", (342, 150, 406, 214)),
            ("crest-alexandria.png", (478, 150, 542, 214)),
        ],
        "ui/icon/025000/025945_hr1.tex": [("icon-bgm-scroll.png", None)],
        "ui/icon/025000/025999_hr1.tex": [("btn-codex-painting.png", None)],
        "ui/icon/060000/060339_hr1.tex": [("icon-exit-ferry.png", None)],
        "ui/icon/060000/060352_hr1.tex": [("icon-exit-airship.png", None)],
        "ui/icon/060000/060414_hr1.tex": [("icon-dungeon.png", None)],
        "ui/icon/060000/060428_hr1.tex": [("icon-raid.png", None)],
        "ui/icon/060000/060430_hr1.tex": [("icon-aethernet.png", None)],
        "ui/icon/060000/060441_hr1.tex": [("icon-exit-dot.png", None)],
        "ui/icon/060000/060442_hr1.tex": [("icon-pin-link.png", None)],
        "ui/icon/060000/060446_hr1.tex": [("icon-exit-up.png", None)],
        "ui/icon/060000/060447_hr1.tex": [("icon-exit-down.png", None)],
        "ui/icon/060000/060453_hr1.tex": [("icon-aetheryte.png", None)],
        "ui/icon/060000/060456_hr1.tex": [("icon-exit-boat.png", None)],
        "ui/icon/060000/060462_hr1.tex": [("icon-produce.png", None)],
        "ui/icon/060000/060465_hr1.tex": [("icon-fish-lore.png", None)],
        "ui/icon/060000/060467_hr1.tex": [("icon-exit-door.png", None)],
        "ui/icon/061000/061809_hr1.tex": [("icon-fate.png", None)],
        "ui/icon/061000/061811_hr1.tex": [("icon-leve.png", None)],
        "ui/icon/061000/061812_hr1.tex": [("icon-polity.png", None)],
        "ui/icon/061000/061813_hr1.tex": [("icon-fauna.png", None)],
        "ui/icon/061000/061825_hr1.tex": [("icon-chronology.png", None)],
        "ui/icon/061000/061827_hr1.tex": [("icon/061000/061827_hr1.png", None)],
        "ui/icon/061000/061832_hr1.tex": [("icon-hunt.png", None)],
        "ui/icon/061000/061838_hr1.tex": [("icon-sightseeing.png", None)],
        "ui/icon/071000/071201_hr1.tex": [("icon-quest-msq.png", None)],
        "ui/icon/071000/071341_hr1.tex": [("icon-quest-plus.png", None)],
        "ui/icon/071000/071221_hr1.tex": [("icon-quest-side.png", None)],
    }
    for idx_deity in range(1, 13):
        ic_deity = 61600 + idx_deity
        sheet_slices[f"ui/icon/061000/{ic_deity:06d}_hr1.tex"] = [
            (f"deity-{idx_deity:02d}.png", None)
        ]
    for ic_bt in (
        65016, 65017, 65018, 65019, 65020,
        65036, 65037, 65039,
        65047, 65048, 65063,
        65072, 65076,
        65092, 65093, 65101,
        65113, 65115, 65131,
    ):
        folder_bt = f"{(ic_bt // 1000) * 1000:06d}"
        sheet_slices[f"ui/icon/{folder_bt}/{ic_bt:06d}_hr1.tex"] = [
            (f"icon/{folder_bt}/{ic_bt:06d}_hr1.png", None)
        ]

    written = 0
    for vpath, targets in sheet_slices.items():
        pending = [t for t in targets if force or not (ui_dir / t[0]).is_file()]
        if not pending:
            continue
        if path_hash64(vpath) not in sq.index06:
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
            elif fname in ("btn-codex-painting.png", "icon-bgm-scroll.png"):
                apply_rounded_corner_mask(cw, ch, crop_buf, radius=14.0)
            write_png_rgba(ui_dir / fname, cw, ch, rgba_to_scanlines(cw, ch, crop_buf))
            written += 1
    return written


def extract_ff14_weather_icons(
    sq: MinimalSqPack,
    csv_tables: CsvTables,
    ui_dir: Path,
    force: bool = False,
) -> int:
    """从客户端提取 Weather 表涉及的全部原生天气小图标（ui/weather-<iconId>.png）。"""
    w_cols, w_rows = csv_tables.read("Weather", CSV_BASE)
    ic_col, name_col = w_cols["Icon"], w_cols["Name"]
    icon_ids = sorted(
        {
            int(r[ic_col])
            for r in w_rows.values()
            if r and len(r) > max(ic_col, name_col) and r[ic_col].isdigit() and int(r[ic_col]) > 0 and r[name_col].strip()
        }
    )
    written = 0
    for ic in icon_ids:
        dst = ui_dir / f"weather-{ic:06d}.png"
        if dst.is_file() and not force:
            continue
        folder = f"{(ic // 1000) * 1000:06d}"
        vpath = f"ui/icon/{folder}/{ic:06d}_hr1.tex"
        if path_hash64(vpath) not in sq.index06:
            vpath = f"ui/icon/{folder}/{ic:06d}.tex"
            if path_hash64(vpath) not in sq.index06:
                continue
        w, h, fmt, raw = sq.read_tex_mip0(vpath)
        rgba = decode_rgba_pixels(w, h, fmt, raw)
        write_png_rgba(dst, w, h, rgba_to_scanlines(w, h, rgba))
        written += 1
    return written


def _clean_i18n_cell(raw_val: str) -> str:
    val = re.sub(r"[\ue000-\uf8ff]", "", raw_val)
    val = val.replace("<SoftHyphen/>", "").replace("<Indent/>", " ")
    val = re.sub(r"<[^<>]+>", "", val)
    return val.replace("\r\n", " ").replace("\n", " ").strip()


def load_multilang_by_col(
    csv_tables: CsvTables,
    ko_tables: dict[str, dict[str, list[str]]],
    sheet: str,
    col_name: str,
    target_ids: set[str],
) -> dict[str, dict[str, str]]:
    sorted_tids = sorted(target_ids, key=lambda x: (0, int(x)) if x.isdigit() else (1, x))
    result: dict[str, dict[str, str]] = {tid: {} for tid in sorted_tids}
    for loc, sub in CSV_LANG_MAP.items():
        cols, rows = csv_tables.read(sheet, sub)
        col_idx = cols[col_name]
        for tid in sorted_tids:
            row = rows.get(tid)
            if row and len(row) > col_idx and row[col_idx]:
                result[tid][loc] = _clean_i18n_cell(row[col_idx])
    ko_rows = ko_tables.get(sheet)
    if ko_rows:
        base_cols, _ = csv_tables.read(sheet, CSV_BASE)
        col_idx = base_cols[col_name]
        for tid in sorted_tids:
            row = ko_rows.get(tid)
            if row and len(row) > col_idx and row[col_idx]:
                result[tid]["ko"] = _clean_i18n_cell(row[col_idx])

    for _tid, names in result.items():
        fallback = names.get("zh-CN") or names.get("en") or names.get("ja") or ""
        for loc in LOCALES:
            if not names.get(loc):
                names[loc] = fallback
    return result


def discover_paths(repo_root: Path) -> tuple[Path, Path | None, Path, Path]:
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
    gl_src = next((s for s in sources_cfg["sources"] if s["id"] == "global"), None)
    gl_sqpack_dir = (Path(gl_src["game"]) / "sqpack") if gl_src else None
    if gl_sqpack_dir and not gl_sqpack_dir.is_dir():
        gl_sqpack_dir = None
    cur_snap = json.loads((wb_root / "data" / "current.json").read_text(encoding="utf-8"))["snapshot"]
    wb_csv_root = wb_root / "data" / "snapshots" / cur_snap / "csv"
    dm_root = android_root / "data" / "imports" / "datamining"
    return sqpack_dir, gl_sqpack_dir, wb_csv_root, dm_root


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


def nudge_overlapping_pins(
    items: list[dict],
    name_lookup: dict[str, str] | None = None,
    view_scale: float = 1.0,
    aspect_y: float = 1.0,
) -> None:
    """对同级地图上的地名签做二维矩形防重叠松弛（按父视口实际放大倍率与纵横比换算屏幕字宽包围盒），确保锚点既不重叠又不偏离原地理坐标。"""
    pinned = [it for it in items if it.get("pin")]
    if len(pinned) <= 1:
        return

    eff_scale = max(1.0, float(view_scale))
    eff_aspect = max(0.40, min(1.0, float(aspect_y)))

    def half_w(it: dict) -> float:
        label = ""
        if name_lookup:
            key = str(it.get("id") or it.get("nodeId") or it.get("placeId") or "")
            label = name_lookup.get(key, "")
        n_chars = max(3, len(label))
        return min(8.5, 1.35 + n_chars * 0.55) / eff_scale

    half_h = 1.45 / (eff_scale * eff_aspect)
    for _step in range(24):
        moved = False
        for i in range(len(pinned)):
            pi = pinned[i]["pin"]
            wi = half_w(pinned[i])
            for j in range(i + 1, len(pinned)):
                pj = pinned[j]["pin"]
                wj = half_w(pinned[j])
                min_dx = wi + wj
                min_dy = half_h * 2.0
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
                    shift = overlap_y * 0.52 + (0.08 / eff_scale)
                    pi["yPct"] = max(4.5, min(95.5, pi["yPct"] - sign_y * shift))
                    pj["yPct"] = max(4.5, min(95.5, pj["yPct"] + sign_y * shift))
                else:
                    sign_x = 1.0 if (dx > 0 or (dx == 0 and i < j)) else -1.0
                    shift = overlap_x * 0.52 + (0.10 / eff_scale)
                    pi["xPct"] = max(6.0, min(94.0, pi["xPct"] - sign_x * shift))
                    pj["xPct"] = max(6.0, min(94.0, pj["xPct"] + sign_x * shift))
        if not moved:
            break

    for it in pinned:
        it["pin"]["xPct"] = round(it["pin"]["xPct"], 2)
        it["pin"]["yPct"] = round(it["pin"]["yPct"], 2)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-images", action="store_true")
    parser.add_argument("--force-images", action="store_true")
    parser.add_argument("--ui-only", action="store_true")
    parser.add_argument("--accept-csv", type=str, default="", metavar="确认码", help="核对过 CSV 差异后，重新登记 csv_inputs.json")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    sqpack_dir, gl_sqpack_dir, wb_csv_root, dm_root = discover_paths(repo_root)
    local_out = repo_root / "local-assets" / "chronicle"
    data_out = repo_root / "src" / "lib" / "chronicle" / "data" / "gazetteer.json"

    csv_registry = load_csv_registry()
    csv_tables, csv_issues = load_tables(wb_csv_root)
    ko_tables, ko_issues = load_optional_locale_tables(
        dm_root / "ko",
        ("PlaceName", "Race", "Tribe", "BeastTribe", "ENpcResident", "Quest"),
    )
    csv_issues += ko_issues
    client_text = ClientText(sqpack_dir, gl_sqpack_dir, wb_csv_root)
    read_layouts(csv_tables, client_text.pack)
    csv_changes = compare(csv_tables, csv_registry)
    csv_issues += check_client(csv_tables, client_text.pack)
    csv_code = confirm_code(csv_changes, csv_tables, csv_registry, wb_csv_root.parent.name) if csv_changes else ""
    review(csv_issues, csv_changes, args.accept_csv, csv_code)

    if args.ui_only:
        if args.accept_csv:
            write_csv_registry(csv_tables, csv_registry, wb_csv_root.parent.name)
            print(f"[csv] 已重新登记 csv_inputs.json，共 {len(csv_changes)} 处不同")
        sq = MinimalSqPack(sqpack_dir)
        ui_cnt = extract_ff14_ui_sprites(sq, local_out / "ui", force=args.force_images)
        w_cnt = extract_ff14_weather_icons(sq, csv_tables, local_out / "ui", force=args.force_images)
        print(f"[ui-only] ui_sprites={ui_cnt}, weather_icons={w_cnt} -> {(local_out / 'ui').relative_to(repo_root)}")
        return

    m_idx, map_by_row = csv_tables.read("Map", CSV_BASE)
    map_row_by_code: dict[str, str] = {}
    for r in map_by_row.values():
        if r and len(r) > m_idx["Id"] and r[m_idx["Id"]] and r[m_idx["Id"]] not in map_row_by_code:
            map_row_by_code[r[m_idx["Id"]]] = r[0]

    pn_idx, prows_chs_map = csv_tables.read("PlaceName", CSV_BASE)
    prows_chs = list(prows_chs_map.values())
    pn_name_col = pn_idx["Name"]
    zh_to_place_id: dict[str, str] = {}
    for r in prows_chs:
        if r and len(r) > pn_name_col and r[pn_name_col] and r[pn_name_col] not in zh_to_place_id:
            zh_to_place_id[r[pn_name_col]] = r[0]

    mm_idx, mm_rows_map = csv_tables.read("MapMarker", CSV_BASE)
    markers_by_range: dict[str, list[list[str]]] = {}
    for mm in mm_rows_map.values():
        if mm and "." in mm[0]:
            rng = mm[0].split(".", 1)[0]
            markers_by_range.setdefault(rng, []).append(mm)

    ae_idx, aetheryte_by_id = csv_tables.read("Aetheryte", CSV_BASE)

    _li_idx, li_rows_map = csv_tables.read("LoadingImage", CSV_BASE)
    li_rows_raw = list(li_rows_map.values())
    li_file_col = LOADING_IMAGE_FILE_COLUMN
    valid_loading_ids: set[int] = {
        int(r[0])
        for r in li_rows_raw
        if r and r[0].isdigit() and int(r[0]) > 1 and len(r) > li_file_col and r[li_file_col].strip()
    }
    tt_idx, tt_rows_map = csv_tables.read("TerritoryType", CSV_BASE)
    tt_rows_raw = list(tt_rows_map.values())
    tt_use_col = tt_idx["TerritoryIntendedUse"]
    map_row_to_loading_id: dict[str, int] = {}
    place_id_to_loading_id: dict[str, int] = {}
    sorted_tt_rows = sorted(
        (r for r in tt_rows_raw if r and r[0].isdigit()),
        key=lambda r: (
            0
            if (
                tt_use_col >= 0
                and len(r) > tt_use_col
                and r[tt_use_col].isdigit()
                and int(r[tt_use_col]) in (0, 1, 13)
            )
            else 1,
            int(r[0]),
        ),
    )
    for tr in sorted_tt_rows:
        if len(tr) <= max(tt_idx["Map"], tt_idx["PlaceName"], tt_idx["LoadingImage"]):
            continue
        li_raw = tr[tt_idx["LoadingImage"]]
        if not li_raw.isdigit():
            continue
        lid = int(li_raw)
        if lid not in valid_loading_ids:
            continue
        t_map = tr[tt_idx["Map"]]
        t_place = tr[tt_idx["PlaceName"]]
        if t_map and t_map != "0" and t_map not in map_row_to_loading_id:
            map_row_to_loading_id[t_map] = lid
        if t_place and t_place != "0" and t_place not in place_id_to_loading_id:
            place_id_to_loading_id[t_place] = lid

    REGION_LOADING_IMAGE_IDS: dict[str, int] = {
        "la-noscea": 2,
        "black-shroud": 3,
        "thanalan": 4,
        "coerthas": 5,
        "mor-dhona": 6,
        "abalathia": 7,
        "dravania": 8,
        "gyr-abania": 9,
        "othard": 10,
        "hingashi": 11,
        "norvrandt": 19,
        "sharlayan": 22,
        "sea-of-stars": 26,
        "ancient-world": 27,
        "tural": 35,
        "yok-tural": 35,
        "xak-tural": 32,
        "unlost-world": 34,
    }

    # 1. 提取官方人类系八大种族 + 十六部族 + 第一世界同源矮人族（BeastTribe #14）+ 35 支非人类智慧友好部族六语词典
    race_ids = {str(i) for i in range(1, 9)}
    tribe_ids = {str(i) for i in range(1, 17)}
    bt_ids = {str(i) for i in range(1, 21)}

    races_i18n = load_multilang_by_col(csv_tables, ko_tables, "Race", "Masculine", race_ids)
    tribes_i18n = load_multilang_by_col(csv_tables, ko_tables, "Tribe", "Masculine", tribe_ids)

    sorted_bt_ids = sorted(bt_ids, key=int)
    bt_i18n: dict[str, dict[str, str]] = {bid: {} for bid in sorted_bt_ids}
    bt_icon_by_id: dict[str, int] = {}
    for loc, sub in CSV_LANG_MAP.items():
        bt_cols, brows = csv_tables.read("BeastTribe", sub)
        text_col = bt_cols["Adjective"]
        icon_col = bt_cols["Icon"]
        for bid in sorted_bt_ids:
            row = brows.get(bid)
            if row and len(row) > text_col and row[text_col]:
                bt_i18n[bid][loc] = row[text_col].split("：")[0].split(":")[0].strip()
            if loc == "zh-CN" and row and len(row) > icon_col and row[icon_col].isdigit():
                bt_icon_by_id[bid] = int(row[icon_col])
    ko_bt_rows = ko_tables.get("BeastTribe")
    if ko_bt_rows:
        bt_cols, _ = csv_tables.read("BeastTribe", CSV_BASE)
        text_col = bt_cols["Adjective"]
        for bid in sorted_bt_ids:
            row = ko_bt_rows.get(bid)
            if row and len(row) > text_col and row[text_col]:
                bt_i18n[bid]["ko"] = row[text_col].split("：")[0].split(":")[0].strip()
    BT_KO_FALLBACKS: dict[str, str] = {
        "1": "아말쟈족",
        "2": "실프족",
        "3": "코볼드족",
        "4": "사하긴족",
        "5": "익살족",
        "6": "바누바누족",
        "7": "그나스족",
        "8": "모그리족",
        "9": "코우진족",
        "10": "아난타족",
        "11": "나마즈오족",
        "12": "픽시족",
        "13": "키타리족",
        "14": "드워프족",
        "15": "아르카소다라족",
        "16": "오미크론족",
        "17": "레포릿족",
        "18": "펠루펠루족",
        "19": "마무쟈족",
        "20": "요카후이족",
    }
    BT_LANG_NORMALIZATIONS: dict[tuple[str, str], str] = {
        ("2", "en"): "Sylphs",
        ("3", "en"): "Kobolds",
        ("7", "en"): "Gnath",
        ("8", "en"): "Moogles",
        ("8", "fr"): "Mogs",
        ("9", "fr"): "Kojin",
        ("12", "en"): "Pixies",
        ("14", "en"): "Dwarves",
    }
    for _bid, names in bt_i18n.items():
        for (_nbid, _nloc), _nval in BT_LANG_NORMALIZATIONS.items():
            if _nbid == _bid:
                names[_nloc] = _nval
        if not names.get("ko") and _bid in BT_KO_FALLBACKS:
            names["ko"] = BT_KO_FALLBACKS[_bid]
        fb = names.get("zh-CN") or names.get("en") or ""
        for loc in LOCALES:
            if not names.get(loc):
                names[loc] = fb

    peoples_dict: dict[str, dict] = {}
    # 种族与部族的从属关系，与客户端 CharaMakeType 表一致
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
                loc: f"{races_i18n[rid][loc]} | {tribes_i18n[tid][loc]}"
                for loc in LOCALES
            }
            peoples_dict[f"tribe-{tid}"] = {
                "id": f"tribe-{tid}", "kind": "clan", "raceId": f"race-{rid}", "names": combined,
            }

    extra_peoples: dict[str, tuple[str, dict[str, str]]] = {
        # === 第一世界（诺弗兰特）人类系同源八族（客户端 0a0000 / BeastTribe #14 / ENpcResident 六语核实） ===
        "first-hume": ("race", i18n_lit("尘族", "Hume", "ヒュム族", "흄족", "Hume", "Hume")),
        "first-elf": ("race", i18n_lit("菁灵族", "Elf", "エルフ族", "엘프족", "Elfe", "Elf")),
        "bt-14": ("race", bt_i18n["14"]),
        "first-mystel": ("race", i18n_lit("猫秘族", "Mystel", "ミステル族", "미스텔족", "Mystel", "Mystel")),
        "first-galdjent": ("race", i18n_lit("迦震族", "Galdjent", "ガルジェント族", "갈젠트족", "Galdjent", "Galdjent")),
        "first-drahn": ("race", i18n_lit("朵龙族", "Drahn", "ドラン族", "드란족", "Drahn", "Drahn")),
        "first-ronso": ("race", i18n_lit("隆索族", "Ronso", "ロンゾ族", "론조족", "Ronso", "Ronso")),
        "first-viis": ("race", i18n_lit("维斯族", "Viis", "ヴィース族", "비스족", "Viis", "Viis")),
        # === 图拉尔大陆（尤卡图拉尔 / 萨卡图拉尔）人类系同源四民 ===
        "tural-tonawawta": ("race", i18n_lit("迎曦之民", "Tonawawta", "トナワータ族", "토나와터족", "Tonawawta", "Tonawawta")),
        "tural-hhetsarro": ("race", i18n_lit("崇灵之民", "Hhetsarro", "ヘイザ・アロ族", "헤이자알로족", "Hhetsarro", "Hhetsarro")),
        "tural-xbraal": ("race", i18n_lit("灵豹之民", "Xbr'aal", "シュバラール族", "슈발라족", "Xbr'aal", "Xbr'aal")),
        "tural-shetona": ("race", i18n_lit("众阳之民", "Shetona", "シャトナ族", "셔토나족", "Shetona", "Shetona")),
        # === 亚历山德里亚 / 无失世界（第九世界矿石命名三族） ===
        "alex-hyune": ("race", i18n_lit("珲族", "Hyune", "ヒューネ族", "휴네족", "Hyune", "Hyune")),
        "alex-eldite": ("race", i18n_lit("晶灵族", "Eldite", "エレダイト族", "엘레다이트족", "Eldite", "Eldite")),
        "alex-milalla": ("race", i18n_lit("米拉拉族", "Milalla", "ミララ族", "밀라라족", "Milalla", "Milalla")),
        # === 北洲纯血民族与太古人类先祖 ===
        "garlean": ("race", i18n_lit("加雷马族", "Garlean", "ガレアン族", "갈레안족", "Garlemaldais", "Garlear")),
        "kin-ancients": ("kin", i18n_lit("古代人", "Ancients", "古代人", "고대인")),
    }
    for pid, (pkind, pnames) in extra_peoples.items():
        peoples_dict[pid] = {"id": pid, "kind": pkind, "names": pnames}

    # === 独立第二排：35 支非人类智慧友好部族（19 支 BeastTribe 声望部族带原生徽章 + 16 支百科/客户端定居智慧部族；矮人族 bt-14 已归入上方人类系） ===
    for bid in sorted_bt_ids:
        if bid == "14":
            continue
        ic_id = bt_icon_by_id[bid]
        folder_ic = f"{(ic_id // 1000) * 1000:06d}"
        peoples_dict[f"bt-{bid}"] = {
            "id": f"bt-{bid}",
            "kind": "allied",
            "icon": f"ui/icon/{folder_ic}/{ic_id:06d}_hr1.png",
            "names": bt_i18n[bid],
        }
    tier_b_allied_societies: dict[str, dict[str, str]] = {
        "allied-goblins": i18n_lit("哥布林族", "Goblins", "ゴブリン族", "고블린족", "Gobelins", "Goblins"),
        "allied-qiqirn": i18n_lit("卢恩族", "Qiqirn", "キキルン族", "키키룬족", "Qiqirns", "Qiqirn"),
        "allied-gigants": i18n_lit("巨人族", "Gigants", "ギガント族", "기간트족", "Géants", "Giganten"),
        "allied-lupin": i18n_lit("狼人族", "Lupin", "人狼族", "늑대인간족", "Lupins", "Wolfsleute"),
        "allied-tengu": i18n_lit("天狗族", "Tengu", "天狗族", "텐구족", "Tengu", "Tengu"),
        "allied-bangaa": i18n_lit("邦加族", "Bangaa", "バンガ族", "방가족", "Bangaas", "Bangaa"),
        "allied-seeq": i18n_lit("席克族", "Seeq", "シーク族", "시크족", "Seeqs", "Seek"),
        "allied-zun": i18n_lit("勇人族", "Zun", "ズン族", "준족", "Zuns", "Zun"),
        "allied-mord": i18n_lit("鼹灵族", "Mord", "モルド族", "모르드족", "Mords", "Mordh"),
        "allied-ondos": i18n_lit("鳍人族", "Ondo", "オンド族", "온도족", "Ondos", "Ondo"),
        "allied-nu-mou": i18n_lit("恩莫族", "Nu Mou", "ン・モゥ族", "은모우족", "Nu Mou", "Nu Mou"),
        "allied-fuath": i18n_lit("水妖族", "Fuath", "フーア族", "푸아족", "Fuaths", "Fuath"),
        "allied-hobgoblins": i18n_lit("大哥布林族", "Hobgoblins", "ホブゴブリン族", "홉고블린족", "Hobgobelins", "Hobgoblins"),
        "allied-hanuhanu": i18n_lit("哈努族", "Hanuhanu", "ハヌハヌ族", "하누하누족", "Hanu Hanu", "Hanuhanu"),
        "allied-moblins": i18n_lit("莫布林族", "Moblins", "モブリン族", "모블린족", "Mobelins", "Moblins"),
        "allied-ea": i18n_lit("异亚族", "Ea", "イーア族", "이아족", "Éas", "Ea"),
    }
    for apid, anames in tier_b_allied_societies.items():
        peoples_dict[apid] = {"id": apid, "kind": "allied", "names": anames}

    # 2. 定义 18 大官方 Region（每个 Region 拥有独立 2048x2048 羊皮纸区域总图 region00..region17）
    # (nodeId, parentId, mapRowId, parentMapCrop(y0,y1), parentMarkerRange, peoples)
    WORLD01_CROP = (587, 1459)   # height = 872
    WORLD04_CROP = (463, 1585)   # height = 1122
    WORLD02_CROP = (448, 1600)   # height = 1152

    region_specs = [
        # === 阿尔迪纳德次大陆（艾欧泽亚）下辖 8 大已实装地区 ===
        ("la-noscea", "aldenard", "87", WORLD01_CROP, "137", ["tribe-9", "tribe-1", "tribe-5", "tribe-7", "bt-3", "bt-4", "allied-qiqirn"]),
        ("black-shroud", "aldenard", "89", WORLD01_CROP, "137", ["tribe-3", "tribe-4", "tribe-1", "tribe-8", "bt-2", "bt-8", "bt-5"]),
        ("thanalan", "aldenard", "88", WORLD01_CROP, "137", ["tribe-6", "tribe-2", "tribe-1", "tribe-10", "bt-1", "allied-gigants"]),
        ("coerthas", "aldenard", "90", WORLD01_CROP, "137", ["race-2", "tribe-1", "bt-5"]),
        ("mor-dhona", "aldenard", "91", WORLD01_CROP, "137", ["tribe-1", "tribe-3", "tribe-6", "tribe-7", "allied-gigants"]),
        ("abalathia", "aldenard", "258", WORLD01_CROP, "137", ["race-2", "bt-6"]),
        ("dravania", "aldenard", "259", WORLD01_CROP, "137", ["race-1", "race-2", "bt-7", "bt-8", "allied-goblins"]),
        ("gyr-abania", "aldenard", "385", WORLD01_CROP, "137", ["tribe-2", "tribe-7", "bt-10", "allied-qiqirn"]),
        # === 北洋地域下辖萨雷安群岛（百科 I 官方写明萨雷安“种族构成：不明”，故保持为空） ===
        ("sharlayan", "northern-empty", "732", WORLD01_CROP, "137", []),
        # === 三大洲其余拥有独立 region 羊皮纸详图的地域（百科 II 远东之国：东方系人族 50%、东方系鲁加族 15%、敖龙族晨曦之民 10%） ===
        ("hingashi", "three-continents", "387", WORLD01_CROP, "137", ["race-1", "race-5", "tribe-11", "allied-tengu"]),
        ("sea-of-stars", "three-continents", "734", WORLD01_CROP, "137", ["kin-ancients", "bt-17", "bt-16", "allied-ea"]),
        # === 海德林（world04）-> 图拉尔大陆 & 无失世界 ===
        ("yok-tural", "tural", "920", WORLD04_CROP, "605", ["tural-xbraal", "tural-tonawawta", "bt-19", "bt-18", "bt-20", "allied-hanuhanu", "allied-moblins"]),
        ("xak-tural", "tural", "921", WORLD04_CROP, "605", ["tural-tonawawta", "tural-hhetsarro", "tural-shetona", "alex-hyune", "alex-eldite", "alex-milalla"]),
        ("unlost-world", "hydaelyn", "922", WORLD04_CROP, "605", ["alex-hyune", "alex-eldite", "alex-milalla"]),
        # === 第一世界（world02）-> 诺弗兰特 ===
        ("norvrandt", "first-world", "543", WORLD02_CROP, "382", ["first-hume", "first-elf", "bt-14", "first-mystel", "first-galdjent", "first-drahn", "first-ronso", "first-viis", "bt-12", "bt-13", "allied-zun", "allied-mord", "allied-ondos", "allied-nu-mou", "allied-fuath", "allied-hobgoblins"]),
        # === 独立顶层世界图卷：古代世界（region14，未分割世界，与原初世界 / 第一世界并列） ===
        ("ancient-world", None, "735", (0, 2048), "", ["kin-ancients"]),
    ]

    # 跳过主城内部小型指令室与住宅扩建区重复子图（保留 y6e2/00 深空天坑最深处以响应无失世界官方 MapMarker 608.1）
    SKIP_CHILD_MAP_CODES = {
        "s1t1/02", "s1h1/02",
        "f1h1/02",
        "w1t1/02", "w1t2/02", "w1h1/02",
        "r1h1/02",
        "e1h1/02",
        "n4t2/02", "n4t2/03",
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
        "641": "delubrum-reginae",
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
        "936": "cenote-deepest",
        "1031": "sinus-ardorum",
        "1086": "phaenna",
        "1160": "oizys",
        "1266": "auxesia",
        "414": "eureka-anemos",
        "467": "eureka-pagos",
        "484": "eureka-pyros",
        "515": "eureka-hydatos",
        "793": "unnamed-island",
        "654": "firmament",
        "584": "diadem",
        "803": "sildihn-subterrane",
        "843": "mount-rokkon",
        "867": "aloalo-island",
        "1025": "phantom-village",
        "967": "crescent-south",
        "1135": "crescent-north",
    }

    ZONE_PEOPLE_OVERRIDES = {
        "outer-la-noscea": ["bt-3"],
        "upper-la-noscea": ["bt-3", "bt-19", "allied-qiqirn"],
        "western-la-noscea": ["bt-4"],
        "zone-f1f2": ["bt-2", "bt-8"],
        "zone-f1f4": ["bt-5"],
        "zone-w1f1": ["allied-gigants"],
        "zone-w1f3": ["bt-1"],
        "zone-w1f4-01": ["bt-1"],
        "zone-l1f1-01": ["allied-gigants"],
        "zone-r1f1": ["bt-5"],
        "zone-a2f1": ["bt-6"],
        "zone-d2f1": ["bt-7"],
        "zone-d2f2": ["allied-goblins"],
        "zone-d2t1": ["allied-goblins"],
        "zone-d2f3": ["bt-8"],
        "zone-g3f1": ["bt-10"],
        "zone-g3f2": ["bt-10", "allied-qiqirn"],
        "azim-steppe": ["tribe-12", "bt-11"],
        "yanxia": ["race-1", "race-5", "tribe-11", "bt-11", "allied-lupin"],
        "ruby-sea": ["race-1", "race-5", "tribe-11", "bt-9"],
        "doman-enclave": ["race-1", "race-5", "tribe-11", "allied-lupin"],
        "rabanastre": ["race-1", "tribe-15", "tribe-16", "allied-bangaa", "allied-seeq"],
        "golmore": [],
        "ridorana": [],
        "zone-m5f2": ["garlean"],
        "zone-m5t1": ["race-1", "race-6", "bt-15"],
        "zone-m5f1": ["race-1", "race-6", "bt-15"],
        "bozja": ["tribe-13", "tribe-14", "race-1", "race-5"],
        "zadnor": ["tribe-13", "tribe-14", "race-1", "race-5"],
        "delubrum-reginae": [],
        "crystarium": ["first-hume", "first-elf", "first-mystel", "first-galdjent", "first-drahn", "first-ronso", "first-viis", "allied-zun"],
        "eulmore": ["first-hume", "first-mystel", "first-drahn", "first-galdjent", "first-elf", "first-viis"],
        "lakeland": ["first-elf", "first-hume", "allied-hobgoblins"],
        "kholusia": ["first-hume", "bt-14", "first-mystel", "allied-hobgoblins"],
        "amh-araeng": ["first-hume", "first-mystel", "first-ronso", "allied-mord", "allied-zun"],
        "il-mheg": ["bt-12", "allied-nu-mou", "allied-fuath"],
        "raktika": ["first-viis", "first-ronso", "bt-13"],
        "tempest": ["allied-ondos"],
        "zone-n5f1": ["kin-ancients"],
        "zone-u5f1": ["bt-17"],
        "zone-u5f2": ["bt-16", "allied-ea"],
        "zone-y6t1": ["tural-xbraal", "tural-tonawawta", "tural-hhetsarro", "tural-shetona", "bt-19", "bt-18", "allied-hanuhanu", "allied-moblins", "bt-20"],
        "zone-y6f1": ["bt-18", "bt-20"],
        "zone-y6f2": ["allied-hanuhanu", "allied-moblins"],
        "zone-y6f3": ["tural-xbraal", "bt-19"],
        "zone-x6t1": ["alex-hyune", "alex-eldite", "alex-milalla", "tural-shetona", "tural-tonawawta"],
        "zone-x6f1": ["tural-tonawawta", "tural-hhetsarro", "tural-shetona"],
        "zone-x6f2": ["tural-shetona", "alex-hyune", "alex-eldite", "alex-milalla"],
        "zone-x6f3": ["alex-hyune", "alex-eldite", "alex-milalla"],
        "sinus-ardorum": ["bt-17"],
        "phaenna": [],
        "oizys": [],
        "auxesia": [],
        "eureka-anemos": [],
        "eureka-pagos": [],
        "eureka-pyros": [],
        "eureka-hydatos": [],
        "unnamed-island": [],
        "firmament": ["race-2", "tribe-1"],
        "diadem": [],
        "sildihn-subterrane": [],
        "mount-rokkon": ["allied-tengu"],
        "aloalo-island": [],
        "phantom-village": [],
        "crescent-south": [],
        "crescent-north": [],
        "cenote-deepest": [],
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
    register_texture("386", (0, 2048))     # region08 (保持注册以兼容纹理清单)
    register_texture("733", (0, 2048))     # region12 (保持注册以兼容纹理清单)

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
            r_pin = None
        elif r_node_id == "norvrandt":
            r_pin = {"xPct": 14.2, "yPct": 17.2}
        elif r_node_id == "unlost-world":
            r_pin = {"xPct": 14.8, "yPct": 37.6}
        elif r_node_id == "xak-tural":
            r_pin = {"xPct": 13.8, "yPct": 29.5}
        elif r_node_id == "yok-tural":
            r_pin = {"xPct": 15.2, "yPct": 62.6}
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
            # 族群按本级单列的来源挂接，父级列表不代表此区或聚落的居民。
            z_peoples = ZONE_PEOPLE_OVERRIDES.get(z_node_id, [])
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

        # 补充官方 MapMarker 未直挂在 region 图上、但地理从属明确且客户端拥有独立 2048x2048 羊皮纸地图的探索/复兴/行星区域
        EXTRA_REGION_ZONES: dict[str, list[tuple[str, str, dict[str, float]]]] = {
            "sea-of-stars": [
                ("c1w1/21", "sinus-ardorum", {"xPct": 24.0, "yPct": 38.0}),
                ("c1w2/22", "phaenna", {"xPct": 22.0, "yPct": 22.0}),
                ("c1w3/23", "oizys", {"xPct": 38.0, "yPct": 22.0}),
                ("c1w4/22", "auxesia", {"xPct": 74.0, "yPct": 72.0}),
            ],
            "la-noscea": [
                ("h1m2/11", "unnamed-island", {"xPct": 45.5, "yPct": 92.8}),
            ],
            "coerthas": [
                ("r1hx/47", "firmament", {"xPct": 71.5, "yPct": 37.5}),
            ],
            "abalathia": [
                ("a2fx/00", "diadem", {"xPct": 46.0, "yPct": 32.0}),
            ],
            "thanalan": [
                ("w5d1/00", "sildihn-subterrane", {"xPct": 42.0, "yPct": 69.5}),
            ],
            "hingashi": [
                ("e5d1/01", "mount-rokkon", {"xPct": 30.8, "yPct": 58.8}),
            ],
            "yok-tural": [
                ("o6b2/01", "crescent-north", {"xPct": 79.0, "yPct": 6.2}),
                ("o6e1/00", "phantom-village", {"xPct": 72.5, "yPct": 11.2}),
                ("o6b1/01", "crescent-south", {"xPct": 84.5, "yPct": 11.8}),
            ],
        }
        for ex_code, ex_id, ex_pin in EXTRA_REGION_ZONES.get(r_node_id, []):
            ex_mrow_id = map_row_by_code.get(ex_code)
            if ex_mrow_id and ex_mrow_id not in seen_zone_map_rows:
                seen_zone_map_rows.add(ex_mrow_id)
                ex_tex = register_texture(ex_mrow_id, (0, 2048))
                region_child_zones.append(
                    {
                        "nodeId": ex_id,
                        "parentId": r_node_id,
                        "texId": ex_tex,
                        "mapRowId": ex_mrow_id,
                        "pin": ex_pin,
                        "peoples": ZONE_PEOPLE_OVERRIDES.get(ex_id, []),
                    }
                )

        if r_node_id != "hingashi":
            nudge_overlapping_pins(region_child_zones)
        for zc in region_child_zones:
            zone_configs.append(
                (zc["nodeId"], zc["parentId"], zc["texId"], zc["mapRowId"], zc["pin"], zc["peoples"])
            )

    # 补充挂载在 8K 总海图（奥萨德次大陆 / 伊尔萨巴德大陆 / 达尔马斯卡 / 瓦尔岛 / 南洋群岛）上的已实装 2048x2048 区域详图
    WORLD_OVERVIEW_IMPLEMENTED_ZONES = (
        # 奥萨德次大陆已实装区域（落点对应 world01 海图上的真实题记/城徽）
        ("e3f3/00", "azim-steppe", "othard", {"xPct": 74.5, "yPct": 42.5}, ZONE_PEOPLE_OVERRIDES["azim-steppe"]),
        ("e3f2/00", "yanxia", "othard", {"xPct": 77.8, "yPct": 49.8}, ZONE_PEOPLE_OVERRIDES["yanxia"]),
        ("e3ea/00", "doman-enclave", "othard", {"xPct": 77.2, "yPct": 54.8}, ZONE_PEOPLE_OVERRIDES["doman-enclave"]),
        ("e3f1/00", "ruby-sea", "othard", {"xPct": 81.2, "yPct": 57.5}, ZONE_PEOPLE_OVERRIDES["ruby-sea"]),
        # 达尔马斯卡与葛尔摩大密林已实装区域（world04）
        ("z3r1/01", "rabanastre", "dalmasca", {"xPct": 68.8, "yPct": 46.8}, ZONE_PEOPLE_OVERRIDES["rabanastre"]),
        ("z3r3/01", "golmore", "golmore-jungle", {"xPct": 73.2, "yPct": 49.8}, ZONE_PEOPLE_OVERRIDES["golmore"]),
        ("z3r2/01", "ridorana", "dalmasca", {"xPct": 68.8, "yPct": 51.8}, ZONE_PEOPLE_OVERRIDES["ridorana"]),
        # 伊尔萨巴德大陆已实装区域（world01）
        ("m5f2/00", "zone-m5f2", "ilsabard", {"xPct": 39.5, "yPct": 31.2}, ZONE_PEOPLE_OVERRIDES["zone-m5f2"]),
        ("m5t1/00", "zone-m5t1", "ilsabard", {"xPct": 54.5, "yPct": 69.8}, ZONE_PEOPLE_OVERRIDES["zone-m5t1"]),
        ("m5f1/00", "zone-m5f1", "ilsabard", {"xPct": 53.8, "yPct": 74.8}, ZONE_PEOPLE_OVERRIDES["zone-m5f1"]),
        ("n4b4/01", "bozja", "ilsabard", {"xPct": 58.5, "yPct": 55.2}, ZONE_PEOPLE_OVERRIDES["bozja"]),
        ("n4b6/01", "zadnor", "ilsabard", {"xPct": 60.2, "yPct": 50.2}, ZONE_PEOPLE_OVERRIDES["zadnor"]),
        ("n4b5/01", "delubrum-reginae", "ilsabard", {"xPct": 56.2, "yPct": 52.0}, ZONE_PEOPLE_OVERRIDES["delubrum-reginae"]),
        # 瓦尔岛（禁地优雷卡，海图未记载漂流孤岛，从黄金港第一防波堤乘船登岛） -> 四象限区域详图
        ("z3fa/00", "eureka-anemos", "isle-of-val", None, ZONE_PEOPLE_OVERRIDES["eureka-anemos"]),
        ("z3fb/00", "eureka-pagos", "isle-of-val", None, ZONE_PEOPLE_OVERRIDES["eureka-pagos"]),
        ("z3fc/00", "eureka-pyros", "isle-of-val", None, ZONE_PEOPLE_OVERRIDES["eureka-pyros"]),
        ("z3fd/01", "eureka-hydatos", "isle-of-val", None, ZONE_PEOPLE_OVERRIDES["eureka-hydatos"]),
        # 南洋群岛 -> 阿罗阿罗岛（world04）
        ("o5d1/01", "aloalo-island", "south-sea-isles", {"xPct": 63.2, "yPct": 56.8}, ZONE_PEOPLE_OVERRIDES["aloalo-island"]),
    )
    for d_code, d_id, d_parent, d_pin, d_peo in WORLD_OVERVIEW_IMPLEMENTED_ZONES:
        d_mrow_id = map_row_by_code.get(d_code)
        if d_mrow_id and d_mrow_id not in seen_zone_map_rows:
            seen_zone_map_rows.add(d_mrow_id)
            d_tex = register_texture(d_mrow_id, (0, 2048))
            zone_configs.append((d_id, d_parent, d_tex, d_mrow_id, dict(d_pin) if d_pin is not None else None, d_peo))

    # 3. 解码全部地图纹理与原生 FF14 UI 雪碧图切片至 local-assets/chronicle/
    #    - Region 总图（region/00..17）：合成 MapMarker 063xxx 官方地域图版层（补全星外天域/古代世界/无失世界及各区海陆图版）
    #    - 野外/探索地图（含 m_m.tex）：将 _m.tex 地形层与 m_m.tex 羊皮纸肌理+雕花边框+艾欧泽亚卷轴标题层按游戏着色器正片叠底合成
    MULTI_ROUTE_GROUND_SUBS: dict[str, tuple[str, list[str]]] = {
        "e5d1_01": ("e5d1", ["01", "02", "06", "07", "08"]),
        "o5d1_01": ("o5d1", ["01", "02", "03", "06", "08", "09", "10"]),
    }

    if not args.skip_images:
        sq = MinimalSqPack(sqpack_dir)
        ui_cnt = extract_ff14_ui_sprites(sq, local_out / "ui", force=args.force_images)
        w_cnt = extract_ff14_weather_icons(sq, csv_tables, local_out / "ui", force=args.force_images)
        print(f"[ui-sprites] newly extracted={ui_cnt}, weather={w_cnt} -> {(local_out / 'ui').relative_to(repo_root)}")
        loading_cnt = extract_ff14_loading_images(
            sq, li_rows_raw, local_out / "loading", force=args.force_images
        )
        print(f"[loading-art] newly extracted={loading_cnt} -> {(local_out / 'loading').relative_to(repo_root)}")

        # 预计算 256x256 羊皮纸叠层查找表，避免 Python 逐像素除法开销
        lut_r = [bytes(min(255, (a * b) // 230) for b in range(256)) for a in range(256)]
        lut_g = [bytes(min(255, (a * b) // 224) for b in range(256)) for a in range(256)]
        lut_b = [bytes(min(255, (a * b) // 212) for b in range(256)) for a in range(256)]
        plate_cache: dict[int, tuple[int, int, bytearray]] = {}

        decoded_cnt = 0
        for tex_id, mrow_id, vpath, (y0, y1) in texture_registry.values():
            dest = local_out / "maps" / f"{tex_id}.png"
            if dest.is_file() and not args.force_images:
                continue

            mrow_cur = map_by_row[mrow_id]
            mcode_cur = mrow_cur[m_idx["Id"]]
            w, h, fmt, raw = sq.read_tex_mip0(vpath)
            if fmt != 0x3420:
                raise ValueError(f"Unexpected texture format 0x{fmt:x} for {vpath}")
            cw, ch, scan_base = decode_dxt1_scanlines(w, h, raw, y0, y1)

            if mcode_cur.startswith("region/"):
                # 1) Region 羊皮纸总图：先合并该 Region 下全部 063xxx 图版到单一透明缓冲（防止同坐标多层重复提亮），再做暖羊皮纸墨色融合
                mmr_cur = mrow_cur[m_idx["MapMarkerRange"]]
                plate_canvas = bytearray(cw * ch * 4)
                has_any_plate = False
                for mr in markers_by_range.get(mmr_cur, []):
                    ic = int(mr[mm_idx["Icon"]] or "0")
                    if not (63000 <= ic < 64000):
                        continue
                    cx, cy = int(mr[mm_idx["X"]]), int(mr[mm_idx["Y"]])
                    if cx == 0 and cy == 0:
                        continue
                    cached = plate_cache.get(ic)
                    if cached is None:
                        vp_ic = f"ui/icon/063000/{ic:06d}.tex"
                        if path_hash64(vp_ic) not in sq.index06:
                            continue
                        pw, ph, pfmt, praw = sq.read_tex_mip0(vp_ic)
                        cached = (pw, ph, decode_rgba_pixels(pw, ph, pfmt, praw))
                        plate_cache[ic] = cached
                    pw, ph, prgba = cached
                    x0 = cx - pw // 2
                    py0 = (cy - y0) - ph // 2
                    sx_start = max(0, -x0)
                    sx_end = min(pw, cw - x0)
                    sy_start = max(0, -py0)
                    sy_end = min(ph, ch - py0)
                    if sx_start >= sx_end or sy_start >= sy_end:
                        continue
                    has_any_plate = True
                    for sy in range(sy_start, sy_end):
                        dy = py0 + sy
                        srow = sy * pw * 4
                        drow = dy * cw * 4
                        for sx in range(sx_start, sx_end):
                            soff = srow + sx * 4
                            sa = prgba[soff + 3]
                            if sa == 0:
                                continue
                            doff = drow + (x0 + sx) * 4
                            da = plate_canvas[doff + 3]
                            if da == 0 or sa == 255:
                                plate_canvas[doff : doff + 4] = prgba[soff : soff + 4]
                            else:
                                inv = 255 - sa
                                out_a = sa + (da * inv) // 255
                                plate_canvas[doff] = (prgba[soff] * sa + plate_canvas[doff] * inv) // 255
                                plate_canvas[doff + 1] = (prgba[soff + 1] * sa + plate_canvas[doff + 1] * inv) // 255
                                plate_canvas[doff + 2] = (prgba[soff + 2] * sa + plate_canvas[doff + 2] * inv) // 255
                                plate_canvas[doff + 3] = out_a

                if has_any_plate:
                    stride = 1 + cw * 3
                    out_buf = bytearray(scan_base)
                    for dy in range(ch):
                        rbase = dy * stride + 1
                        pbase = dy * cw * 4
                        for dx in range(cw):
                            poff = pbase + dx * 4
                            sa = plate_canvas[poff + 3]
                            if sa == 0:
                                continue
                            roff = rbase + dx * 3
                            dr, dg, db = out_buf[roff], out_buf[roff + 1], out_buf[roff + 2]
                            pr, pg, pb = plate_canvas[poff], plate_canvas[poff + 1], plate_canvas[poff + 2]
                            tr = min(255, (dr * 285 * pr) // (255 * 226))
                            tg = min(255, (dg * 280 * pg) // (255 * 226))
                            tb = min(255, (db * 268 * pb) // (255 * 226))
                            if sa == 255:
                                out_buf[roff] = tr
                                out_buf[roff + 1] = tg
                                out_buf[roff + 2] = tb
                            else:
                                inv = 255 - sa
                                out_buf[roff] = (tr * sa + dr * inv) // 255
                                out_buf[roff + 1] = (tg * sa + dg * inv) // 255
                                out_buf[roff + 2] = (tb * sa + db * inv) // 255
                    scan_base = bytes(out_buf)

            elif not mcode_cur.startswith("world/"):
                # 2) 野外 / 探索 / 多路线区域地图：合并多路线地表层（若配置）并叠乘 m_m.tex 羊皮纸边框与标题卷轴层
                stride = 1 + cw * 3
                work_m = bytearray(scan_base)
                if tex_id in MULTI_ROUTE_GROUND_SUBS:
                    f_code, sub_list = MULTI_ROUTE_GROUND_SUBS[tex_id]
                    extra_scans: list[bytes] = []
                    for sub_s in sub_list[1:]:
                        vp_sub = f"ui/map/{f_code}/{sub_s}/{f_code}{sub_s}_m.tex"
                        if path_hash64(vp_sub) in sq.index06:
                            sw, sh, _sfmt, sraw = sq.read_tex_mip0(vp_sub)
                            _, _, s_scan = decode_dxt1_scanlines(sw, sh, sraw, y0, y1)
                            extra_scans.append(s_scan)
                    if extra_scans:
                        all_scans = [scan_base, *extra_scans]
                        for py in range(ch):
                            rbase = py * stride + 1
                            for px in range(cw):
                                off = rbase + px * 3
                                best_r, best_g, best_b = 230, 218, 180
                                best_prio = 0
                                for sc_i in all_scans:
                                    r_v, g_v, b_v = sc_i[off], sc_i[off + 1], sc_i[off + 2]
                                    d_bg = abs(r_v - 230) + abs(g_v - 218) + abs(b_v - 180)
                                    if d_bg <= 6:
                                        continue
                                    if r_v < 148:
                                        prio = 300 + (150 - r_v)
                                    elif r_v >= 234:
                                        prio = 200 + r_v
                                    else:
                                        prio = 50 + d_bg
                                    if prio > best_prio:
                                        best_prio = prio
                                        best_r, best_g, best_b = r_v, g_v, b_v
                                work_m[off] = best_r
                                work_m[off + 1] = best_g
                                work_m[off + 2] = best_b

                vp_mm = vpath[:-6] + "m_m.tex"
                if path_hash64(vp_mm) in sq.index06:
                    mw, mh, mfmt, mraw = sq.read_tex_mip0(vp_mm)
                    if mfmt == 0x3420 and mw == w and mh == h:
                        _, _, scan_mm = decode_dxt1_scanlines(mw, mh, mraw, y0, y1)
                        # 排除 r2t2 / d2t1 等预烘焙主城的纯黑占位 m_m.tex
                        sample_off = min(len(scan_mm) - 3, 50 * stride + 301)
                        if scan_mm[sample_off] > 40:
                            for py in range(ch):
                                rbase = py * stride + 1
                                r_end = rbase + cw * 3
                                for off in range(rbase, r_end, 3):
                                    work_m[off] = lut_r[work_m[off]][scan_mm[off]]
                                    work_m[off + 1] = lut_g[work_m[off + 1]][scan_mm[off + 1]]
                                    work_m[off + 2] = lut_b[work_m[off + 2]][scan_mm[off + 2]]
                scan_base = bytes(work_m)

            write_png_rgb(dest, cw, ch, scan_base)
            decoded_cnt += 1
            print(f"[map] {tex_id:<12} <- {vpath} ({cw}x{ch})")
        print(f"[maps] total registered={len(texture_registry)}, newly decoded={decoded_cnt}")

    tiles_manifest_path = local_out / "tiles" / "manifest.json"
    webp_ids_set: set[str] = set()
    tiles_meta_by_id: dict[str, dict] = {}
    if tiles_manifest_path.is_file():
        t_manifest = json.loads(tiles_manifest_path.read_text(encoding="utf-8"))
        webp_ids_set = set(t_manifest.get("webpIds") or [])
        tiles_meta_by_id = dict(t_manifest.get("tiles") or {})

    maps_out: list[dict] = []
    for (tex_id, _mrow_id, _vp, (y0, y1)) in texture_registry.values():
        use_webp = tex_id in webp_ids_set or (local_out / "maps-webp" / f"{tex_id}.webp").is_file()
        m_entry: dict = {
            "id": tex_id,
            "file": f"maps-webp/{tex_id}.webp" if use_webp else f"maps/{tex_id}.png",
            "width": 2048,
            "height": y1 - y0,
        }
        if tex_id in tiles_meta_by_id:
            m_entry["tiles"] = tiles_meta_by_id[tex_id]
        maps_out.append(m_entry)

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

    needed_place_ids: set[str] = {
        "27", "39", "51", "62", "281", "308", "421", "462", "1374", "1743",
        "2292", "2297", "2438", "2626", "2750", "2757", "2830", "2840", "2851",
        "2865", "2936", "3641", "3642", "3643", "3700", "4299",
    }
    for zh_key in (
        "原初世界", "三大洲", "海德林", "第一世界", "诺弗兰特", "古代世界",
        "艾欧泽亚", "奥萨德", "达尔马斯卡", "伊尔萨巴德", "远东之国",
        "北洋地域", "星外天域", "图拉尔", "尤卡图拉尔", "萨卡图拉尔", "无失世界",
        "终末焦土", "月神沙漠", "尾山山脉", "帕戈尔赞", "谢尔达莱群岛",
    ):
        if zh_key in zh_to_place_id:
            needed_place_ids.add(zh_to_place_id[zh_key])

    for rn in region_nodes_built:
        if rn["id"] == "ancient-world":
            continue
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
        r[0]: r[pn_name_col] for r in prows_chs if r and len(r) > pn_name_col and r[pn_name_col]
    }

    LOCALITY_PEOPLE_OVERRIDES: dict[tuple[str, str], list[str]] = {
        ("western-la-noscea", "萨普沙产卵地"): ["bt-4"],
        ("western-la-noscea", "海蛇巢穴"): ["bt-4"],
        ("western-la-noscea", "诺布养育场"): ["bt-4"],
        ("upper-la-noscea", "梅梅卢恩交易站"): ["allied-qiqirn"],
        ("upper-la-noscea", "吉吉卢恩交易站"): ["allied-qiqirn"],
        ("outer-la-noscea", "武伽玛罗武装矿山"): ["bt-3"],
        ("outer-la-noscea", "第789洞穴团采矿地"): ["bt-3"],
        ("zone-f1f2", "妖精领"): ["bt-2"],
        ("zone-f1f2", "妖精暂留地"): ["bt-2"],
        ("zone-f1f4", "长风实验场"): ["bt-5"],
        ("zone-r1f1", "风扬殖民地"): ["bt-5"],
        ("zone-w1f1", "铜铃铜山"): ["allied-gigants"],
        ("zone-w1f3", "蜥蜴人军阵地"): ["bt-1"],
        ("zone-w1f4-01", "不悔战阵"): ["bt-1"],
        ("zone-w1f4-01", "赞拉克"): ["bt-1"],
        ("zone-w1f4-01", "赞拉克祭场"): ["bt-1"],
        ("zone-w1f4-01", "赞拉克侧翼阵"): ["bt-1"],
        ("zone-a2f1", "瓦纳温杜集落"): ["bt-6"],
        ("zone-a2f1", "莫克温杜集落"): ["bt-6"],
        ("zone-a2f1", "温杜属本杜集落"): ["bt-6"],
        ("zone-a2f1", "尊杜集落"): ["bt-6"],
        ("zone-a2f1", "衮杜集落"): ["bt-6"],
        ("zone-d2f1", "唯一脑窟穴"): ["bt-7"],
        ("zone-d2f1", "自由脑窟穴"): ["bt-7"],
        ("zone-d2f2", "游击野营地"): ["allied-goblins"],
        ("zone-d2f3", "莫古力之家"): ["bt-8"],
        ("zone-d2f3", "忆念广场"): ["bt-8"],
        ("ruby-sea", "碧玉水"): ["bt-9"],
        ("ruby-sea", "绝鬼岛"): ["bt-9"],
        ("zone-g3f1", "天母寝宫"): ["bt-10"],
        ("zone-g3f1", "勇巢"): ["bt-10"],
        ("zone-g3f1", "善巢"): ["bt-10"],
        ("azim-steppe", "朵洛衣楼"): ["bt-11"],
        ("zone-m5f1", "波洛伽护法村"): ["bt-15"],
        ("zone-m5f1", "众僧林园"): ["bt-15"],
        ("crystarium", "圣林牧场"): ["first-hume", "allied-zun"],
        ("kholusia", "图姆拉村"): ["bt-14"],
        ("kholusia", "侏儒山脉"): ["bt-14"],
        ("kholusia", "滞潮村"): ["first-hume", "first-mystel"],
        ("kholusia", "工匠村"): ["first-hume", "first-mystel"],
        ("amh-araeng", "鼹灵集市"): ["first-hume", "allied-mord"],
        ("amh-araeng", "络尾聚落"): ["first-ronso", "first-mystel"],
        ("il-mheg", "群花馆"): ["bt-12"],
        ("il-mheg", "普拉恩尼茸洞"): ["allied-nu-mou"],
        ("il-mheg", "手镜湖"): ["allied-fuath"],
        ("raktika", "法诺村"): ["first-viis"],
        ("raktika", "蛇行枝"): ["first-hume", "first-mystel"],
        ("raktika", "霍啪栌古盘"): ["bt-13"],
        ("tempest", "鳍人潮池"): ["allied-ondos"],
        ("tempest", "鳎沙地窖"): ["allied-ondos"],
        ("zone-u5f1", "最佳威兔洞"): ["bt-17"],
        ("zone-u5f1", "胡萝卜所"): ["bt-17"],
        ("zone-u5f2", "奥密克戎基地"): ["bt-16"],
        ("zone-u5f2", "背世咖啡厅"): ["bt-16"],
        ("zone-u5f2", "异亚村落"): ["allied-ea"],
        ("zone-y6f1", "瓦丘恩佩洛"): ["bt-18"],
        ("zone-y6f1", "帕纳克佩鲁休养所"): ["bt-18"],
        ("zone-y6f1", "沃拉的回响"): ["bt-20"],
        ("zone-y6f1", "其瓦固盐田"): ["bt-20"],
        ("zone-y6f2", "哈努聚落"): ["allied-hanuhanu"],
        ("zone-y6f2", "土陶郡"): ["tural-hhetsarro", "allied-moblins"],
        ("zone-y6f3", "红豹村"): ["tural-xbraal"],
        ("zone-y6f3", "玛穆克"): ["bt-19"],
        ("zone-y6f3", "恒彩农园"): ["bt-19"],
        ("zone-x6f1", "美花黑泽恩"): ["tural-hhetsarro"],
        ("zone-x6f2", "边郊镇"): ["tural-shetona", "tural-tonawawta"],
        ("zone-x6f3", "地场节点·火"): ["alex-milalla", "alex-hyune"],
        ("zone-x6f3", "火山庇护所"): ["alex-milalla", "alex-hyune"],
    }

    # 5. 提取全部详细区域内部的聚落/大水晶/主城小水晶（L5 locality）与相邻地图过图出入口（mapLinks）
    zone_localities: dict[str, list[dict]] = {}
    zone_exit_links: dict[str, list[dict]] = {}
    for node_id, _parent_id, tex_id, mrow_id, _pin, _zone_peoples in zone_configs:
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

                # B. 区内大以太之光(60453) / 主城小水晶(60430) / 迷宫与团本入口(60414/60428) / 聚落营地(60448) / 主要分区与古迹地标(0/60442) / 部族要塞与建筑地标
                RAID_LANDMARK_NAMES = {
                    "卫月爪痕",
                    "阿思珑遗迹",
                    "帕洛克系留基地",
                }
                DUNGEON_LANDMARK_NAMES = {
                    "希拉狄哈遗迹",
                    "天之御柱",
                    "格尔莫拉遗迹",
                }
                CURATED_60442_NAMES = {
                    "尼姆浮游遗迹",
                    "十二神大圣堂",
                    "帝国东方堡",
                    "常影区\n[长老树]",
                    "沃连牢狱",
                    "地母神忘迹",
                    "巴斯卡隆监视所遗址",
                    "空居",
                    "妖精暂留地",
                    "烽火岭灯塔",
                    "酿酒师灯塔",
                    "神殿骑士团总部",
                    "圣雷马诺大圣堂",
                    "终卫要塞",
                    "天火要塞群",
                    "安穆马利克新宫殿",
                    "朵瓦特里沉没神殿",
                    "戈恩要塞",
                    "击木灯塔",
                    "卡辽扎神殿",
                    "永护塔",
                }
                STRONGHOLD_AND_CAMP_ICONS = {
                    60449, 60450, 60451, 60554, 60555, 60600, 60601, 60603, 60604,
                    60959,
                }
                GUILD_AND_FACILITY_ICONS = {
                    60314,
                    60567, 60568, 60569,
                    60318, 60319, 60320, 60321, 60322, 60326, 60330, 60331, 60333, 60335, 60337,
                    60342, 60344, 60345, 60346, 60347, 60348, 60362, 60363, 60364,
                    60436, 60412,
                    60352, 60339, 60456, 60467,
                }
                EXCLUDE_NPC_ICONS = {60311, 60768, 60459}
                loc_zh_raw = zh_by_place_id.get(pid, "").strip() if (pid and pid != "0") else ""
                if icon in EXCLUDE_NPC_ICONS or loc_zh_raw.endswith("领路人") or loc_zh_raw == "望海天石":
                    continue
                marker_kind = ""
                prio = 9
                is_extended = False
                pin_min_scale: float | None = None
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
                elif icon == 60428 or (icon == 60442 and loc_zh_raw in RAID_LANDMARK_NAMES):
                    marker_kind = "raid"
                    prio = 2
                elif icon == 60414 or (icon == 60442 and loc_zh_raw in DUNGEON_LANDMARK_NAMES):
                    marker_kind = "dungeon"
                    prio = 2
                elif icon == 60448:
                    marker_kind = "pin"
                    prio = 3
                elif icon == 0:
                    if loc_zh_raw.isdigit():
                        continue
                    marker_kind = "pin"
                    if not (3.2 <= x_pct <= 96.8 and 3.2 <= y_pct <= 96.8):
                        is_extended = True
                    prio = 4
                elif icon == 60442 and (
                    loc_zh_raw in CURATED_60442_NAMES
                    or loc_zh_raw.endswith("遗迹")
                    or loc_zh_raw.endswith("古迹")
                ):
                    marker_kind = "pin"
                    prio = 5
                elif icon in STRONGHOLD_AND_CAMP_ICONS:
                    marker_kind = "pin"
                    prio = 6
                    is_extended = True
                elif icon == 60442 or icon in GUILD_AND_FACILITY_ICONS:
                    marker_kind = "pin"
                    prio = 7
                    is_extended = True
                    pin_min_scale = 1.02
                else:
                    continue

                if not pid or pid == "0":
                    continue
                margin_pct = 1.2 if (prio <= 2 or is_extended) else 3.2
                if not (margin_pct <= x_pct <= (100.0 - margin_pct) and margin_pct <= y_pct <= (100.0 - margin_pct)):
                    continue
                clamp_edge = 1.8 if is_extended else 2.8
                x_pct = max(clamp_edge, min(100.0 - clamp_edge, x_pct))
                y_pct = max(clamp_edge, min(100.0 - clamp_edge, y_pct))
                needed_place_ids.add(pid)
                loc_zh_name = zh_by_place_id.get(pid, "")
                loc_peoples = LOCALITY_PEOPLE_OVERRIDES.get((node_id, loc_zh_name), [])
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
                            "peoples": loc_peoples,
                            "isExtended": is_extended,
                            "pinMinScale": pin_min_scale,
                        },
                    )
                )

        raw_locs.sort(key=lambda item: (item[0], item[1]))
        # 按优先级去重同 placeId 或同名标签（例如黄金阁同时有 icon=60414 迷宫门与 icon=0 文字时，保留高优的迷宫门图标且维持同一节点 ID）
        deduped_locs: list[dict] = []
        seen_zh_labels: set[str] = set()
        seen_final_pids: set[str] = set()
        baseline_count = 0
        for prio, _oidx, loc_item in raw_locs:
            f_pid = loc_item["placeId"]
            if f_pid in seen_final_pids:
                continue
            zh_lbl = zh_by_place_id.get(f_pid, "")
            if zh_lbl and zh_lbl in seen_zh_labels:
                continue
            if not loc_item.get("isExtended"):
                if prio >= 4 and baseline_count >= 26:
                    # 原先因单图 26 上限被截断的客户端原生地标转为扩展细分地标保留
                    loc_item = dict(loc_item)
                    loc_item["isExtended"] = True
                    if prio >= 5:
                        loc_item["pinMinScale"] = 1.02
                else:
                    baseline_count += 1
            seen_final_pids.add(f_pid)
            if zh_lbl:
                seen_zh_labels.add(zh_lbl)
            deduped_locs.append(loc_item)

        zone_localities[node_id] = deduped_locs
        zone_exit_links[node_id] = [v[1] for v in exits_by_target.values()]

    # 补充客户端采用渡船交互连接的延夏 <-> 多玛飞地无二江两岸渡口，以及优雷卡常风之地萨盖特港 -> 黄金港回程渡船
    EXTRA_FERRY_EXIT_LINKS: list[tuple[str, str, str, float, float]] = [
        ("yanxia", "doman-enclave", "boat", 25.88, 76.51),
        ("doman-enclave", "yanxia", "boat", 67.14, 50.78),
        ("eureka-anemos", "kugane", "boat", 43.85, 81.20),
    ]
    for src_nid, dst_nid, f_icon, fx_pct, fy_pct in EXTRA_FERRY_EXIT_LINKS:
        if src_nid in zone_exit_links and any(cfg[0] == dst_nid for cfg in zone_configs):
            if not any(ex["targetNodeId"] == dst_nid for ex in zone_exit_links[src_nid]):
                zone_exit_links[src_nid].append(
                    {
                        "id": f"exit-{src_nid}-{dst_nid}",
                        "targetNodeId": dst_nid,
                        "iconKind": f_icon,
                        "placeId": "",
                        "pin": {"xPct": fx_pct, "yPct": fy_pct},
                    }
                )

    place_names_i18n = load_multilang_by_col(csv_tables, ko_tables, "PlaceName", "Name", needed_place_ids)

    def place_i18n_or(zh_key: str, fallback: dict[str, str]) -> dict[str, str]:
        pid = zh_to_place_id.get(zh_key)
        if pid and pid in place_names_i18n:
            return place_names_i18n[pid]
        return fallback

    # 6. 先组装统一多级地理树骨架，再基于全量任务剧本（0a0000 exd/quest/*）风物对白内容反向精确归属任务
    nodes_out: list[dict] = [
        # === 顶层三大独立世界图卷根（原初世界 | 第一世界 | 古代世界） ===
        {
            "id": "hydaelyn",
            "parentId": None,
            "tier": "world",
            "mapId": "world04",
            "pin": None,
            "focus": {"xPct": 50.0, "yPct": 50.0, "scale": 1.0},
            "names": place_names_i18n.get("3700") or place_i18n_or(
                "原初世界",
                i18n_lit("原初世界", "The Source", "原初世界", "원초세계", "Monde primitif", "Ursprungswelt"),
            ),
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
            "peoples": [
                "first-hume", "first-elf", "bt-14", "first-mystel",
                "first-galdjent", "first-drahn", "first-ronso", "first-viis",
            ],
            "questIds": [],
        },
        {
            "id": "ancient-world",
            "parentId": None,
            "tier": "world",
            "mapId": "region14",
            "pin": None,
            "focus": {"xPct": 50.0, "yPct": 50.0, "scale": 1.0},
            "names": place_i18n_or(
                "古代世界",
                i18n_lit(
                    "古代世界",
                    "The World Unsundered",
                    "古代世界",
                    "고대세계",
                    "Ancien monde",
                    "Unzersplitterte Welt",
                ),
            ),
            "peoples": ["kin-ancients"],
            "questIds": [],
        },
        # === 原初世界下辖：三大洲（落位在 world04 顶中 The Three Great Continents 巨幅金绶带，点击跳转至 world01 详图） ===
        {
            "id": "three-continents",
            "parentId": "hydaelyn",
            "tier": "continent",
            "mapId": "world01",
            "pin": {"xPct": 54.0, "yPct": 12.6},
            "focus": {"xPct": 50.0, "yPct": 50.0, "scale": 1.0},
            "names": place_i18n_or("三大洲", i18n_lit("三大洲", "The Three Great Continents", "三大州", "삼대주")),
            "peoples": [f"race-{i}" for i in range(1, 9)],
            "questIds": [],
        },
        {
            "id": "aldenard",
            "parentId": "three-continents",
            "tier": "continent",
            "mapId": "world01",
            "pin": {"xPct": 20.2, "yPct": 50.2},
            "focus": {"xPct": 22.0, "yPct": 68.0, "scale": 2.55},
            "names": i18n_lit("阿尔迪纳德次大陆", "Aldenard", "アルデナード小大陸", "알데나드 소대륙"),
            "peoples": [
                "tribe-1", "tribe-2", "tribe-3", "tribe-4", "tribe-5",
                "tribe-6", "tribe-7", "tribe-8", "tribe-9", "tribe-10",
            ],
            "questIds": [],
        },
        {
            "id": "ilsabard",
            "parentId": "three-continents",
            "tier": "continent",
            "mapId": "world01",
            "pin": {"xPct": 48.0, "yPct": 17.2},
            "focus": {"xPct": 47.8, "yPct": 49.5, "scale": 2.15},
            "names": i18n_lit("伊尔萨巴德大陆", "Ilsabard", "イルサバード大陸", "일사바드 대륙"),
            "peoples": ["garlean", "race-1", "race-7", "race-4", "race-5", "race-6"],
            "questIds": [],
        },
        {
            "id": "othard",
            "parentId": "three-continents",
            "tier": "continent",
            "mapId": "world01",
            "pin": {"xPct": 76.8, "yPct": 33.0},
            "focus": {"xPct": 71.5, "yPct": 56.5, "scale": 2.25},
            "names": i18n_lit("奥萨德次大陆", "Othard", "オサード小大陸", "오사드 소대륙"),
            "peoples": ["race-1", "race-5", "tribe-12", "tribe-11", "tribe-15", "tribe-16", "bt-9", "bt-11", "allied-lupin", "allied-bangaa", "allied-seeq"],
            "questIds": [],
        },
        {
            "id": "northern-empty",
            "parentId": "three-continents",
            "tier": "continent",
            "mapId": "world01",
            "pin": {"xPct": 18.8, "yPct": 32.8},
            "focus": {"xPct": 18.5, "yPct": 28.5, "scale": 2.45},
            "names": place_i18n_or("北洋地域", i18n_lit("北洋地域", "The Northern Empty", "北洋地域", "북해 지역")),
            "peoples": ["tribe-9"],
            "questIds": [],
        },
        {
            "id": "three-continents-south-sea",
            "parentId": "three-continents",
            "tier": "region",
            "mapId": "world01",
            "pin": {"xPct": 58.8, "yPct": 84.5},
            "focus": {"xPct": 58.8, "yPct": 84.5, "scale": 3.0},
            "names": i18n_lit("南洋群岛", "South Sea Isles", "南洋諸島", "남양 제도", "Îles des mers du Sud", "Südsee-Inseln"),
            "peoples": ["tribe-5"],
            "questIds": [],
            "jumpNodeId": "south-sea-isles",
        },
        {
            "id": "tural",
            "parentId": "hydaelyn",
            "tier": "continent",
            "mapId": "world04",
            "pin": {"xPct": 17.2, "yPct": 18.8},
            "focus": {"xPct": 17.5, "yPct": 49.0, "scale": 2.35},
            "names": place_i18n_or("图拉尔", i18n_lit("图拉尔大陆", "Tural", "トラル大陸", "투랄 대륙")),
            "peoples": [
                "tural-tonawawta", "tural-xbraal", "tural-hhetsarro", "tural-shetona",
                "bt-19", "bt-18", "bt-20", "allied-hanuhanu", "allied-moblins",
            ],
            "questIds": [],
        },
        {
            "id": "meracydia",
            "parentId": "hydaelyn",
            "tier": "continent",
            "mapId": "world04",
            "pin": {"xPct": 62.0, "yPct": 73.8},
            "focus": {"xPct": 62.0, "yPct": 73.0, "scale": 2.85},
            "markerKind": "pin",
            "names": i18n_lit(
                "南方大陆美拉西迪亚",
                "Meracydia",
                "南方大陸メラシディア",
                "남방대륙 메라시디아",
                "Méracydia",
                "Meracydia",
            ),
            "peoples": [],
            "questIds": [],
        },
        {
            "id": "south-sea-isles",
            "parentId": "hydaelyn",
            "tier": "region",
            "mapId": "world04",
            "pin": {"xPct": 63.2, "yPct": 55.2},
            "focus": {"xPct": 63.2, "yPct": 55.2, "scale": 3.25},
            "markerKind": "pin",
            "names": i18n_lit(
                "南洋群岛",
                "South Sea Isles",
                "南洋諸島",
                "남양 제도",
                "Îles des mers du Sud",
                "Südsee-Inseln",
            ),
            "peoples": ["tribe-5"],
            "questIds": [],
        },
    ]

    for rn in region_nodes_built:
        if rn["id"] == "ancient-world":
            continue
        rmrow = map_by_row[rn["mapRowId"]]
        r_pid = rmrow[m_idx["PlaceName"]]
        r_names = place_names_i18n.get(r_pid)
        if rn["id"] == "sharlayan":
            r_names = i18n_lit("萨雷安群岛", "Sharlayan", "シャーレアン", "샬레이안")
            rn["pin"] = {"xPct": 8.3, "yPct": 33.8}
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
                "questIds": [],
            }
        )

    nodes_out.append(
        {
            "id": "dalmasca",
            "parentId": "othard",
            "tier": "region",
            "mapId": "world01",
            "pin": {"xPct": 65.6, "yPct": 66.5},
            "focus": {"xPct": 67.8, "yPct": 73.5, "scale": 3.45},
            "names": place_i18n_or("达尔马斯卡", i18n_lit("达尔马斯卡", "Dalmasca", "ダルマスカ", "달마스카")),
            "peoples": ["race-1", "tribe-15", "tribe-16", "allied-bangaa", "allied-seeq"],
            "questIds": [],
        }
    )

    # 设定已提及但游戏尚未开放独立可探索地图的地区（全部落位在对应 8K 超分总海图的真实题记/地理方位，共用琥珀图钉）
    LORE_ONLY_NODES = [
        # === 奥萨德次大陆 & 达尔马斯卡（world01） ===
        (
            "nagxia", "othard", "region", "world01",
            75.6, 69.5, 3.7,
            i18n_lit("纳夏", "Nagxia", "ナグサ", "나그샤", "Nagxia", "Nagxia"),
            ["race-1", "tribe-11"],
        ),
        (
            "the-burn", "othard", "region", "world01",
            67.2, 53.5, 3.6,
            place_names_i18n.get("2851") or i18n_lit("终末焦土", "The Burn", "ザ・バーン", "더 번"),
            [],
        ),
        (
            "nhaama-desert", "othard", "region", "world01",
            69.2, 44.5, 3.6,
            place_names_i18n.get("2840") or i18n_lit("月神沙漠", "The Nhaama Desert", "ナーマ砂漠", "나마 사막"),
            ["tribe-12"],
        ),
        (
            "skatay-range", "othard", "region", "world01",
            67.5, 62.2, 3.7,
            i18n_lit("斯卡提山脉", "The Skatay Range", "スカテイ山脈", "스카테이 산맥", "Chaîne de Skatay", "Skatay-Gebirge"),
            ["tribe-16"],
        ),
        (
            "tail-mountains", "othard", "region", "world01",
            67.0, 35.5, 3.5,
            place_names_i18n.get("2830") or i18n_lit("尾山山脉", "The Tail Mountains", "テール山脈", "테일 산맥"),
            [],
        ),
        (
            "blindfrost", "othard", "region", "world01",
            72.5, 24.5, 3.5,
            i18n_lit("盲霜海", "The Blindfrost", "ブラインドフロスト", "블라인드프로스트", "Gel aveugle", "Blindfrost"),
            [],
            True, None,
        ),
        (
            "valnain", "dalmasca", "zone", "world01",
            73.8, 78.2, 4.1,
            i18n_lit("瓦尔奈", "Valnain", "ヴァルナイン", "발나인", "Valnain", "Valnain"),
            ["race-1", "tribe-15", "allied-bangaa"],
        ),
        (
            "nalbina", "dalmasca", "zone", "world01",
            67.5, 74.8, 4.0,
            i18n_lit("那尔比纳", "Nalbina", "ナルビナ", "날비나", "Nalbina", "Nalbina"),
            ["race-1", "tribe-15", "allied-seeq"],
        ),
        (
            "golmore-jungle", "dalmasca", "region", "world04",
            73.0, 48.2, 3.85,
            place_names_i18n.get("2865") or i18n_lit("葛尔摩大密林", "The Golmore Jungle", "ゴルモア大密林", "골모어 대밀림", "Jungle de Golmore", "Golmore-Dschungel"),
            ["tribe-15"],
            False, 1.45,
        ),
        # === 伊尔萨巴德大陆 & 近东（world01） ===
        (
            "corvos", "ilsabard", "region", "world01",
            55.5, 58.2, 3.7,
            i18n_lit("科尔沃地区", "Corvos", "コルヴォ地方", "코르보 지방", "Corvos", "Corvos"),
            ["race-4", "race-1"],
        ),
        (
            "near-east", "ilsabard", "region", "world01",
            48.0, 60.5, 3.4,
            i18n_lit("近东地区", "The Near East", "近東地域", "근동 지역", "Proche-Orient", "Naher Osten"),
            ["race-1", "race-6", "bt-15"],
        ),
        (
            "werlyt", "ilsabard", "region", "world01",
            34.8, 56.5, 3.7,
            i18n_lit("维尔利特", "Werlyt", "ウェルリット", "웰리트", "Werlyt", "Werlyt"),
            ["race-1", "race-6"],
        ),
        (
            "landis", "ilsabard", "region", "world01",
            50.2, 46.0, 3.5,
            i18n_lit("兰蒂斯", "Landis", "ランティス", "란티스", "Landis", "Landis"),
            ["race-1"],
        ),
        # === 远东之国列岛（region09 8K） ===
        (
            "koshu", "hingashi", "zone", "region09",
            59.5, 60.8, 2.45,
            i18n_lit("红州", "Koshu", "紅州", "홍주", "Koshu", "Koshu"),
            ["race-1", "race-5", "tribe-11"],
        ),
        (
            "bukyo", "hingashi", "zone", "region09",
            73.2, 56.2, 3.0,
            i18n_lit("武京", "Bukyo", "ブキョウ", "부쿄", "Bukyo", "Bukyo"),
            ["race-1", "race-5", "tribe-11"],
        ),
        (
            "shishu", "hingashi", "zone", "region09",
            27.0, 64.5, 2.55,
            i18n_lit("紫州", "Shishu", "紫州", "자주", "Shishu", "Shishu"),
            ["race-1", "race-5", "tribe-11"],
        ),
        # === 北洋地域（world01 / world04） ===
        (
            "aerslaent", "northern-empty", "region", "world01",
            22.3, 17.6, 3.9,
            i18n_lit("原初岛", "Aerslaent", "エルスレント島", "아슬란트", "Aerslaent", "Aerslaent"),
            ["tribe-9"],
        ),
        # === 黄金港第一防波堤出海口 -> 瓦尔岛（禁地优雷卡，海图未记载漂流孤岛） ===
        (
            "isle-of-val", "kugane", "region", "e3t1",
            33.25, 73.80, 2.15,
            i18n_lit("瓦尔岛", "Isle of Val", "バル島", "발 섬", "Île de Val", "Insel Val"),
            [],
        ),
        (
            "origin-isle", "northern-empty", "region", "world04",
            41.3, 30.2, 4.0,
            i18n_lit("始源岛", "Origin", "オリジン島", "오리진 섬", "Origine", "Ursprungsinsel"),
            [],
            False, 1.45,
        ),
        # === 阿尔迪纳德次大陆周边（world01） ===
        (
            "xelphatol", "aldenard", "region", "world01",
            27.6, 57.2, 3.9,
            i18n_lit("塞尔法特尔", "Xelphatol", "ゼルファトル", "젤파톨", "Xelphatol", "Xelphatol"),
            ["bt-5"],
        ),
        (
            "paglthan", "aldenard", "region", "world01",
            26.2, 80.6, 3.9,
            place_names_i18n.get("2936") or i18n_lit("帕戈尔赞", "Paglth'an", "パガルザン", "파갈잔"),
            ["bt-1"],
        ),
        (
            "cieldalaes", "aldenard", "region", "world01",
            15.6, 86.2, 3.9,
            place_names_i18n.get("3641") or i18n_lit("谢尔达莱群岛", "The Cieldalaes", "シェルダレー諸島", "셸달레 제도"),
            [],
        ),
        (
            "mazlaya", "aldenard", "region", "world01",
            30.2, 80.5, 3.9,
            i18n_lit("马兹拉雅岛", "Mazlaya", "マズラヤ島", "마즈라야 섬", "Mazlaya", "Mazlaya"),
            [],
        ),
        # === 7.0 原图新增未开放陆地/岛屿/名胜（world04 / world01 / region09） ===
        (
            "yyasulani", "tural", "region", "world04",
            15.0, 40.4, 3.8,
            i18n_lit("亚斯拉尼荒野", "Yyasulani", "ヤースラニ荒野", "야슬라니 황야", "Yyasulani", "Yyasulani"),
            ["tural-shetona", "tural-tonawawta"],
            False, 1.45,
        ),
        (
            "loazeniheta", "tural", "region", "world04",
            19.8, 39.6, 3.8,
            i18n_lit("洛泽尼黑塔", "Loazeniheta", "ローデニヘタ", "로아제니헤타", "Loazeniheta", "Loazeniheta"),
            ["tural-hhetsarro"],
            False, 1.45,
        ),
        (
            "tyak-taka", "tural", "region", "world04",
            23.0, 65.2, 3.6,
            i18n_lit("提亚克泰克", "Tyak'taka", "ティヤク・タカ", "티야크 타카", "Tyak'taka", "Tyak'taka"),
            [],
            False, 1.45,
        ),
        (
            "isle-of-haam", "northern-empty", "region", "world01",
            9.8, 25.5, 4.0,
            place_names_i18n.get("4299") or i18n_lit("哈姆岛", "Isle of Haam", "ハーム島", "함 섬"),
            [],
            False, 1.45,
        ),
        (
            "isle-of-yorn", "northern-empty", "region", "world01",
            8.6, 44.2, 4.0,
            i18n_lit("约恩岛", "Isle of Yorn", "ヨーン島", "욘 섬", "Île de Yorn", "Insel Yorn"),
            [],
            False, 1.45,
        ),
        (
            "the-farreach", "aldenard", "region", "world01",
            18.6, 48.0, 3.9,
            i18n_lit("致远海岸", "The Farreach", "ファーリーチ", "파리치", "Confins nordiques", "Fernküste"),
            [],
            False, 1.65,
        ),
        (
            "abalathias-spine", "aldenard", "region", "world01",
            18.8, 51.6, 3.8,
            i18n_lit("阿巴拉提亚山脉", "Abalathia's Spine", "アバラシア山脈", "아발라시아 산맥", "Échine d'Abalathia", "Abalathisches Rückgrat"),
            ["tribe-10"],
            False, 1.65,
        ),
        (
            "oghomoro", "aldenard", "region", "world01",
            14.2, 69.2, 4.0,
            i18n_lit("奥·哥摩罗火山", "O'Ghomoro", "オ・ゴモロ山", "오 고모로 산", "Mont O'Ghomoro", "O'Ghomoro"),
            ["bt-3"],
            False, 1.55,
        ),
        (
            "vylbrand", "aldenard", "region", "world01",
            13.4, 72.6, 3.8,
            i18n_lit("威尔布兰德岛", "Vylbrand", "バイルブランド島", "바일브랜드 섬", "Île de Vylbrand", "Vylbrand"),
            ["tribe-9", "tribe-5", "tribe-7", "tribe-1", "bt-3", "bt-4"],
            False, 1.55,
        ),
        (
            "yafaem-saltmoor", "aldenard", "region", "world01",
            19.0, 66.8, 4.0,
            place_names_i18n.get("1743") or i18n_lit("亚菲姆湿地", "Yafaem Saltmoor", "ヤフェーム湿地", "야펨 습지"),
            [],
            False, 1.55,
        ),
        (
            "carteneau-flats", "aldenard", "region", "world01",
            20.2, 76.2, 4.0,
            i18n_lit("加尔提诺平原", "Carteneau Flats", "カルテノー平原", "카르테노 평원", "Plaines de Carteneau", "Carteneau-Ebene"),
            [],
            False, 1.55,
        ),
        (
            "pearl-shoals", "aldenard", "region", "world01",
            29.8, 75.5, 4.0,
            i18n_lit("沙珠州", "The Pearl", "パール州", "진주 사주", "Banc aux Perles", "Perlenbank"),
            [],
            False, 1.75,
        ),
        (
            "calmwind-cape", "aldenard", "region", "world01",
            23.0, 93.2, 4.0,
            i18n_lit("静风角", "Calmwind", "カームウィンド岬", "고요바람 곶", "Cap Calmevent", "Stillwind-Kap"),
            [],
            False, 1.75,
        ),
        (
            "dreaming-peak", "ilsabard", "region", "world01",
            43.0, 72.2, 3.8,
            i18n_lit("梦想峰", "Dreaming Peak", "ドリーミング峰", "몽상봉", "Pic des Songes", "Traumgipfel"),
            [],
            False, 1.55,
        ),
        (
            "isle-of-uznair", "ilsabard", "region", "world01",
            55.2, 83.2, 4.0,
            i18n_lit("乌兹奈岛", "Isle of Uznair", "ウズネア島", "우즈네어 섬", "Île d'Uznair", "Insel Uznair"),
            [],
            False, 1.55,
        ),
        (
            "broken-promise-isle", "othard", "region", "world01",
            62.2, 31.2, 3.8,
            i18n_lit("破约岛", "Isle of Broken Promise", "破約島", "파약도", "Île du Serment brisé", "Insel des gebrochenen Eids"),
            [],
            False, 1.45,
        ),
        (
            "dalvalan-grath", "othard", "region", "world01",
            67.8, 31.8, 3.8,
            i18n_lit("达尔瓦兰冻原", "Dalvalan Grath", "ダルヴァラン凍原", "달발란 동원", "Toundra de Dalvalan", "Dalvalan-Tundra"),
            [],
            False, 1.45,
        ),
        (
            "onsal-hakair", "othard", "region", "world01",
            71.5, 42.2, 3.9,
            place_names_i18n.get("2757") or i18n_lit("昂萨哈凯尔", "Onsal Hakair", "オンサル・ハカイル", "온살 하카이르"),
            ["tribe-12"],
            False, 1.55,
        ),
        (
            "the-tapestry", "othard", "region", "world01",
            77.0, 35.5, 3.9,
            i18n_lit("挂毯断崖", "The Tapestry", "タペストリー断崖", "태피스트리 단애", "Falaises de la Tapisserie", "Wandteppich-Klippen"),
            [],
            False, 1.55,
        ),
        (
            "rekkiel-peninsula", "othard", "region", "world01",
            82.5, 43.8, 3.9,
            i18n_lit("莱克基尔半岛", "Rekkiel Peninsula", "レッキエル半島", "레키엘 반도", "Péninsule de Rekkiel", "Rekkiel-Halbinsel"),
            [],
            False, 1.55,
        ),
        (
            "the-maw", "othard", "region", "world01",
            74.2, 55.8, 3.9,
            i18n_lit("蛇口", "The Maw", "蛇口", "사구", "La Gueule", "Schlangenmaul"),
            [],
            False, 1.65,
        ),
        (
            "glaricks-bend", "othard", "region", "world01",
            70.5, 81.2, 3.9,
            i18n_lit("格雷里克弯角", "Glarick's Bend", "グレリック湾角", "글래릭 만각", "Coude de Glarick", "Glaricks Biegung"),
            [],
            False, 1.55,
        ),
        (
            "daitenzan", "hingashi", "zone", "region09",
            62.4, 51.8, 3.2,
            i18n_lit("大天山", "Daitenzan", "大天山", "대천산", "Mont Daitenzan", "Daitenzan"),
            ["allied-tengu"],
            False, 1.0,
        ),
        # === 原图全量海域、海峡与大河水系题记（world04 / world01 / region09） ===
        (
            "starshower-sea", "tural", "region", "world04",
            21.0, 46.4, 3.4,
            i18n_lit("星尘海", "Starshower Sea", "星屑海", "별비 바다", "Mer d'Étoiles", "Sternenschauer-Meer"),
            [],
            True, 1.0,
        ),
        (
            "deep-trench-sea", "tural", "region", "world04",
            7.2, 51.6, 3.4,
            i18n_lit("幽深海", "Fathomless Sea", "幽深海", "유심해", "Mer sans fond", "Bodenloses Meer"),
            [],
            True, 1.45,
        ),
        (
            "great-shallows", "tural", "region", "world04",
            26.6, 59.5, 3.2,
            i18n_lit("大浅滩", "The Great Shallows", "大浅瀬", "대천초", "Grands Hauts-fonds", "Große Untiefen"),
            [],
            True, 1.45,
        ),
        (
            "shades-triangle", "hydaelyn", "region", "world04",
            25.8, 49.0, 3.2,
            i18n_lit("死亡三角区", "Shades' Triangle", "死の三角海域", "죽음의 삼각해역", "Triangle de la mort", "Dreieck des Todes"),
            [],
            True, 1.35,
        ),
        (
            "bloodbrine-sea", "northern-empty", "region", "world01",
            13.2, 44.8, 3.5,
            place_names_i18n.get("3642") or i18n_lit("绯汐海", "The Bloodbrine Sea", "緋汐海", "비석해"),
            [],
            True, 1.25,
        ),
        (
            "indigo-deep", "aldenard", "region", "world01",
            7.6, 62.0, 3.2,
            i18n_lit("苍茫洋", "The Indigo Deep", "蒼茫洋", "창망양", "Abîme indigo", "Indigomeer"),
            [],
            True, 1.0,
        ),
        (
            "merlthor-strait", "aldenard", "region", "world01",
            17.6, 71.5, 3.8,
            i18n_lit("梅尔托尔海峡", "Strait of Merlthor", "メルトール海峡", "멜토르 해협", "Détroit de Merlthor", "Straße von Merlthor"),
            [],
            True, 1.45,
        ),
        (
            "rhotano-sea", "aldenard", "region", "world01",
            15.2, 83.4, 3.6,
            place_names_i18n.get("462") or i18n_lit("罗塔诺海", "Rhotano Sea", "ロータノ海", "로타노 해"),
            [],
            True, 1.35,
        ),
        (
            "dauz-bay", "aldenard", "region", "world01",
            25.4, 86.2, 3.9,
            i18n_lit("达宇兹湾", "Dauz Bay", "ダウズ湾", "다우즈 만", "Baie de Dauz", "Dauz-Bucht"),
            [],
            True, 1.75,
        ),
        (
            "rothlyt-sound", "aldenard", "region", "world01",
            29.2, 72.2, 3.8,
            place_names_i18n.get("3643") or i18n_lit("罗斯利特湾", "The Rothlyt Sound", "ロズリト湾", "로즐리트 만"),
            [],
            True, 1.45,
        ),
        (
            "sea-of-ash", "aldenard", "region", "world01",
            28.2, 90.8, 3.5,
            i18n_lit("灰海", "Sea of Ash", "灰海", "회해", "Mer des Cendres", "Aschenmeer"),
            [],
            True, 1.25,
        ),
        (
            "sea-of-jade", "aldenard", "region", "world01",
            35.8, 72.0, 3.4,
            i18n_lit("翠浪海", "Sea of Jade", "翠浪海", "취랑해", "Mer de Jade", "Jademeer"),
            [],
            True, 1.0,
        ),
        (
            "drowning-sea", "aldenard", "region", "world01",
            37.2, 93.2, 3.4,
            i18n_lit("溺没海", "The Drowning", "溺没海", "익몰해", "Mer des Noyés", " Meer der Versunkenen"),
            [],
            True, 1.25,
        ),
        (
            "silvertear-lake", "aldenard", "region", "world01",
            22.1, 68.2, 4.1,
            place_names_i18n.get("421") or i18n_lit("银泪湖", "Silvertear Lake", "銀泪湖", "은눈물 호수"),
            [],
            True, 1.65,
        ),
        (
            "coerthas-river", "aldenard", "region", "world01",
            23.0, 64.2, 4.1,
            i18n_lit("库尔札斯河", "Coerthas River", "クルザス川", "커르다스 강", "Fleuve Coerthas", "Coerthas-Fluss"),
            [],
            True, 1.75,
        ),
        (
            "velodyna-river", "aldenard", "region", "world01",
            28.4, 67.5, 4.1,
            place_names_i18n.get("2626") or i18n_lit("威罗迪纳河", "The Velodyna River", "ベロジナ川", "벨로디나 강"),
            [],
            True, 1.75,
        ),
        (
            "yugram-river", "aldenard", "region", "world01",
            26.2, 76.2, 4.1,
            place_names_i18n.get("308") or i18n_lit("宇格拉姆河", "Yugr'am River", "ユグラム川", "유그람 강"),
            [],
            True, 1.75,
        ),
        (
            "soot-creek", "aldenard", "region", "world01",
            20.6, 79.8, 4.1,
            place_names_i18n.get("281") or i18n_lit("污流", "Soot Creek", "スートクリーク", "수트 개울"),
            [],
            True, 1.75,
        ),
        (
            "hathoeva-river", "aldenard", "region", "world01",
            25.0, 69.5, 4.1,
            i18n_lit("哈希瓦河", "Hathoeva River", "ハズーバ川", "하토에바 강", "Fleuve Hathoeva", "Hathoeva-Fluss"),
            [],
            True, 1.75,
        ),
        (
            "the-bounty", "ilsabard", "region", "world01",
            48.2, 65.5, 3.5,
            i18n_lit("丰饶海", "The Bounty", "豊饒海", "풍요해", "Mer d'Abondance", "Meer der Fülle"),
            [],
            True, 1.0,
        ),
        (
            "corvos-narrow", "ilsabard", "region", "world01",
            56.2, 65.8, 3.8,
            i18n_lit("科尔沃海峡", "The Corvos Narrow", "コルヴォ海峡", "코르보 해협", "Détroit de Corvos", "Straße von Corvos"),
            [],
            True, 1.55,
        ),
        (
            "sirensong-sea", "ilsabard", "region", "world01",
            48.5, 92.0, 3.5,
            place_names_i18n.get("2297") or i18n_lit("妖歌海", "The Sirensong Sea", "セイレーン海", "세이렌 해"),
            [],
            True, 1.0,
        ),
        (
            "known-sea", "othard", "region", "world01",
            63.2, 45.2, 3.7,
            i18n_lit("已知海", "The Known Sea", "既知海", "기지해", "Mer Connue", "Bekanntes Meer"),
            [],
            True, 1.45,
        ),
        (
            "yanxia-bay", "othard", "region", "world01",
            79.0, 44.2, 3.8,
            i18n_lit("延夏湾", "Yanxia Bay", "ヤンサ湾", "얀샤 만", "Baie de Yanxia", "Yanxia-Bucht"),
            [],
            True, 1.55,
        ),
        (
            "one-river", "othard", "region", "world01",
            74.5, 49.5, 3.8,
            place_names_i18n.get("2438") or i18n_lit("无二江", "The One River", "無二江", "무이강"),
            [],
            True, 1.45,
        ),
        (
            "rasen-kaikyo", "hingashi", "zone", "region09",
            42.5, 66.5, 3.0,
            place_names_i18n.get("2750") or i18n_lit("螺旋海峡", "Rasen Kaikyo", "螺旋海峡", "나선 해협"),
            [],
            True, 1.0,
        ),
        (
            "glass-ocean", "othard", "region", "world01",
            91.5, 76.0, 3.2,
            i18n_lit("琉璃洋", "The Glass Ocean", "ガラスの海", "유리 대양", "Océan de Verre", "Glasmeer"),
            [],
            True, 1.0,
        ),
        # === 第一世界（world02）原图题记海峡与光之泛滥荒原 ===
        (
            "see-dhona", "first-world", "region", "world02",
            36.8, 54.5, 3.4,
            i18n_lit("隔海峡", "The See Dhona", "隔海峡", "격해협", "Détroit de Dhona", "See Dhona"),
            [],
            True, 1.25,
        ),
        (
            "the-empty", "first-world", "region", "world02",
            88.5, 48.0, 2.65,
            i18n_lit("空无大地", "The Empty", "無の大地", "무의 대지", "Le Vide", "Die Leere"),
            [],
            False, 1.0,
        ),
    ]
    for lore_tup in LORE_ONLY_NODES:
        l_id, l_pid, l_tier, l_mid, l_x, l_y, l_sc, l_names, l_peo = lore_tup[:9]
        l_is_water = bool(lore_tup[9]) if len(lore_tup) > 9 else False
        l_min_sc = float(lore_tup[10]) if len(lore_tup) > 10 and lore_tup[10] else None
        l_obj: dict = {
            "id": l_id,
            "parentId": l_pid,
            "tier": l_tier,
            "mapId": l_mid,
            "pin": {"xPct": l_x, "yPct": l_y},
            "focus": {"xPct": l_x, "yPct": l_y, "scale": l_sc},
            "markerKind": "pin",
            "names": l_names,
            "peoples": l_peo,
            "questIds": [],
        }
        if l_is_water:
            l_obj["isWaterway"] = True
        if l_min_sc and l_min_sc > 1.0:
            l_obj["pinMinScale"] = l_min_sc
        nodes_out.append(l_obj)

    zone_place_id_by_node = {
        cfg[0]: map_by_row[cfg[3]][m_idx["PlaceName"]]
        for cfg in zone_configs
    }
    all_extended_loc_ids: set[str] = set()
    for node_id, parent_id, tex_id, mrow_id, pin_dict, zone_peoples in zone_configs:
        mrow = map_by_row[mrow_id]
        pid = mrow[m_idx["PlaceName"]]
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

        exit_zh_names_on_zone = {
            ex["names"].get("zh-CN", "").strip()
            for ex in z_exits_built
            if ex["names"].get("zh-CN", "").strip()
        }
        loc_nodes_for_zone: list[dict] = []
        baseline_loc_nodes_for_zone: list[dict] = []
        for loc in zone_localities.get(node_id, []):
            loc_names = place_names_i18n[loc["placeId"]]
            if not any(name.strip() for name in loc_names.values()):
                continue
            if loc.get("isExtended") and loc_names.get("zh-CN", "").strip() in exit_zh_names_on_zone:
                continue
            loc_obj: dict = {
                "id": loc["id"],
                "parentId": node_id,
                "tier": "locality",
                "mapId": tex_id,
                "pin": {"xPct": loc["xPct"], "yPct": loc["yPct"]},
                "focus": {"xPct": loc["xPct"], "yPct": loc["yPct"], "scale": 2.15},
                "markerKind": loc["markerKind"],
                "isSettlement": loc["isSettlement"],
                "names": loc_names,
                "peoples": loc["peoples"],
                "questIds": [],
            }
            if loc.get("pinMinScale"):
                loc_obj["pinMinScale"] = loc["pinMinScale"]
            loc_nodes_for_zone.append(loc_obj)
            if loc.get("isExtended"):
                all_extended_loc_ids.add(loc["id"])
            else:
                baseline_loc_nodes_for_zone.append(loc_obj)

        # 仅对原有基线一级地标与出口做 1.0x 防重叠松弛（保证既有坐标与手机工具栏避让零变化）；新增细分地标严格锁定客户端原始像素坐标叠合艾欧泽亚字
        combined_pins = baseline_loc_nodes_for_zone + z_exits_built
        combined_labels = {
            it["id"]: it["names"].get("zh-CN", "")
            for it in combined_pins
        }
        nudge_overlapping_pins(combined_pins, combined_labels)

        # 对锁定原始坐标的扩展细分地标：若在桌面 1.0x 下与高优先级地标（水晶/小水晶/迷宫/原有一级分区/出入口）或在前的同级地标发生包围盒重叠，
        # 按实际分离所需的最小放大倍率自动抬升其 pinMinScale（无冲突地标如玛托雅的洞穴仍保持 1.02 桌面首屏直显）
        placed_boxes: list[tuple[float, float, float, float]] = []
        for fixed_it in combined_pins:
            fx = fixed_it["pin"]["xPct"]
            fy = fixed_it["pin"]["yPct"]
            flbl = fixed_it["names"].get("zh-CN", "")
            fw = min(7.5, 1.3 + max(3, len(flbl)) * 0.68)
            placed_boxes.append((fx, fy, fw, 1.25))
        for ext_it in loc_nodes_for_zone:
            if ext_it["id"] not in all_extended_loc_ids:
                continue
            ex_x = ext_it["pin"]["xPct"]
            ex_y = ext_it["pin"]["yPct"]
            elbl = ext_it["names"].get("zh-CN", "")
            ew = min(7.5, 1.3 + max(3, len(elbl)) * 0.68)
            eh = 1.25
            req_sc = float(ext_it.get("pinMinScale") or 1.0)
            for px, py, pw, ph in placed_boxes:
                dx = abs(ex_x - px)
                dy = abs(ex_y - py)
                need_x = (ew + pw) / max(dx, 0.35)
                need_y = (eh + ph) / max(dy, 0.35)
                sep = min(need_x, need_y)
                if sep > req_sc:
                    req_sc = sep
            req_sc = round(min(2.6, req_sc), 2)
            if req_sc > 1.0:
                ext_it["pinMinScale"] = req_sc
            placed_boxes.append((ex_x, ex_y, ew, eh))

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

        zone_node_obj: dict = {
            "id": node_id,
            "parentId": parent_id,
            "tier": "zone",
            "mapId": tex_id,
            "pin": pin_dict,
            "focus": {"xPct": 50.0, "yPct": 50.0, "scale": 1.0},
            "names": place_names_i18n[pid],
            "peoples": zone_peoples,
            "questIds": [],
            "mapLinks": map_links_out,
        }
        if node_id == "golmore":
            zone_node_obj["markerKind"] = "raid"
            zone_node_obj["pinMinScale"] = 1.85
        z_lid = map_row_to_loading_id.get(mrow_id) or place_id_to_loading_id.get(pid)
        if z_lid:
            zone_node_obj["loadingImage"] = f"loading/loading-{z_lid:02d}.webp"
        nodes_out.append(zone_node_obj)
        for ln in loc_nodes_for_zone:
            ln["focus"]["xPct"] = ln["pin"]["xPct"]
            ln["focus"]["yPct"] = ln["pin"]["yPct"]
            nodes_out.append(ln)

    # 7. 扫描全量任务剧本（0a0000 exd/quest/*），仅收录真正包含该地地理/历史/风土描述的任务与五语台词
    from quest_lore_matcher import match_place_descriptive_quests

    enpc_cols, erows_chs_map = csv_tables.read("ENpcResident", CSV_BASE)
    enpc_sing_col = enpc_cols["Singular"]
    all_enpc_ids = set(
        sorted(
            {
                r[0]
                for r in erows_chs_map.values()
                if r and len(r) > enpc_sing_col and r[enpc_sing_col]
            },
            key=int,
        )
    )
    enpc_i18n = load_multilang_by_col(csv_tables, ko_tables, "ENpcResident", "Singular", all_enpc_ids)

    node_quest_ids, final_quest_meta = match_place_descriptive_quests(
        cn_sqpack_dir=sqpack_dir,
        global_sqpack_dir=gl_sqpack_dir,
        csv_tables=csv_tables,
        enpc_i18n=enpc_i18n,
        map_row_to_zone_node=map_row_to_zone_node,
        nodes_meta=[nd for nd in nodes_out if nd["id"] not in all_extended_loc_ids],
        locales=LOCALES,
    )

    selected_quest_ids = set(final_quest_meta.keys())
    quest_names_i18n = load_multilang_by_col(csv_tables, ko_tables, "Quest", "Name", selected_quest_ids)
    quests_dict: dict[str, dict] = {}
    quest_shard_locales = ("zh-CN", "ja", "en", "de", "fr")
    quest_dialogues_by_locale: dict[str, dict[str, list[dict[str, str]]]] = {
        loc: {} for loc in quest_shard_locales
    }
    for qid in sorted(selected_quest_ids, key=int):
        item_meta, dlg_blocks = final_quest_meta[qid]
        _sc, _qid, qcode, qkind, qlvl, znode, xp, yp, _spk_tok, _lkeys, _qenpcs = item_meta
        cleaned_names = {
            loc: re.sub(r"[\ue000-\uf8ff]\s*", "", val).strip()
            for loc, val in quest_names_i18n[qid].items()
        }
        quests_dict[qid] = {
            "id": int(qid),
            "code": qcode,
            "kind": qkind,
            "level": qlvl,
            "zoneId": znode,
            "xPct": xp,
            "yPct": yp,
            "names": cleaned_names,
        }
        for loc in quest_shard_locales:
            loc_dlgs: list[dict[str, str]] = []
            for blk in dlg_blocks:
                spk_obj = blk.get("speaker", "")
                spk_str = (
                    (spk_obj.get(loc) or spk_obj.get("en") or spk_obj.get("zh-CN") or "")
                    if isinstance(spk_obj, dict)
                    else str(spk_obj)
                )
                lines_obj = blk.get("lines", {})
                line_str = (
                    lines_obj.get(loc)
                    or lines_obj.get("en")
                    or lines_obj.get("zh-CN")
                    or ""
                )
                if line_str:
                    loc_dlgs.append({"speaker": spk_str, "line": line_str})
            if loc_dlgs:
                quest_dialogues_by_locale[loc][qid] = loc_dlgs

    quest_shards = {
        loc: {
            "schemaVersion": 1,
            "locale": loc,
            "dialogues": quest_dialogues_by_locale[loc],
        }
        for loc in quest_shard_locales
    }

    zh_lore_path = repo_root / "src" / "lib" / "chronicle" / "data" / "lore" / "zh-CN.json"
    existing_has_lore_ids: set[str] = set()
    if zh_lore_path.is_file():
        zh_shard = json.loads(zh_lore_path.read_text(encoding="utf-8"))
        existing_has_lore_ids = (
            {k for k, v in (zh_shard.get("nodeOverviews") or {}).items() if v}
            | {k for k, v in (zh_shard.get("nodeItemIds") or {}).items() if v}
            | {k for k, v in (zh_shard.get("nodeChronologyIds") or {}).items() if v}
            | {k for k, v in (zh_shard.get("nodePolityIds") or {}).items() if v}
            | {k for k, v in (zh_shard.get("nodeWeatherIds") or {}).items() if v}
            | {k for k, v in (zh_shard.get("nodeBgm") or {}).items() if v}
        )

    for nd in nodes_out:
        nd["questIds"] = [int(q) for q in node_quest_ids.get(nd["id"], []) if str(q) in quests_dict]
        r_lid = REGION_LOADING_IMAGE_IDS.get(nd["id"])
        if r_lid and r_lid in valid_loading_ids and "loadingImage" not in nd:
            nd["loadingImage"] = f"loading/loading-{r_lid:02d}.webp"
        if nd["id"] in existing_has_lore_ids:
            nd["hasLore"] = True

    # 6.9. 移除冗余的旧版三大洲底图 world01 与交互锚点，将东半球全部大陆/区域/未开放陆地/水系坐标统一归并至 8K 全世界总图 world04
    maps_out = [m for m in maps_out if m["id"] != "world01"]
    W4_CALIBRATED_BY_ID: dict[str, tuple[float, float]] = {
        "northern-empty": (36.2, 24.4),
        "aldenard": (41.8, 33.8),
        "ilsabard": (56.2, 32.6),
        "othard": (73.0, 36.6),
        "hingashi": (79.6, 28.8),
        "sea-of-stars": (53.12, 19.34),
        "sharlayan": (31.4, 31.0),
        "abalathia": (41.0, 39.2),
        "dravania": (35.5, 41.0),
        "coerthas": (38.0, 42.8),
        "gyr-abania": (46.6, 42.2),
        "black-shroud": (43.2, 46.2),
        "mor-dhona": (40.2, 50.0),
        "la-noscea": (35.3, 51.0),
        "thanalan": (40.0, 53.4),
        "zone-m5f2": (51.8, 27.2),
        "zone-m5t1": (61.5, 47.0),
        "zone-m5f1": (60.5, 45.4),
        "bozja": (64.6, 40.0),
        "zadnor": (65.2, 37.2),
        "delubrum-reginae": (63.2, 38.6),
        "dalmasca": (68.8, 45.2),
        "rabanastre": (68.8, 46.8),
        "golmore-jungle": (73.0, 48.2),
        "golmore": (73.2, 49.8),
        "ridorana": (68.8, 51.8),
        "valnain": (74.8, 51.2),
        "nalbina": (69.8, 49.2),
        "doman-enclave": (76.0, 41.2),
        "yanxia": (77.6, 37.5),
        "azim-steppe": (74.8, 32.5),
        "ruby-sea": (79.6, 41.2),
        "nagxia": (76.2, 45.8),
        "the-burn": (71.0, 40.2),
        "nhaama-desert": (71.6, 34.5),
        "skatay-range": (71.2, 43.8),
        "tail-mountains": (73.2, 29.6),
        "blindfrost": (73.4, 22.8),
        "corvos": (62.2, 40.8),
        "near-east": (57.6, 42.6),
        "werlyt": (48.4, 40.4),
        "landis": (58.7, 35.3),
        "aerslaent": (40.4, 20.3),
        "origin-isle": (41.3, 30.2),
        "isle-of-haam": (31.8, 25.2),
        "isle-of-yorn": (31.4, 34.4),
        "xelphatol": (43.8, 41.4),
        "paglthan": (42.8, 53.6),
        "cieldalaes": (36.2, 56.4),
        "mazlaya": (46.0, 51.4),
        "the-farreach": (37.2, 37.8),
        "abalathias-spine": (37.2, 39.2),
        "oghomoro": (34.0, 48.0),
        "vylbrand": (34.0, 49.4),
        "yafaem-saltmoor": (37.6, 47.2),
        "carteneau-flats": (38.6, 51.2),
        "pearl-shoals": (46.0, 49.2),
        "calmwind-cape": (40.6, 59.0),
        "dreaming-peak": (53.6, 47.2),
        "isle-of-uznair": (62.6, 52.4),
        "broken-promise-isle": (66.8, 27.8),
        "dalvalan-grath": (70.6, 28.5),
        "onsal-hakair": (72.0, 32.6),
        "the-tapestry": (76.2, 31.0),
        "rekkiel-peninsula": (79.8, 33.8),
        "the-maw": (74.8, 40.4),
        "glaricks-bend": (71.5, 52.6),
        "indigo-deep": (27.6, 43.2),
        "bloodbrine-sea": (32.8, 36.2),
        "merlthor-strait": (36.8, 49.6),
        "rhotano-sea": (35.6, 54.8),
        "dauz-bay": (41.8, 55.4),
        "rothlyt-sound": (45.5, 47.8),
        "sea-of-ash": (44.2, 57.6),
        "sea-of-jade": (48.8, 47.0),
        "drowning-sea": (49.8, 59.4),
        "silvertear-lake": (40.5, 47.8),
        "coerthas-river": (41.0, 42.8),
        "velodyna-river": (44.8, 45.6),
        "yugram-river": (43.2, 50.8),
        "soot-creek": (38.4, 53.2),
        "hathoeva-river": (42.4, 48.2),
        "the-bounty": (57.4, 40.8),
        "corvos-narrow": (63.2, 43.8),
        "sirensong-sea": (57.8, 59.8),
        "known-sea": (67.2, 34.4),
        "yanxia-bay": (77.5, 34.5),
        "one-river": (75.5, 37.8),
        "glass-ocean": (86.8, 51.5),
    }
    W4_CONTINENT_FOCUSES: dict[str, tuple[float, float, float]] = {
        "aldenard": (40.2, 46.5, 2.55),
        "ilsabard": (56.5, 38.0, 2.25),
        "othard": (74.0, 39.8, 2.35),
        "northern-empty": (36.5, 27.5, 2.45),
        "dalmasca": (71.2, 48.4, 3.45),
        "golmore-jungle": (73.0, 48.6, 3.85),
    }
    pre_w1_map_ids = {nd["id"] for nd in nodes_out if nd["mapId"] == "world01"}
    nodes_out = [nd for nd in nodes_out if nd["id"] not in ("three-continents", "three-continents-south-sea")]
    for nd in nodes_out:
        nid_cur = nd["id"]
        old_parent = nd["parentId"]
        was_on_w1_parent = old_parent in pre_w1_map_ids
        if old_parent == "three-continents":
            nd["parentId"] = "hydaelyn"
            if nid_cur in ("northern-empty", "sea-of-stars"):
                nd["pinMinScale"] = 1.35
        if (was_on_w1_parent or nid_cur in W4_CALIBRATED_BY_ID) and nd.get("pin"):
            if nid_cur in W4_CALIBRATED_BY_ID:
                wx, wy = W4_CALIBRATED_BY_ID[nid_cur]
            else:
                wx = round(0.6688 * nd["pin"]["xPct"] + 25.12, 2)
                wy = round(0.4882 * nd["pin"]["yPct"] + 12.85, 2)
            nd["pin"] = {"xPct": wx, "yPct": wy}
        if nd["mapId"] in ("world01", "world04"):
            nd["mapId"] = "world04"
            if nid_cur in W4_CONTINENT_FOCUSES:
                fx, fy, fsc = W4_CONTINENT_FOCUSES[nid_cur]
                nd["focus"] = {"xPct": fx, "yPct": fy, "scale": fsc}
            elif nd.get("pin"):
                nd["focus"] = {
                    "xPct": nd["pin"]["xPct"],
                    "yPct": nd["pin"]["yPct"],
                    "scale": nd["focus"]["scale"],
                }

    # 对区域层级（排除已逐像素网格校准的 world04 / world02 / region09）的兄弟地名签做轻量防重叠松弛
    zh_label_by_id = {nd["id"]: nd["names"].get("zh-CN", "") for nd in nodes_out}
    node_meta_by_id = {nd["id"]: nd for nd in nodes_out}
    map_aspect_by_id = {m["id"]: float(m["height"]) / float(m["width"]) for m in maps_out}
    pre_nudge_pins = {
        nd["id"]: (nd["pin"]["xPct"], nd["pin"]["yPct"])
        for nd in nodes_out
        if nd.get("pin")
    }
    children_by_parent: dict[str, list[dict]] = {}
    for nd in nodes_out:
        if (
            nd["parentId"]
            and nd.get("pin")
            and nd["tier"] != "locality"
            and not nd.get("isWaterway")
            and not nd.get("pinMinScale")
        ):
            children_by_parent.setdefault(nd["parentId"], []).append(nd)
    for pid_key, sibs in children_by_parent.items():
        p_node = node_meta_by_id.get(pid_key)
        if p_node and p_node["mapId"] in ("world04", "world02", "region09"):
            continue
        p_scale = float(p_node["focus"]["scale"]) if (p_node and p_node.get("focus")) else 1.0
        p_aspect = map_aspect_by_id.get(p_node["mapId"], 1.0) if p_node else 1.0
        nudge_overlapping_pins(sibs, zh_label_by_id, view_scale=p_scale, aspect_y=p_aspect)
    for nd in nodes_out:
        old_xy = pre_nudge_pins.get(nd["id"])
        if old_xy and nd.get("pin") and nd.get("focus"):
            p_node = node_meta_by_id.get(nd["parentId"] or "")
            if (
                p_node
                and p_node["mapId"] == nd["mapId"]
                and abs(nd["focus"]["xPct"] - old_xy[0]) < 0.05
                and abs(nd["focus"]["yPct"] - old_xy[1]) < 0.05
            ):
                nd["focus"]["xPct"] = nd["pin"]["xPct"]
                nd["focus"]["yPct"] = nd["pin"]["yPct"]

    # 8. 为顶层大地图（world04 原初世界 / world02 第一世界）注入原图标记跨级直达锚点（与同底图 node.pin 1:1 严格对齐，杜绝跨层级跳点）
    city_limsa_names = place_names_i18n.get("27") or i18n_lit("利姆萨·罗敏萨", "Limsa Lominsa", "リムサ・ロミンサ", "림사 로민사")
    city_gridania_names = place_names_i18n.get("39") or i18n_lit("格里达尼亚", "Gridania", "グリダニア", "그리다니아")
    city_uldah_names = place_names_i18n.get("51") or i18n_lit("乌尔达哈", "Ul'dah", "ウルダハ", "울다하")
    city_ishgard_names = place_names_i18n.get("62") or i18n_lit("伊修加德", "Ishgard", "イシュガルド", "이슈가르드")
    city_alamhigo_names = place_names_i18n.get("2292") or i18n_lit("阿拉米格", "Ala Mhigo", "アラミゴ", "알라미고", "Ala Mhigo", "Ala Mhigo")
    ruin_sharlayan_names = i18n_lit("萨雷安殖民旧址", "Sharlayan Colony", "シャーレアン植民都市跡", "샬레이안 식민도시 터")

    def build_dp(
        map_id: str,
        target_id: str,
        x_pct: float,
        y_pct: float,
        min_scale: float = 1.0,
        marker_kind: str | None = None,
        names_override: dict[str, str] | None = None,
    ) -> dict:
        target_nd = node_meta_by_id.get(target_id, {})
        parent_nd = node_meta_by_id.get(target_nd.get("parentId") or "", {})
        if parent_nd.get("mapId") == map_id and target_nd.get("pin"):
            eff_x = float(target_nd["pin"]["xPct"])
            eff_y = float(target_nd["pin"]["yPct"])
        else:
            eff_x = float(x_pct)
            eff_y = float(y_pct)
        dp_obj: dict = {
            "id": f"dp-{map_id}-{target_id}",
            "targetNodeId": target_id,
            "xPct": round(eff_x, 2),
            "yPct": round(eff_y, 2),
        }
        if min_scale > 1.0:
            dp_obj["minScale"] = round(min_scale, 2)
        if marker_kind:
            dp_obj["markerKind"] = marker_kind
        if target_nd.get("isWaterway"):
            dp_obj["isWaterway"] = True
        if names_override:
            dp_obj["names"] = names_override
        return dp_obj

    WORLD_DIRECT_PINS: dict[str, list[dict]] = {
        "world04": [
            # === 全览 1.0x 常驻：按 world04 实际纹理像素网格校准的原图大区绶带、独立主城纹章与外洋大名 ===
            build_dp("world04", "xak-tural", 13.8, 29.5, 1.0),
            build_dp("world04", "zone-x6t1", 14.8, 34.8, 1.0, "aetheryte"),
            build_dp("world04", "zone-y6t1", 17.2, 47.6, 1.0, "aetheryte"),
            build_dp("world04", "yok-tural", 15.2, 62.6, 1.0),
            build_dp("world04", "starshower-sea", 21.0, 46.4, 1.0),
            build_dp("world04", "indigo-deep", 27.6, 43.2, 1.0),
            build_dp("world04", "zone-k5t1", 31.2, 29.0, 1.0, "aetheryte"),
            build_dp("world04", "northern-empty", 36.2, 24.4, 1.0),
            build_dp("world04", "aldenard", 41.8, 33.8, 1.0),
            build_dp("world04", "limsa-lower", 34.2, 53.2, 1.0, "aetheryte", city_limsa_names),
            build_dp("world04", "zone-w1t1-01", 40.2, 55.8, 1.0, "aetheryte", city_uldah_names),
            build_dp("world04", "zone-f1t1", 42.8, 43.4, 1.0, "aetheryte", city_gridania_names),
            build_dp("world04", "zone-r2t1", 39.2, 39.4, 1.0, "aetheryte", city_ishgard_names),
            build_dp("world04", "sea-of-jade", 48.8, 47.0, 1.0),
            build_dp("world04", "zone-m5f2", 51.8, 27.2, 1.0, "aetheryte"),
            build_dp("world04", "ilsabard", 56.2, 32.6, 1.0),
            build_dp("world04", "near-east", 57.6, 42.6, 1.0),
            build_dp("world04", "zone-m5t1", 61.5, 47.0, 1.0, "aetheryte"),
            build_dp("world04", "sirensong-sea", 57.8, 59.8, 1.0),
            build_dp("world04", "blindfrost", 73.4, 22.8, 1.0),
            build_dp("world04", "othard", 73.0, 36.6, 1.0),
            build_dp("world04", "dalmasca", 68.8, 45.2, 1.0),
            build_dp("world04", "doman-enclave", 76.0, 41.2, 1.0, "aetheryte"),
            build_dp("world04", "hingashi", 79.6, 28.8, 1.0),
            build_dp("world04", "kugane", 81.0, 43.2, 1.0, "aetheryte"),
            build_dp("world04", "koshu", 85.5, 36.2, 1.0),
            build_dp("world04", "glass-ocean", 86.8, 51.5, 1.0),
            # === 放大至 >= 1.35x ~ 1.65x 自动浮现：次级区域、葛尔摩大密林、阿拉米格、海湾海峡与未开放岛屿/荒原 ===
            build_dp("world04", "yyasulani", 15.0, 40.4, 1.45),
            build_dp("world04", "loazeniheta", 19.8, 39.6, 1.45),
            build_dp("world04", "zone-x6f1", 16.0, 43.2, 1.45),
            build_dp("world04", "zone-y6f1", 15.0, 51.0, 1.45),
            build_dp("world04", "zone-y6f2", 18.2, 52.6, 1.45),
            build_dp("world04", "zone-y6f3", 22.0, 56.6, 1.45),
            build_dp("world04", "tyak-taka", 23.0, 65.2, 1.45),
            build_dp("world04", "deep-trench-sea", 7.2, 51.6, 1.45),
            build_dp("world04", "great-shallows", 26.6, 59.5, 1.45),
            build_dp("world04", "aerslaent", 40.4, 20.3, 1.45),
            build_dp("world04", "isle-of-haam", 31.8, 25.2, 1.45),
            build_dp("world04", "isle-of-yorn", 31.4, 34.4, 1.45),
            build_dp("world04", "origin-isle", 41.3, 30.2, 1.45),
            build_dp("world04", "bloodbrine-sea", 32.8, 36.2, 1.45),
            build_dp("world04", "dravania", 35.5, 41.0, 1.45),
            build_dp("world04", "zone-d2f2", 32.4, 42.2, 1.65, None, ruin_sharlayan_names),
            build_dp("world04", "coerthas", 38.0, 42.8, 1.55),
            build_dp("world04", "xelphatol", 43.8, 41.4, 1.55),
            build_dp("world04", "gyr-abania", 46.6, 42.2, 1.45),
            build_dp("world04", "zone-g3t1", 46.8, 45.2, 1.35, "aetheryte", city_alamhigo_names),
            build_dp("world04", "black-shroud", 43.2, 46.2, 1.55),
            build_dp("world04", "mor-dhona", 40.2, 50.0, 1.55),
            build_dp("world04", "la-noscea", 35.3, 51.0, 1.55),
            build_dp("world04", "thanalan", 40.0, 53.4, 1.55),
            build_dp("world04", "paglthan", 42.8, 53.6, 1.55),
            build_dp("world04", "cieldalaes", 36.2, 56.4, 1.55),
            build_dp("world04", "mazlaya", 46.0, 51.4, 1.55),
            build_dp("world04", "rhotano-sea", 35.6, 54.8, 1.45),
            build_dp("world04", "sea-of-ash", 44.2, 57.6, 1.45),
            build_dp("world04", "drowning-sea", 49.8, 59.4, 1.45),
            build_dp("world04", "the-bounty", 57.4, 40.8, 1.45),
            build_dp("world04", "corvos", 62.2, 40.8, 1.45),
            build_dp("world04", "corvos-narrow", 63.2, 43.8, 1.55),
            build_dp("world04", "dreaming-peak", 53.6, 47.2, 1.55),
            build_dp("world04", "zone-m5f1", 60.5, 45.4, 1.45),
            build_dp("world04", "isle-of-uznair", 62.6, 52.4, 1.55),
            build_dp("world04", "broken-promise-isle", 66.8, 27.8, 1.45),
            build_dp("world04", "dalvalan-grath", 70.6, 28.5, 1.45),
            build_dp("world04", "tail-mountains", 73.2, 29.6, 1.55),
            build_dp("world04", "the-tapestry", 76.2, 31.0, 1.55),
            build_dp("world04", "known-sea", 67.2, 34.4, 1.45),
            build_dp("world04", "onsal-hakair", 72.0, 32.6, 1.55),
            build_dp("world04", "azim-steppe", 74.8, 32.5, 1.45),
            build_dp("world04", "nhaama-desert", 71.6, 34.5, 1.55),
            build_dp("world04", "yanxia-bay", 77.5, 34.5, 1.55),
            build_dp("world04", "rekkiel-peninsula", 79.8, 33.8, 1.55),
            build_dp("world04", "one-river", 75.5, 37.8, 1.55),
            build_dp("world04", "yanxia", 77.6, 37.5, 1.45),
            build_dp("world04", "the-burn", 71.0, 40.2, 1.45),
            build_dp("world04", "the-maw", 74.8, 40.4, 1.65),
            build_dp("world04", "skatay-range", 71.2, 43.8, 1.55),
            build_dp("world04", "nagxia", 76.2, 45.8, 1.45),
            build_dp("world04", "golmore-jungle", 73.0, 48.2, 1.45),
            build_dp("world04", "glaricks-bend", 71.5, 52.6, 1.55),
            build_dp("world04", "valnain", 74.8, 51.2, 1.45),
            build_dp("world04", "nalbina", 69.8, 49.2, 1.55),
            build_dp("world04", "werlyt", 48.4, 40.4, 1.45),
            build_dp("world04", "landis", 58.7, 35.3, 1.55),
            build_dp("world04", "abalathia", 41.0, 39.2, 1.55),
            build_dp("world04", "ruby-sea", 79.6, 41.2, 1.45),
            build_dp("world04", "shishu", 82.2, 40.8, 1.45),
            build_dp("world04", "rasen-kaikyo", 83.5, 41.8, 1.55),
            build_dp("world04", "daitenzan", 86.4, 39.2, 1.45),
            build_dp("world04", "bukyo", 86.0, 42.2, 1.45),
            # === 放大至 >= 1.80x 自动浮现：艾欧泽亚内陆河流、湿地、平原与海岸细部题记 ===
            build_dp("world04", "the-farreach", 37.2, 37.8, 1.8),
            build_dp("world04", "abalathias-spine", 37.2, 39.2, 1.8),
            build_dp("world04", "oghomoro", 34.0, 48.0, 1.8),
            build_dp("world04", "vylbrand", 34.0, 49.4, 1.8),
            build_dp("world04", "merlthor-strait", 36.8, 49.6, 1.8),
            build_dp("world04", "yafaem-saltmoor", 37.6, 47.2, 1.8),
            build_dp("world04", "silvertear-lake", 40.5, 47.8, 1.8),
            build_dp("world04", "coerthas-river", 41.0, 42.8, 1.85),
            build_dp("world04", "velodyna-river", 44.8, 45.6, 1.85),
            build_dp("world04", "rothlyt-sound", 45.5, 47.8, 1.8),
            build_dp("world04", "pearl-shoals", 46.0, 49.2, 1.85),
            build_dp("world04", "hathoeva-river", 42.4, 48.2, 1.85),
            build_dp("world04", "carteneau-flats", 38.6, 51.2, 1.8),
            build_dp("world04", "yugram-river", 43.2, 50.8, 1.85),
            build_dp("world04", "soot-creek", 38.4, 53.2, 1.85),
            build_dp("world04", "dauz-bay", 41.8, 55.4, 1.85),
            build_dp("world04", "calmwind-cape", 40.6, 59.0, 1.85),
        ],
        "world02": [
            # === 第一世界总海图：按 world02 实际纹理像素网格校准的诺弗兰特八大主城、区域与隔海峡直达 ===
            build_dp("world02", "crystarium", 53.0, 59.8, 1.0, "aetheryte"),
            build_dp("world02", "eulmore", 24.2, 75.5, 1.0, "aetheryte"),
            build_dp("world02", "il-mheg", 38.8, 31.2, 1.0),
            build_dp("world02", "raktika", 59.2, 37.0, 1.0),
            build_dp("world02", "lakeland", 46.0, 47.6, 1.0),
            build_dp("world02", "kholusia", 29.2, 58.2, 1.0),
            build_dp("world02", "amh-araeng", 49.5, 71.2, 1.0),
            build_dp("world02", "tempest", 17.0, 51.0, 1.0),
            build_dp("world02", "see-dhona", 36.8, 54.5, 1.25),
        ],
    }
    for m_obj in maps_out:
        mid_key = m_obj["id"]
        if mid_key in WORLD_DIRECT_PINS:
            m_obj["directPins"] = WORLD_DIRECT_PINS[mid_key]

    payload = {
        "schemaVersion": 2,
        "rootIds": ["hydaelyn", "first-world", "ancient-world"],
        "maps": maps_out,
        "peoples": list(peoples_dict.values()),
        "nodes": nodes_out,
        "quests": list(quests_dict.values()),
    }
    require_clean("地域目录与任务对白", [*check_gazetteer(payload), *check_quests(payload, quest_shards)])
    if args.accept_csv:
        write_csv_registry(csv_tables, csv_registry, wb_csv_root.parent.name)
        print(f"[csv] 已重新登记 csv_inputs.json，共 {len(csv_changes)} 处不同")
    quests_shard_dir = data_out.parent / "quests"
    quests_shard_dir.mkdir(parents=True, exist_ok=True)
    for loc, shard_payload in quest_shards.items():
        (quests_shard_dir / f"{loc}.json").write_text(
            json.dumps(shard_payload, ensure_ascii=False, separators=(",", ":")) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    data_out.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(
        f"[done] maps={len(maps_out)}, peoples={len(peoples_dict)}, "
        f"nodes={len(nodes_out)}, quests={len(quests_dict)} -> {data_out.relative_to(repo_root)}"
    )


if __name__ == "__main__":
    main()
