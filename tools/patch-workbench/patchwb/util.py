"""哈希、原子写、重试和运行锁。"""
from __future__ import annotations

import atexit
import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
import time
import uuid
from contextlib import closing, contextmanager
from pathlib import Path


class WorkbenchError(Exception):
    """用户能处理的错误，命令行只显示这句话。"""


class Incomparable(WorkbenchError):
    """两版数据缺表、来源格式不同或列结构变了，不能给出差分结论。"""


def need(condition, message):
    if not condition:
        raise WorkbenchError(message)


def sha256_file(path):
    with Path(path).open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def digest(value):
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), default=str)
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def stat_mark(path):
    """大文件和图片目录用大小加修改时间判断变化，不整份读取。"""
    path = Path(path)
    if not path.exists():
        return None
    info = path.stat()
    return [info.st_size if path.is_file() else 0, info.st_mtime_ns]


class Writer:
    """唯一的写入口。越出运行目录直接报错，写到一半中断也不会留下坏文件。"""

    def __init__(self, root):
        self.root = Path(root).resolve()

    def path(self, relative):
        target = (self.root / relative).resolve()
        need(target.is_relative_to(self.root), f'拒绝写到运行目录之外：{target}')
        return target

    def bytes(self, relative, data):
        target = self.path(relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(f'.{target.name}.{uuid.uuid4().hex}.tmp')
        try:
            temporary.write_bytes(data)
            retry(lambda: os.replace(temporary, target))
        finally:
            temporary.unlink(missing_ok=True)
        return target

    def text(self, relative, value, encoding='utf-8'):
        return self.bytes(relative, value.encode(encoding))

    def json(self, relative, value):
        return self.text(relative, json.dumps(value, ensure_ascii=False, indent=1) + '\n')


TRANSIENT = (PermissionError, TimeoutError, BlockingIOError, ConnectionError)


def is_transient(error):
    """文件被占用、数据库忙这类错误值得重试；数据本身不对就不重试。"""
    if isinstance(error, sqlite3.OperationalError):
        return any(word in str(error).lower() for word in ('locked', 'busy', 'disk i/o'))
    if isinstance(error, TRANSIENT):
        return True
    # WinError 32/33：文件被其他程序占用；55/64/121：网络盘或移动盘短暂不可用。
    return isinstance(error, OSError) and getattr(error, 'winerror', None) in (32, 33, 55, 64, 121)


def retry(action, attempts=3, delay=0.4, on_retry=None, sleep=time.sleep):
    for number in range(1, attempts + 1):
        try:
            return action()
        except Exception as error:
            if number == attempts or not is_transient(error):
                raise
            if on_retry:
                on_retry(number, error)
            sleep(delay * 2 ** (number - 1))


@contextmanager
def run_lock(path):
    """系统级文件锁。进程退出或崩溃时系统会自动释放，不会留下死锁。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = path.open('a+b')
    try:
        handle.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise WorkbenchError('工作台正在另一个窗口运行，等它结束再试') from None
        yield
    finally:
        handle.close()


_copies = {}


def _private_copy(path):
    """WAL 库即使只读打开，也会改写旁边的 -shm。先复制到系统临时目录再查，退出时删除，不碰原来的文件。"""
    wal = Path(f'{path}-wal')
    marks = [stat_mark(path), stat_mark(wal)]
    known = _copies.get(path)
    if known and known[0] == marks:
        return known[1]
    if not _copies:
        _copies[None] = None, tempfile.TemporaryDirectory(prefix='patchwb-')
        atexit.register(_copies[None][1].cleanup)
    target = Path(_copies[None][1].name) / f'{len(_copies)}.sqlite'
    shutil.copyfile(path, target)
    if marks[1]:
        shutil.copyfile(wal, f'{target}-wal')
    if [stat_mark(path), stat_mark(wal)] != marks:
        raise BlockingIOError(f'{path.name} 正在写入，稍后再读')
    _copies[path] = marks, target
    return target


def query(path, sql, args=()):
    """只读查询 SQLite。普通库只加共享锁，WAL 库查私有副本。"""
    path = Path(path).resolve()

    def action():
        with path.open('rb') as handle:
            source = _private_copy(path) if handle.read(19)[18:] == b'\2' else path
        with closing(sqlite3.connect(source.as_uri() + '?mode=ro', uri=True, timeout=10)) as db:
            return db.execute(sql, args).fetchall()
    return retry(action)
