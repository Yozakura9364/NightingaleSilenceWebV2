"""本机脚本入口。程序结束时将峰值写入标准错误流。"""
import ctypes
from ctypes import wintypes
from pathlib import Path
import runpy
import sys
import time


class ProcessMemory(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("faults", wintypes.DWORD),
        ("peak_working", ctypes.c_size_t),
        ("working", ctypes.c_size_t),
        ("peak_paged", ctypes.c_size_t),
        ("paged", ctypes.c_size_t),
        ("peak_nonpaged", ctypes.c_size_t),
        ("nonpaged", ctypes.c_size_t),
        ("commit", ctypes.c_size_t),
        ("peak_commit", ctypes.c_size_t),
        ("private", ctypes.c_size_t),
    ]


def peaks():
    current = ctypes.WinDLL("kernel32").GetCurrentProcess
    current.argtypes = []
    current.restype = wintypes.HANDLE
    query = ctypes.WinDLL("psapi", use_last_error=True).GetProcessMemoryInfo
    query.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessMemory), wintypes.DWORD]
    query.restype = wintypes.BOOL
    info = ProcessMemory(ctypes.sizeof(ProcessMemory))
    if not query(current(), ctypes.byref(info), info.cb):
        raise ctypes.WinError(ctypes.get_last_error())
    return info.peak_commit / 2**20, info.peak_working / 2**20


def main():
    script = Path(__file__).with_name("batch.py")
    sys.argv[0] = str(script)
    start = time.perf_counter()
    try:
        runpy.run_path(str(script), run_name="__main__")
    finally:
        sys.stdout.flush()
        if sys.platform == "win32":
            try:
                commit, working = peaks()
                print(f"峰值提交量 {commit:,.1f} MiB  |  峰值工作集 {working:,.1f} MiB  "
                      f"|  用时 {time.perf_counter() - start:.2f} 秒", file=sys.stderr)
            except OSError as error:
                print(f"无法读取进程内存计数器 {error}", file=sys.stderr)


if __name__ == "__main__":
    main()
