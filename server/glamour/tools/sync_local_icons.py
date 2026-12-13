"""本地解包 ui/icon 管线自动化：SaintCoinach uiHD -> COS 镜像 -> COS。

流程（对应人工步骤）：
  1. （人工）FF14 版本更新后先更新客户端。
  2. 在 CMD2 目录运行 SaintCoinach.Cmd.exe <游戏目录>，更新提示答 n，再输入 uiHD，
     等待导出完毕，产出 <CMD2>/<版本时间戳>/ui/icon（全部 *_hr1.png）。
     本脚本用 CREATE_NEW_CONSOLE + WriteConsoleInput(CONIN$) 注入按键驱动 REPL：
     SaintCoinach 的更新提示走 stdin/ReadLine（管道可喂），但 REPL 命令循环只读
     控制台输入缓冲区，管道 stdin 注入无效——必须往控制台注入真实按键事件。
  3. 把该目录的 ui/icon 覆盖同步到 COS 镜像目录（robocopy /E，只增改不删除）。
  4. 跑 sync_kr_item_icons.py 按 Item.csv 求差补 _hd 层（韩服指南图床 -> icon-kr
     基线 + 镜像），随后 --heal-placeholders 扫描修掉历史版本占位图（需 Pillow）。
  5. 调 upload_cos_icons.py 把本次改动上传 COS（默认只预览，--yes 才传）。

完成判定：监控产出目录 ui/icon 的 png 文件数，连续若干轮不再增长即视为导出完毕
（stdout 在独立控制台窗口里，脚本读不到，不靠 "images processed" 文本）。

机器路径不进仓库：从已忽略的 server/glamour/.runtime/local-icon-sync-config.json 读取：
  {
    "cmdDir": "<unpacker-directory>",
    "gameDir": "<client-directory>",
    "mirrorDir": "<mirror-root>/example-1000000000/ui/icon"
  }

用法：
  python server/glamour/tools/sync_local_icons.py --check          # 干跑：只列会做什么
  python server/glamour/tools/sync_local_icons.py                  # 解包 + 覆盖镜像 + 上传预览
  python server/glamour/tools/sync_local_icons.py --yes            # 解包 + 覆盖镜像 + 真正上传
  python server/glamour/tools/sync_local_icons.py --skip-extract   # 复用最新解包目录
  python server/glamour/tools/sync_local_icons.py --extract-dir <path>  # 指定已解包目录
"""

import argparse
import ctypes
import json
import os
import re
import subprocess
import sys
import time
from ctypes import wintypes
from datetime import datetime, timezone
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
GLAMOUR_DIR = TOOLS_DIR.parent
RUNTIME_DIR = GLAMOUR_DIR / ".runtime"
CONFIG_PATH = RUNTIME_DIR / "local-icon-sync-config.json"

VERSION_DIR_RE = re.compile(r"^\d{4}\.\d{2}\.\d{2}\.\d{4}\.\d{4}$")

EXTRACT_TIMEOUT_SECONDS = 4 * 3600
EXTRACT_STARTUP_SECONDS = 60
EXTRACT_NO_PROGRESS_SECONDS = 600
EXTRACT_STABLE_POLLS = 4
EXTRACT_POLL_SECONDS = 20
EXIT_GRACE_SECONDS = 15

_KEY_EVENT = 0x0001
_STD_INPUT_HANDLE = -10
_GENERIC_RW = 0xC0000000
_SHARE_RW = 0x00000003
_OPEN_EXISTING = 3


