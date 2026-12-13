"""韩服物品高清图标（_hd.png）增量同步工具。

素材链路：韩服官方指南图床 -> 本地基线(H:\\解包\\icon-kr) -> COS 镜像(nine-1326554799/ui/icon) -> COS/CDN。

- 来源 URL 形如 https://image.ff14.co.kr/guide/resources/images/GV7.5/<folder>/<id>.png，
  已与既有 icon-kr 基线做 SHA-256 三样本比对确认；远端文件名无 _hd 后缀，落盘统一为 <id>_hd.png。
- 缺口默认按当前韩文 Item.csv 的 Icon 列与基线求差；对 200000 这类"图床存在但 Item.csv
  不引用"的段，用 --sweep-folder 全段探测补全。
- 只新增、不覆盖、不删除；已存在的 _hd 文件不会重新请求。
- 机器路径不写入本仓库：从已忽略的 server/glamour/.runtime/kr-icon-sync-config.json 读取，
  CLI 参数可逐项覆盖。

用法：
  python server/glamour/tools/sync_kr_item_icons.py --check          # 只算缺口
  python server/glamour/tools/sync_kr_item_icons.py                  # 按 Item.csv 补缺
  python server/glamour/tools/sync_kr_item_icons.py --sweep-folder 200000
  python server/glamour/tools/sync_kr_item_icons.py --heal-placeholders           # 检测占位图并重拉
  python server/glamour/tools/sync_kr_item_icons.py --heal-placeholders --check   # 只列疑似占位图
  python server/glamour/tools/sync_kr_item_icons.py --heal-ids 57385 57387        # 强制重拉指定编号

自愈（heal）说明：韩服更新刚落地时，图床缺失的图标曾被种成 "X.Y" 版本号占位 PNG；
此时基线"已有文件"的只增不覆盖规则会让占位图永久滞留。heal 模式只对候选编号重新
请求图床：拿到真实图且与本地不同才覆盖基线 + 镜像；图床仍 404 则保留本地文件。
覆盖后自动清理本机 /api/icon 代理缓存（.runtime/icon-cache），生产服务器的同名
缓存文件需另行清理。
占位图检测依赖 Pillow（可选依赖）：无 Pillow 时改用 --heal-ids 显式指定编号。
"""

import argparse
import csv
import hashlib
import io
import json
import os
import struct
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
GLAMOUR_DIR = TOOLS_DIR.parent
RUNTIME_DIR = GLAMOUR_DIR / ".runtime"
CONFIG_PATH = RUNTIME_DIR / "kr-icon-sync-config.json"
REPORT_DIR = RUNTIME_DIR / "kr-icon-sync"

DEFAULT_SOURCE_TEMPLATE = (
    "https://image.ff14.co.kr/guide/resources/images/GV7.5/{folder}/{id}.png"
)
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
MAX_BYTES = 1024 * 1024
MAX_RETRIES = 3
RETRY_BASE_SECONDS = 1.5
TIMEOUT_SECONDS = 15
USER_AGENT = "NightingaleSilence KR guide icon sync/1.0"
REFERER = "https://guide.ff14.co.kr/"


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def icon_relative_path(icon_id: int) -> str:
    name = f"{icon_id:06d}_hd.png"
    return f"{name[:3]}000/{name}"


def source_url_for(template: str, icon_id: int) -> str:
    name = f"{icon_id:06d}"
    return template.format(folder=name[:3] + "000", id=name)


def parse_csv_icon_ids(text: str) -> set:
    rows = list(csv.reader(io.StringIO(text)))
    if len(rows) < 4:
        raise ValueError("Item.csv 内容过短（需要三行表头 + 数据行）")
    headers = [value.strip().lstrip("﻿").strip() for value in rows[1]]
    if "Icon" not in headers:
        raise ValueError("Item.csv 第二行找不到 Icon 列")
    icon_idx = headers.index("Icon")
    ids = set()
    for row in rows[3:]:
        if len(row) <= icon_idx:
            continue
        value = row[icon_idx].strip()
        if value.isdigit() and 0 < int(value) <= 999999:
            ids.add(int(value))
    return ids


def scan_baseline_ids(baseline_dir: Path) -> set:
    ids = set()
    if not baseline_dir.is_dir():
        raise ValueError(f"基线目录不存在: {baseline_dir}")
    for path in baseline_dir.rglob("*_hd.png"):
        name = path.name
        if len(name) == 13 and name.endswith("_hd.png") and name[:6].isdigit():
            ids.add(int(name[:6]))
    return ids


