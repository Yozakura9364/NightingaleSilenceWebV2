#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""为「幻想」(#/ffxiv/atlas) 生成秒开 WebP 基础底图与 AI 超分按需视口瓦片金字塔。

架构设计：
1. 基础层（第 0 层）：将全部 117 张 2048px 地图编码为高质量 WebP（local-assets/chronicle/maps-webp/*.webp），
   首屏体积从 3.5~7.5MB PNG 降至 ~260~550KB，实现瞬间开图。
2. 高清瓦片层（第 1 层）：调用本机忽略目录 .tmp-upscaler 中的 waifu2x-ncnn-vulkan (CUNet, RTX 5090 D)：
   - 三大洲(world01)、海德林(world04)、第一世界(world02)：4x 超分至 8192px 宽，切为 4x2 按需 WebP 瓦片；
   - 全部 18 张 Region 区域总图(region00..17)：2x 超分至 4096x4096（其中远东之国 region09 额外 4x 至 8192x8192 切 4x4，满足红州/武京/紫州推镜），切为 2x2 / 4x4 按需 WebP 瓦片；
   - 超分后叠加轻量边缘微锐化与确定性微弱羊皮纸纤维噪点，消除 DXT1 4x4 块伪影同时保留古旧海图纸感。
3. 输出 local-assets/chronicle/tiles/manifest.json 供 extract-local-assets.py 注入 gazetteer.json。
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


WORLD_4X_TARGETS = {
    "world01": (4, 4, 2, 1.25),
    "world04": (4, 4, 2, 1.25),
    "world02": (4, 4, 2, 1.25),
    "region09": (4, 4, 4, 1.35),
}

REGION_2X_TARGETS = {
    f"region{i:02d}": (2, 2, 2, 1.38)
    for i in range(18)
    if f"region{i:02d}" not in WORLD_4X_TARGETS
}


def find_waifu2x_exe(repo_root: Path) -> tuple[Path, Path]:
    up_dir = repo_root / ".tmp-upscaler"
    exes = sorted(up_dir.rglob("waifu2x-ncnn-vulkan.exe"))
    if not exes:
        raise FileNotFoundError(
            "waifu2x-ncnn-vulkan.exe not found under .tmp-upscaler/."
        )
    exe = exes[-1]
    model_dir = exe.parent / "models-cunet"
    if not model_dir.is_dir():
        raise FileNotFoundError(f"models-cunet directory not found next to {exe}")
    return exe, model_dir


def add_subtle_parchment_grain(im: Image.Image, seed: int, strength: float = 2.0) -> Image.Image:
    """在 AI 超分去块后的大色块区域注入极微弱的单色纸纤维颗粒，避免高倍放大下出现塑料平滑感。"""
    arr = np.asarray(im, dtype=np.int16)
    rng = np.random.default_rng(seed)
    # 使用半分辨率柔和颗粒上采样，更贴近真实羊皮纸纤维尺度
    gh = max(1, arr.shape[0] // 2)
    gw = max(1, arr.shape[1] // 2)
    grain_small = rng.normal(0.0, strength, size=(gh, gw)).astype(np.float32)
    grain_im = Image.fromarray(grain_small, mode="F").resize(
        (arr.shape[1], arr.shape[0]), Image.Resampling.BILINEAR
    )
    grain = np.asarray(grain_im, dtype=np.int16)[..., None]
    out = np.clip(arr + grain, 0, 255).astype(np.uint8)
    return Image.fromarray(out, mode="RGB")


def convert_base_webp(src_png: Path, dst_webp: Path, force: bool) -> tuple[str, int]:
    if dst_webp.is_file() and not force and dst_webp.stat().st_mtime >= src_png.stat().st_mtime:
        return src_png.stem, 0
    dst_webp.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src_png) as im:
        rgb = im.convert("RGB")
        rgb.save(dst_webp, format="WEBP", quality=90, method=4)
    return src_png.stem, dst_webp.stat().st_size


def build_superres_tiles(
    map_id: str,
    src_png: Path,
    tile_root: Path,
    tmp_dir: Path,
    exe: Path,
    model_dir: Path,
    scale: int,
    cols: int,
    rows: int,
    min_scale: float,
    force: bool,
) -> dict:
    out_dir = tile_root / map_id
    out_dir.mkdir(parents=True, exist_ok=True)
    expected_tiles = [out_dir / f"{c}_{r}.webp" for r in range(rows) for c in range(cols)]

    with Image.open(src_png) as orig_im:
        orig_w, orig_h = orig_im.size

    full_w = orig_w * scale
    full_h = orig_h * scale

    if (
        not force
        and all(t.is_file() and t.stat().st_mtime >= src_png.stat().st_mtime for t in expected_tiles)
    ):
        return {
            "dir": f"tiles/{map_id}",
            "cols": cols,
            "rows": rows,
            "fullWidth": full_w,
            "fullHeight": full_h,
            "minScale": min_scale,
        }

    tmp_up = tmp_dir / f"_up_{map_id}_{scale}x.png"
    cmd = [
        str(exe),
        "-i", str(src_png),
        "-o", str(tmp_up),
        "-n", "1",
        "-s", str(scale),
        "-m", str(model_dir),
        "-g", "0",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not tmp_up.is_file():
        raise RuntimeError(
            f"waifu2x failed for {map_id} (code={res.returncode}): {res.stderr[-400:]}"
        )

    try:
        Image.MAX_IMAGE_PIXELS = None
        with Image.open(tmp_up) as up_im:
            up_rgb = up_im.convert("RGB")
            if up_rgb.size != (full_w, full_h):
                up_rgb = up_rgb.resize((full_w, full_h), Image.Resampling.LANCZOS)
            sharpened = up_rgb.filter(
                ImageFilter.UnsharpMask(radius=1.05, percent=42, threshold=2)
            )
        grained = add_subtle_parchment_grain(
            sharpened,
            seed=sum(ord(ch) for ch in map_id) + scale * 97,
            strength=1.8 if scale == 4 else 1.4,
        )

        tile_w = full_w // cols
        tile_h = full_h // rows
        total_kb = 0
        for r in range(rows):
            y0 = r * tile_h
            y1 = full_h if r == rows - 1 else (r + 1) * tile_h
            for c in range(cols):
                x0 = c * tile_w
                x1 = full_w if c == cols - 1 else (c + 1) * tile_w
                crop = grained.crop((x0, y0, x1, y1))
                t_path = out_dir / f"{c}_{r}.webp"
                crop.save(t_path, format="WEBP", quality=90, method=4)
                total_kb += t_path.stat().st_size // 1024

        print(
            f"[tiles] {map_id:<10} {orig_w}x{orig_h} -> {full_w}x{full_h} "
            f"({cols}x{rows} tiles, total={total_kb}KB)"
        )
    finally:
        if tmp_up.is_file():
            tmp_up.unlink()

    return {
        "dir": f"tiles/{map_id}",
        "cols": cols,
        "rows": rows,
        "fullWidth": full_w,
        "fullHeight": full_h,
        "minScale": min_scale,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    sys.stdout.reconfigure(encoding="utf-8")
    repo_root = Path(__file__).resolve().parents[2]
    maps_dir = repo_root / "local-assets" / "chronicle" / "maps"
    webp_dir = repo_root / "local-assets" / "chronicle" / "maps-webp"
    tile_root = repo_root / "local-assets" / "chronicle" / "tiles"
    tmp_dir = repo_root / ".tmp-upscaler"

    png_files = sorted(maps_dir.glob("*.png"))
    if not png_files:
        raise FileNotFoundError(f"No map PNGs found in {maps_dir}")

    # 1. 并行转换全部 117 张基础底图为高速 WebP
    newly_webp = 0
    total_webp_bytes = 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        futs = [
            pool.submit(convert_base_webp, p, webp_dir / f"{p.stem}.webp", args.force)
            for p in png_files
        ]
        for fut in futs:
            _stem, sz = fut.result()
            if sz > 0:
                newly_webp += 1
                total_webp_bytes += sz
    print(
        f"[base-webp] total={len(png_files)}, newly_encoded={newly_webp}, "
        f"new_size={total_webp_bytes // 1024}KB"
    )

    # 2. 调用 RTX 5090 D 为总图（4x 8K）与全部区域海图（2x 4K / 远东 4x 8K）构建按需 WebP 瓦片金字塔
    exe, model_dir = find_waifu2x_exe(repo_root)
    all_targets = {**WORLD_4X_TARGETS, **REGION_2X_TARGETS}
    tiles_manifest: dict[str, dict] = {}

    for map_id, (scale, cols, rows, min_sc) in all_targets.items():
        src_png = maps_dir / f"{map_id}.png"
        if not src_png.is_file():
            continue
        meta = build_superres_tiles(
            map_id=map_id,
            src_png=src_png,
            tile_root=tile_root,
            tmp_dir=tmp_dir,
            exe=exe,
            model_dir=model_dir,
            scale=scale,
            cols=cols,
            rows=rows,
            min_scale=min_sc,
            force=args.force,
        )
        tiles_manifest[map_id] = meta

    manifest_payload = {
        "webpBaseDir": "maps-webp",
        "webpIds": [p.stem for p in png_files if (webp_dir / f"{p.stem}.webp").is_file()],
        "tiles": tiles_manifest,
    }
    tile_root.mkdir(parents=True, exist_ok=True)
    manifest_path = tile_root / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"[done] manifest written -> {manifest_path.relative_to(repo_root)} (tiled maps={len(tiles_manifest)})")


if __name__ == "__main__":
    main()