class _KEY_EVENT_RECORD(ctypes.Structure):
    _fields_ = [
        ("bKeyDown", wintypes.BOOL),
        ("wRepeatCount", wintypes.WORD),
        ("wVirtualKeyCode", wintypes.WORD),
        ("wVirtualScanCode", wintypes.WORD),
        ("uChar", wintypes.WCHAR),
        ("dwControlKeyState", wintypes.DWORD),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [("KeyEvent", _KEY_EVENT_RECORD)]


class _INPUT_RECORD(ctypes.Structure):
    _fields_ = [("EventType", wintypes.WORD), ("Event", _INPUT_UNION)]


def send_console_text(pid: int, text: str) -> bool:
    """往目标进程的控制台输入缓冲区注入按键事件（跨进程模拟键入）。

    SaintCoinach 的 REPL 只读控制台输入，不读重定向 stdin，因此必须用
    AttachConsole + CONIN$ + WriteConsoleInputW。按键在缓冲区里按序排队，
    可以提前一次性写入，目标读到哪算哪。
    """
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.FreeConsole()
    if not k32.AttachConsole(pid):
        return False
    try:
        handle = k32.CreateFileW(
            "CONIN$", _GENERIC_RW, _SHARE_RW, None, _OPEN_EXISTING, 0, None
        )
        if not handle or handle == -1:
            return False
        records = (_INPUT_RECORD * (len(text) * 2))()
        index = 0
        for char in text:
            for down in (1, 0):
                record = _INPUT_RECORD()
                record.EventType = _KEY_EVENT
                record.Event.KeyEvent.bKeyDown = down
                record.Event.KeyEvent.wRepeatCount = 1
                record.Event.KeyEvent.wVirtualKeyCode = (
                    0x0D if char == "\n" else ord(char.upper())
                )
                record.Event.KeyEvent.uChar = "\r" if char == "\n" else char
                records[index] = record
                index += 1
        written = wintypes.DWORD()
        ok = k32.WriteConsoleInputW(handle, records, len(records), ctypes.byref(written))
        return bool(ok) and written.value == len(records)
    finally:
        k32.FreeConsole()


def count_recent_files(root: Path, since_ts: float) -> int:
    count = 0
    if not root.is_dir():
        return 0
    for dirpath, _dirs, files in os.walk(root):
        for name in files:
            if name.endswith(".png"):
                try:
                    if os.path.getmtime(os.path.join(dirpath, name)) >= since_ts:
                        count += 1
                except OSError:
                    pass
    return count


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def load_config(overrides: dict, config_path=None) -> dict:
    config = {}
    path = Path(config_path) if config_path else CONFIG_PATH
    if path.is_file():
        config = json.loads(path.read_text(encoding="utf-8"))
    config.update({key: value for key, value in overrides.items() if value is not None})
    for required in ("cmdDir", "gameDir", "mirrorDir"):
        if not config.get(required):
            raise ValueError(f"缺少配置项 {required}：请在 {CONFIG_PATH} 或 CLI 参数中提供")
    return config


def list_version_dirs(cmd_dir: Path) -> list:
    if not cmd_dir.is_dir():
        return []
    return [
        path for path in cmd_dir.iterdir()
        if path.is_dir() and VERSION_DIR_RE.match(path.name)
    ]


def newest_version_dir(cmd_dir: Path) -> Path:
    dirs = list_version_dirs(cmd_dir)
    if not dirs:
        raise ValueError(f"{cmd_dir} 下没有版本时间戳目录")
    return max(dirs, key=lambda path: path.name)


def run_saintcoinach(cmd_dir: Path, game_dir: str) -> Path:
    """驱动交互式 SaintCoinach.Cmd：更新提示答 n -> uiHD -> 导出完成后退出。

    机制：CREATE_NEW_CONSOLE 起隐藏控制台窗口（SW_HIDE），AttachConsole +
    WriteConsoleInputW 注入 "n\\nuiHD\\n" 按键（控制台输入缓冲区按序排队消费）。
    读不到它的 stdout，完成判定靠产出目录 ui/icon 下"运行开始后修改"的 png 数
    连续 EXTRACT_STABLE_POLLS 轮不再增长。返回本次产出的版本目录。
    """
    exe = cmd_dir / "SaintCoinach.Cmd.exe"
    if not exe.is_file():
        raise ValueError(f"找不到 {exe}")

    startup_info = subprocess.STARTUPINFO()
    startup_info.dwFlags = subprocess.STARTF_USESHOWWINDOW
    startup_info.wShowWindow = 0  # SW_HIDE，控制台存在但窗口不显示
    proc = subprocess.Popen(
        [str(exe), game_dir],
        cwd=str(cmd_dir),
        creationflags=subprocess.CREATE_NEW_CONSOLE,
        startupinfo=startup_info,
    )
    print(f"SaintCoinach 已启动 pid={proc.pid}（隐藏控制台）")

    # 等控制台建好再注入；按键排队，先答 n 跳过更新，再由 REPL 消费 uiHD
    injected = False
    for _ in range(30):
        if send_console_text(proc.pid, "n\nuiHD\n"):
            injected = True
            break
        time.sleep(2)
    if not injected:
        proc.kill()
        raise RuntimeError("AttachConsole/WriteConsoleInput 失败，无法向 SaintCoinach 注入按键")

    started_ts = time.time()
    deadline = started_ts + EXTRACT_TIMEOUT_SECONDS
    stable_rounds = 0
    last_count = -1
    extract_dir = None

    while time.time() < deadline:
        if proc.poll() is not None:
            raise RuntimeError("SaintCoinach 提前退出")
        time.sleep(EXTRACT_POLL_SECONDS)
        dirs = list_version_dirs(cmd_dir)
        if dirs:
            extract_dir = max(dirs, key=lambda p: p.stat().st_mtime)
            recent = count_recent_files(extract_dir / "ui" / "icon", started_ts)
            if recent > 1000:
                if recent == last_count:
                    stable_rounds += 1
                    if stable_rounds >= EXTRACT_STABLE_POLLS:
                        break
                else:
                    stable_rounds = 0
                last_count = recent
                print(f"导出进行中: {recent} 个新文件", flush=True)
            elif last_count <= 0 and time.time() - started_ts > EXTRACT_NO_PROGRESS_SECONDS:
                proc.kill()
                raise RuntimeError(
                    "uiHD 注入后长时间没有产出，可能按键未被 REPL 消费；"
                    "请检查弹出的 SaintCoinach 窗口或手动执行后改用 --skip-extract"
                )
    else:
        proc.kill()
        raise RuntimeError("导出超时：产出文件数长时间未达到稳定状态")

    if extract_dir is None:
        proc.kill()
        raise RuntimeError("未发现版本时间戳目录")

    print(f"uiHD 导出完成（判定：文件数稳定），解包目录: {extract_dir}")
    send_console_text(proc.pid, "exit\n")
    try:
        proc.wait(timeout=EXIT_GRACE_SECONDS)
    except subprocess.TimeoutExpired:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()

    return extract_dir


def copy_to_mirror(extract_dir: Path, mirror_dir: Path) -> dict:
    """robocopy /E 覆盖同步 ui/icon -> 镜像；只增改，不删除。"""
    src = extract_dir / "ui" / "icon"
    if not src.is_dir():
        raise ValueError(f"解包目录缺少 ui/icon: {src}")
    mirror_dir.mkdir(parents=True, exist_ok=True)

    result = subprocess.run(
        ["robocopy", str(src), str(mirror_dir), "/E", "/NFL", "/NDL", "/NP", "/R:2", "/W:2"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    print(result.stdout)
    if result.returncode >= 8:
        raise RuntimeError(f"robocopy 失败，退出码 {result.returncode}")
    stats = {"robocopyExit": result.returncode}
    match = re.search(r"Files\s*:\s*(\d+)\s+(\d+)\s+(\d+)", result.stdout or "")
    if match:
        stats.update({"copied": int(match.group(2)), "skipped": int(match.group(3))})
    return stats


def run_kr_sync(extra_args: list) -> int:
    """调用 sync_kr_item_icons.py 更新 _hd 层（韩服指南图床 -> 基线 + 镜像）。"""
    tool = TOOLS_DIR / "sync_kr_item_icons.py"
    return subprocess.run([sys.executable, str(tool)] + extra_args).returncode


def run_upload(mirror_dir: Path, yes: bool) -> int:
    upload_tool = TOOLS_DIR / "upload_cos_icons.py"
    cmd = [sys.executable, str(upload_tool), "--mirror", str(mirror_dir), "--sync"]
    if yes:
        cmd.append("--yes")
    return subprocess.run(cmd).returncode


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="本地解包 ui/icon -> COS 镜像 -> COS 管线")
    parser.add_argument("--check", action="store_true", help="干跑：只打印将执行的步骤")
    parser.add_argument("--yes", action="store_true", help="上传步骤真正执行（缺省预览）")
    parser.add_argument("--skip-extract", action="store_true", help="跳过 SaintCoinach，复用最新版本目录")
    parser.add_argument("--extract-dir", default=None, help="显式指定已解包版本目录")
    parser.add_argument("--skip-kr", action="store_true", help="跳过韩服 _hd 层同步与占位修复")
    parser.add_argument("--no-heal", action="store_true", help="韩服同步后不扫描修复版本占位图")
    parser.add_argument("--skip-upload", action="store_true", help="只解包 + 同步镜像，不走上传")
    parser.add_argument("--cmd", dest="cmdDir", default=None)
    parser.add_argument("--game", dest="gameDir", default=None)
    parser.add_argument("--mirror", dest="mirrorDir", default=None)
    args = parser.parse_args()

    config = load_config({
        "cmdDir": args.cmdDir,
        "gameDir": args.gameDir,
        "mirrorDir": args.mirrorDir,
    })
    cmd_dir = Path(config["cmdDir"])
    mirror_dir = Path(config["mirrorDir"])

    if args.extract_dir:
        extract_dir = Path(args.extract_dir)
    elif args.skip_extract:
        extract_dir = newest_version_dir(cmd_dir)
    else:
        extract_dir = None

    print(f"cmdDir={cmd_dir}")
    print(f"mirrorDir={mirror_dir}")
    print(f"extractDir={extract_dir or '<待解包产出>'}")
    if args.check:
        print("干跑结束：实际执行时将依次 解包(uiHD) -> robocopy 覆盖镜像 -> 上传预览/执行。")
        return 0

    if extract_dir is None:
        extract_dir = run_saintcoinach(cmd_dir, config["gameDir"])

    stats = copy_to_mirror(extract_dir, mirror_dir)
    print(f"_hr1 镜像同步完成: {stats}")

    if not args.skip_kr:
        print("== 同步韩服 _hd 层 ==")
        kr_rc = run_kr_sync([])
        if kr_rc:
            print(f"WARN 韩服同步存在失败项（exit={kr_rc}），可重跑 sync:kr-item-icons 补齐")
        if not args.no_heal:
            print("== 扫描版本占位图并自愈 ==")
            heal_rc = run_kr_sync(["--heal-placeholders"])
            if heal_rc:
                print(f"WARN 占位自愈存在失败项（exit={heal_rc}），可重跑 --heal-placeholders")

    if args.skip_upload:
        print("已跳过上传步骤。")
        return 0

    return run_upload(mirror_dir, args.yes)


if __name__ == "__main__":
    raise SystemExit(main())