def load_config(overrides: dict, config_path=None) -> dict:
    path = Path(config_path) if config_path else CONFIG_PATH
    if path.is_file():
        config = json.loads(path.read_text(encoding="utf-8"))
    else:
        config = {}
    config.update({key: value for key, value in overrides.items() if value is not None})
    for required in ("csvPath", "baselineDir", "mirrorDir"):
        if not config.get(required):
            raise ValueError(
                f"缺少配置项 {required}：请在 {path} 或 CLI 参数中提供"
                f"（模板见 docs/ai/data/ffxiv/kr-item-icon-sync.md）"
            )
    config.setdefault("sourceTemplate", DEFAULT_SOURCE_TEMPLATE)
    config.setdefault("workers", 4)
    config.setdefault("maxRetries", MAX_RETRIES)
    config.setdefault("timeoutSeconds", TIMEOUT_SECONDS)
    config.setdefault("requestIntervalSeconds", 0)
    config.setdefault("stagingDir", None)
    return config


def fetch_icon(template: str, icon_id: int, max_retries: int, timeout_seconds: float):
    """返回 (data, error)；error 为 (kind, message)。404 视为 not-exists。"""
    source_url = source_url_for(template, icon_id)
    last = None
    for attempt in range(max_retries + 1):
        try:
            request = urllib.request.Request(
                source_url,
                headers={
                    "User-Agent": USER_AGENT,
                    "Accept-Language": "ko-KR,ko;q=0.9",
                    "Referer": REFERER,
                },
            )
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                data = response.read(MAX_BYTES + 1)
            if not data.startswith(PNG_MAGIC):
                return None, ("invalid", "not PNG", source_url)
            return data, (None, None, source_url)
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None, ("not-exists", "HTTP 404", source_url)
            last = ("network", f"HTTP {error.code}", source_url)
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            last = ("network", f"network: {error}", source_url)
        if attempt < max_retries:
            time.sleep(RETRY_BASE_SECONDS * (attempt + 1))
    return None, last


