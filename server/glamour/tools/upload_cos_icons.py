"""COS ui/icon 增量上传工具：把本地 COS 镜像目录的改动上传到对象存储。

素材链路最后一公里：本地镜像(<bucket>/ui/icon) -> COS -> CDN
(img.nightingalesilence.com)。历史上这一步由 COSBrowser 人工同步；本工具把
"选哪些文件、怎么防误传"固化成脚本：

- 候选只来自三处：--files 显式列表、--from-report 某次 sync 报告、--since 按 mtime。
- 对象路径必须匹配 ui/icon/<NNN000>/[hq/]<NNNNNN>_(hd|hr1).png，命中受保护前缀
  （ui/info-custom/**、ui/sprites/** 或任何不匹配的路径）立即整体中止。
- 默认只预览（dry-run），--yes 才真正调用 coscmd 上传；只上传不删除。
- coscmd 需要一次性 `coscmd config` 配置凭据（密钥不进仓库、不进参数）。
- 覆盖已有对象（heal 修复占位图）后，CDN 边缘可能仍缓存旧图，需在 CDN 控制台
  刷新对应 URL；新增对象不需要刷新。

用法：
  python server/glamour/tools/upload_cos_icons.py                     # 预览最近一次 sync 报告的文件
  python server/glamour/tools/upload_cos_icons.py --yes               # 实际上传
  python server/glamour/tools/upload_cos_icons.py --sync              # 全目录 md5 增量同步（预览）
  python server/glamour/tools/upload_cos_icons.py --sync --yes        # 全目录增量同步（执行）
  python server/glamour/tools/upload_cos_icons.py --from-report <path> [--yes]
  python server/glamour/tools/upload_cos_icons.py --files 057000/057387_hd.png [...] [--yes]
  python server/glamour/tools/upload_cos_icons.py --since 2026-10-09 [--yes]
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
GLAMOUR_DIR = TOOLS_DIR.parent
RUNTIME_DIR = GLAMOUR_DIR / ".runtime"
CONFIG_PATH = RUNTIME_DIR / "kr-icon-sync-config.json"
REPORT_DIR = RUNTIME_DIR / "kr-icon-sync"
STATE_DIR = RUNTIME_DIR / "cos-icon-upload"

ICON_REL_RE = re.compile(r"^\d{6}/(?:(?:hq|chs)/)?\d{6}_(?:hd|hr1)\.png$")
COS_ICON_PREFIX = "ui/icon"
PREVIEW_LIMIT = 20


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def load_mirror_dir() -> Path:
    """复用 kr-icon-sync-config.json 的 mirrorDir 作为本地镜像根。"""
    if CONFIG_PATH.is_file():
        config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        if config.get("mirrorDir"):
            return Path(config["mirrorDir"])
    raise ValueError(
        f"缺少 mirrorDir：请在 {CONFIG_PATH} 中配置，或用 --mirror 覆盖"
    )


def derive_bucket(mirror_dir: Path) -> str:
    """镜像目录约定为 <根>/<bucket>/ui/icon，取 bucket 段名。"""
    parts = mirror_dir.resolve().parts
    try:
        idx = parts.index("icon")
        if idx >= 2 and parts[idx - 1] == "ui":
            return parts[idx - 2]
    except ValueError:
        pass
    raise ValueError(
        f"无法从镜像目录推导 bucket 名（约定 <根>/<bucket>/ui/icon）: {mirror_dir}"
    )


def normalize_relative_path(value: str) -> str:
    return value.replace("\\", "/").lstrip("/")


def collect_candidates(mirror_dir: Path, args) -> list:
    """返回 [{'rel': '057000/057387_hd.png', 'abs': Path}]，只做收集不做过滤。"""
    rel_paths = []

    if args.files:
        rel_paths.extend(normalize_relative_path(item) for item in args.files)

    report_path = args.from_report
    if report_path is None and not args.files and not args.since:
        reports = sorted(REPORT_DIR.glob("report-*.json")) if REPORT_DIR.is_dir() else []
        report_path = str(reports[-1]) if reports else None
    if report_path:
        report = json.loads(Path(report_path).read_text(encoding="utf-8"))
        for entry in report.get("manifest") or []:
            rel_paths.append(normalize_relative_path(entry["relativePath"]))
        for entry in report.get("healed") or []:
            rel_paths.append(normalize_relative_path(entry["relativePath"]))

    if args.since:
        cutoff = datetime.fromisoformat(args.since).timestamp()
        for path in mirror_dir.rglob("*.png"):
            if path.is_file() and path.stat().st_mtime >= cutoff:
                rel_paths.append(normalize_relative_path(str(path.relative_to(mirror_dir))))

    seen = {}
    for rel in rel_paths:
        seen.setdefault(rel, mirror_dir / rel)
    return [{"rel": rel, "abs": abs_path} for rel, abs_path in sorted(seen.items())]


def validate_candidates(candidates: list, mirror_dir: Path) -> list:
    """路径守卫：只允许 ui/icon/<NNN000>/[hq/]<NNNNNN>_(hd|hr1).png。"""
    bad = [item["rel"] for item in candidates if not ICON_REL_RE.match(item["rel"])]
    if bad:
        raise ValueError(
            "候选路径不符合 ui/icon/<NNN000>/<NNNNNN>_(hd|hr1).png，已中止："
            + ", ".join(bad[:10])
            + (" ..." if len(bad) > 10 else "")
        )
    missing = [item["rel"] for item in candidates if not item["abs"].is_file()]
    for rel in missing:
        print(f"WARN 本地缺失跳过: {rel}", flush=True)
    return [item for item in candidates if item["abs"].is_file()]


def find_coscmd() -> str:
    binary = shutil.which("coscmd")
    if not binary:
        raise RuntimeError(
            "找不到 coscmd。请先 pip install coscmd 并执行一次性 "
            "`coscmd config -a <SecretId> -s <SecretKey> -b <bucket> -r <region>`；"
            "凭据写到 ~/.cos.conf，不进仓库。"
        )
    return binary


def upload_all(coscmd: str, candidates: list, mirror_dir: Path) -> list:
    failures = []
    total = len(candidates)
    for index, item in enumerate(candidates, 1):
        cos_path = f"{COS_ICON_PREFIX}/{item['rel']}"
        result = subprocess.run(
            [coscmd, "upload", "-f", str(item["abs"]), cos_path],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if result.returncode != 0:
            failures.append({"rel": item["rel"], "cosPath": cos_path, "stderr": result.stderr.strip()})
            print(f"[{index}/{total}] FAIL {cos_path}", flush=True)
        else:
            print(f"[{index}/{total}] OK {cos_path}", flush=True)
    return failures


def write_state(payload: dict) -> Path:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    path = STATE_DIR / "last-upload.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def collect_tree_candidates(mirror_dir: Path) -> list:
    """全目录扫描：镜像根下所有文件都必须是合法图标路径，否则中止。"""
    candidates = []
    for path in mirror_dir.rglob("*"):
        if path.is_file():
            rel = normalize_relative_path(str(path.relative_to(mirror_dir)))
            candidates.append({"rel": rel, "abs": path})
    return validate_candidates(sorted(candidates, key=lambda c: c["rel"]), mirror_dir)


def run_tree_sync(coscmd: str, mirror_dir: Path) -> int:
    """coscmd upload -rs：按 md5 增量同步整个镜像目录，不带 --delete，不删远端。"""
    return subprocess.run(
        [coscmd, "upload", "-rs", "-y", str(mirror_dir), COS_ICON_PREFIX],
    ).returncode


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="COS ui/icon 增量上传（只传不删，默认预览）")
    parser.add_argument("--yes", action="store_true", help="真正执行上传；缺省只做预览")
    parser.add_argument("--sync", action="store_true",
                        help="全目录 md5 增量同步（coscmd upload -rs，不带 --delete）")
    parser.add_argument("--files", nargs="+", metavar="REL_PATH",
                        help="显式相对路径列表，如 057000/057387_hd.png")
    parser.add_argument("--from-report", metavar="REPORT_JSON", default=None,
                        help="从某次 sync_kr_item_icons 报告取候选；缺省取最新报告")
    parser.add_argument("--since", metavar="YYYY-MM-DD",
                        help="按镜像目录文件 mtime 收集候选")
    parser.add_argument("--mirror", dest="mirrorDir", default=None,
                        help="覆盖镜像目录（默认读 kr-icon-sync-config.json 的 mirrorDir）")
    parser.add_argument("--bucket", default=None, help="覆盖 bucket 名（默认从镜像目录推导）")
    args = parser.parse_args()

    mirror_dir = Path(args.mirrorDir) if args.mirrorDir else load_mirror_dir()
    if not mirror_dir.is_dir():
        raise ValueError(f"镜像目录不存在: {mirror_dir}")
    bucket = args.bucket or derive_bucket(mirror_dir)

    if args.sync:
        candidates = collect_tree_candidates(mirror_dir)
        total_bytes = sum(item["abs"].stat().st_size for item in candidates)
        print(f"bucket={bucket} prefix={COS_ICON_PREFIX} tree={len(candidates)} files bytes={total_bytes}")
        print("全目录守卫检查通过（所有文件均为合法图标路径）")
        if not args.yes:
            print("预览模式：加 --yes 执行 `coscmd upload -rs`（md5 增量、不删远端）。")
            return 0
        coscmd = find_coscmd()
        rc = run_tree_sync(coscmd, mirror_dir)
        state_path = write_state({
            "uploadedAt": now_iso(),
            "bucket": bucket,
            "prefix": COS_ICON_PREFIX,
            "mode": "tree-sync",
            "rc": rc,
        })
        print(f"state={state_path}")
        if rc:
            print(f"coscmd sync 返回 {rc}，请检查输出后重跑。")
            return rc
        print("上传完成。覆盖过的对象若 CDN 仍显示旧图，需刷新对应 URL。")
        return 0

    candidates = validate_candidates(collect_candidates(mirror_dir, args), mirror_dir)
    total_bytes = sum(item["abs"].stat().st_size for item in candidates)
    print(f"bucket={bucket} prefix={COS_ICON_PREFIX} candidates={len(candidates)} bytes={total_bytes}")
    for item in candidates[:PREVIEW_LIMIT]:
        print(f"  {item['rel']} {item['abs'].stat().st_size}B")
    if len(candidates) > PREVIEW_LIMIT:
        print(f"  ... 其余 {len(candidates) - PREVIEW_LIMIT} 个")

    if not candidates:
        print("没有候选文件。")
        return 0
    if not args.yes:
        print("预览模式：加 --yes 执行上传。覆盖已有对象后 CDN 旧缓存需手动刷新 URL。")
        return 0

    coscmd = find_coscmd()
    failures = upload_all(coscmd, candidates, mirror_dir)
    state_path = write_state({
        "uploadedAt": now_iso(),
        "bucket": bucket,
        "prefix": COS_ICON_PREFIX,
        "count": len(candidates) - len(failures),
        "files": [item["rel"] for item in candidates if item["rel"] not in {f["rel"] for f in failures}],
        "failures": failures,
    })
    print(f"state={state_path}")
    if failures:
        print(f"失败 {len(failures)} 个，可重跑本命令重试。")
        return 1
    print("上传完成。若本次包含覆盖（heal 占位修复），请到 CDN 控制台刷新对应 URL。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