def write_all_targets(data: bytes, relative_path: str, targets: list, overwrite: bool = False):
    for root in targets:
        target = Path(root) / relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_file() and not overwrite:
            continue
        tmp = target.with_suffix(".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, target)


PLACEHOLDER_SATURATION_MAX = 0.10
PLACEHOLDER_BRIGHT_FRACTION_MIN = 0.15
DEFAULT_ICON_CACHE_DIR = RUNTIME_DIR / "icon-cache"


def is_placeholder_png(path) -> bool:
    """识别 "X.Y" 版本号占位图：近灰度 + 大面积白色文字。

    判定为近似灰度（平均饱和度低）且高亮像素占比高的图。真实装备图标即使
    偏灰也几乎不含纯白大色块；误报代价只是多一次下载并与同源真图比对，可接受。
    """
    try:
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError(
            "占位图检测需要 Pillow（本机 pip install pillow）；"
            "或改用 --heal-ids 显式指定编号"
        ) from exc
    with Image.open(path) as image:
        pixels = image.convert("RGBA").getdata()
        opaque = 0
        saturation_total = 0.0
        bright = 0
        for r, g, b, a in pixels:
            if a < 128:
                continue
            opaque += 1
            hi, lo = max(r, g, b), min(r, g, b)
            saturation_total += 0.0 if hi == 0 else (hi - lo) / hi
            if r + g + b > 600:
                bright += 1
    if not opaque:
        return False
    return (
        saturation_total / opaque < PLACEHOLDER_SATURATION_MAX
        and bright / opaque > PLACEHOLDER_BRIGHT_FRACTION_MIN
    )


def find_placeholder_ids(baseline_dir) -> list:
    """扫描基线 _hd.png，返回疑似版本号占位图的 icon 编号列表。"""
    root = Path(baseline_dir)
    if not root.is_dir():
        raise ValueError(f"基线目录不存在: {baseline_dir}")
    hits = []
    for path in root.rglob("*_hd.png"):
        name = path.name
        if len(name) == 13 and name[:6].isdigit() and is_placeholder_png(path):
            hits.append(int(name[:6]))
    return sorted(hits)


def heal_icons(icon_ids, config, targets):
    """对指定编号强制重拉图床：拿到真图且与本地不同才覆盖。

    返回 dict：healed（实际覆盖）、unchanged（图床与本地一致）、missing（图床 404）、
    failed（网络失败）、invalid（非法响应）。
    """
    results = {"healed": [], "unchanged": [], "missing": [], "failed": [], "invalid": []}
    baseline_root = Path(config["baselineDir"])
    for icon_id in sorted(icon_ids):
        data, err = fetch_icon(
            config["sourceTemplate"], icon_id, config["maxRetries"], config["timeoutSeconds"]
        )
        kind, message, source_url = err
        relative_path = icon_relative_path(icon_id)
        if not data:
            bucket = "missing" if kind == "not-exists" else ("invalid" if kind == "invalid" else "failed")
            results[bucket].append({"iconId": icon_id, "error": message, "sourceUrl": source_url})
            print(f"{bucket.upper()} {icon_id:06d} {message}", flush=True)
            continue

        local_path = baseline_root / relative_path
        if local_path.is_file() and hashlib.sha256(local_path.read_bytes()).hexdigest() == hashlib.sha256(data).hexdigest():
            results["unchanged"].append({"iconId": icon_id, "relativePath": relative_path})
            print(f"UNCHANGED {icon_id:06d} 图床与本地一致", flush=True)
            continue

        write_all_targets(data, relative_path, targets, overwrite=True)
        results["healed"].append({
            "iconId": icon_id,
            "relativePath": relative_path,
            "sourceUrl": source_url,
            "sha256": hashlib.sha256(data).hexdigest(),
            "byteSize": len(data),
            "replaced": local_path.is_file(),
            "healedAt": now_iso(),
        })
        print(f"HEALED {icon_id:06d} {len(data)}B", flush=True)

    purged = purge_icon_cache([item["iconId"] for item in results["healed"]], config)
    if purged:
        print(f"已清理 icon-cache: {purged} 个文件", flush=True)
    return results


def icon_cache_dir(config) -> Path:
    if config.get("iconCacheDir"):
        return Path(config["iconCacheDir"])
    return Path(os.environ.get("NSGLAMOUR_ICON_CACHE_DIR", str(DEFAULT_ICON_CACHE_DIR)))


def purge_icon_cache(icon_ids, config=None) -> int:
    """删除 /api/icon 代理缓存中对应编号的 _hd/_hr1 文件，返回删除数。"""
    cache_root = icon_cache_dir(config or {})
    purged = 0
    for icon_id in icon_ids:
        folder = f"{icon_id:06d}"[:3] + "000"
        for suffix in ("hd", "hr1"):
            target = cache_root / folder / f"{icon_id:06d}_{suffix}.png"
            try:
                if target.is_file():
                    target.unlink()
                    purged += 1
            except OSError:
                pass
    return purged


def worker(queue, results, config, targets, counter, lock):
    interval = config["requestIntervalSeconds"]
    while True:
        try:
            icon_id = queue.get_nowait()
        except Exception:
            return
        data, err = fetch_icon(
            config["sourceTemplate"], icon_id, config["maxRetries"], config["timeoutSeconds"]
        )
        kind, message, source_url = err
        if data:
            relative_path = icon_relative_path(icon_id)
            write_all_targets(data, relative_path, targets)
            results["manifest"].append({
                "iconId": icon_id,
                "relativePath": relative_path,
                "sourceUrl": source_url,
                "sha256": hashlib.sha256(data).hexdigest(),
                "byteSize": len(data),
                "width": struct.unpack(">II", data[16:24])[0],
                "height": struct.unpack(">II", data[16:24])[1],
                "fetchedAt": now_iso(),
            })
            line = f"OK {icon_id:06d} {len(data)}B"
        else:
            results[kind].append({
                "iconId": icon_id, "sourceUrl": source_url,
                "kind": kind, "error": message, "recordedAt": now_iso(),
            })
            line = f"{kind.upper()} {icon_id:06d} {message}"
        with lock:
            counter[0] += 1
            done = counter[0]
        print(f"[{done}] {line}", flush=True)
        if interval > 0:
            time.sleep(interval)


def download_all(icon_ids, config, targets):
    import queue as queue_mod

    queue = queue_mod.Queue()
    for icon_id in icon_ids:
        queue.put(icon_id)
    results = {"manifest": [], "not-exists": [], "network": [], "invalid": []}
    counter = [0]
    lock = threading.Lock()
    workers = max(1, int(config["workers"]))
    threads = [
        threading.Thread(target=worker, args=(queue, results, config, targets, counter, lock), daemon=True)
        for _ in range(workers)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return results


def write_report(payload: dict) -> Path:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = REPORT_DIR / f"report-{stamp}.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return path


def summarize(mode, missing, results, config, elapsed):
    return {
        "mode": mode,
        "generatedAt": now_iso(),
        "csvPath": config.get("csvPath"),
        "sourceBaseUrl": config["sourceTemplate"],
        "missingCount": len(missing),
        "downloaded": len(results["manifest"]),
        "notExists": len(results["not-exists"]),
        "failed": len(results["network"]),
        "invalid": len(results["invalid"]),
        "workers": config["workers"],
        "elapsedSeconds": round(elapsed, 1),
        "targets": [str(Path(target)) for target in targets_for(config)],
    }


def targets_for(config):
    targets = [config["baselineDir"], config["mirrorDir"]]
    if config.get("stagingDir"):
        targets.append(config["stagingDir"])
    return targets


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="韩服物品高清图标增量同步")
    parser.add_argument("--check", action="store_true", help="只计算缺口，不联网不写盘")
    parser.add_argument("--sweep-folder", type=int, metavar="NNN000",
                        help="整段探测一个目录（如 200000），补齐图床存在但 Item.csv 不引用的图标")
    parser.add_argument("--heal-placeholders", action="store_true",
                        help="扫描基线中的版本号占位图（需 Pillow），对命中编号强制重拉图床")
    parser.add_argument("--heal-ids", type=int, nargs="+", metavar="ICON_ID",
                        help="对指定编号强制重拉图床（本地为占位或过期时修复）")
    parser.add_argument("--csv", dest="csvPath", default=None)
    parser.add_argument("--baseline", dest="baselineDir", default=None)
    parser.add_argument("--mirror", dest="mirrorDir", default=None)
    parser.add_argument("--staging", dest="stagingDir", default=None)
    parser.add_argument("--source-template", dest="sourceTemplate", default=None)
    parser.add_argument("--workers", type=int, default=None)
    args = parser.parse_args()

    heal_mode = bool(args.heal_placeholders or args.heal_ids)

    config = load_config({
        "csvPath": args.csvPath,
        "baselineDir": args.baselineDir,
        "mirrorDir": args.mirrorDir,
        "stagingDir": args.stagingDir,
        "sourceTemplate": args.sourceTemplate,
        "workers": args.workers,
    })

    if heal_mode:
        if args.heal_ids:
            heal_ids = sorted(set(args.heal_ids))
            print(f"mode=heal-ids ids={len(heal_ids)}")
        else:
            heal_ids = find_placeholder_ids(config["baselineDir"])
            print(f"mode=heal-placeholders suspects={len(heal_ids)} ids={heal_ids}")
        if args.check:
            return 0
        if not heal_ids:
            print("没有需要自愈的编号。")
            return 0
        started = time.time()
        results = heal_icons(heal_ids, config, targets_for(config))
        summary = {
            "mode": "heal-ids" if args.heal_ids else "heal-placeholders",
            "generatedAt": now_iso(),
            "candidates": len(heal_ids),
            "healed": len(results["healed"]),
            "unchanged": len(results["unchanged"]),
            "missing": len(results["missing"]),
            "failed": len(results["failed"]),
            "invalid": len(results["invalid"]),
            "elapsedSeconds": round(time.time() - started, 1),
            "targets": [str(Path(target)) for target in targets_for(config)],
        }
        report = {"summary": summary, "healed": results["healed"], "failures": results["failed"] + results["invalid"]}
        report_path = write_report(report)
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        print(f"report={report_path}")
        if results["healed"]:
            print("注意：heal 覆盖了 COS 镜像中的既有对象，上传后若 CDN 仍显示旧图需刷新对应 URL。")
        return 1 if results["failed"] or results["invalid"] else 0

    csv_text = Path(config["csvPath"]).read_text(encoding="utf-8-sig")
    csv_ids = parse_csv_icon_ids(csv_text)
    existing = scan_baseline_ids(Path(config["baselineDir"]))

    if args.sweep_folder is not None:
        folder_start = (args.sweep_folder // 1000) * 1000
        missing = [i for i in range(folder_start, folder_start + 1000) if i not in existing]
        mode = f"sweep-folder {folder_start:06d}"
    else:
        missing = sorted(csv_ids - existing)
        mode = "csv-diff"

    print(f"mode={mode} csvIcons={len(csv_ids)} localHd={len(existing)} missing={len(missing)}")
    if args.sweep_folder is not None:
        print("（sweep 的 missing 是待探测编号；图床上不存在的空洞会记为 notExists，不算失败）")
    if args.check:
        from collections import Counter

        by_folder = Counter(f"{i // 1000 * 1000:06d}" for i in missing)
        print("缺口分布:", dict(sorted(by_folder.items())))
        return 0
    if not missing:
        print("没有缺口，无需下载。")
        return 0

    started = time.time()
    results = download_all(missing, config, targets_for(config))
    summary = summarize(mode, missing, results, config, time.time() - started)
    report = {"summary": summary, "manifest": results["manifest"], "failures": results["network"] + results["invalid"]}
    report_path = write_report(report)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"report={report_path}")
    if results["network"] or results["invalid"]:
        failed_ids = sorted(item["iconId"] for item in results["network"] + results["invalid"])
        print(f"存在失败，可重跑本命令自动只补失败项：{failed_ids}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
