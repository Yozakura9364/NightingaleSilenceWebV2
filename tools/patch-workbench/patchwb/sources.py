"""把四种现成的数据来源统一成“表”：本机客户端、Workbench 归档、本工具留底、CSV 批次或快照。"""
from __future__ import annotations

import csv
import ctypes
import hashlib
import importlib.util
import io
import json
import struct
import sys
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

from .excel import BASIC_TYPES, LANGUAGES, Header, plain
from .util import Incomparable, WorkbenchError, need, read_json, retry, sha256_file

csv.field_size_limit(1 << 26)


def load_module(path, name):
    """按绝对路径导入别的项目里的现成脚本，不改它的搜索路径，也不留缓存。"""
    path = Path(path)
    need(path.is_file(), f'找不到要复用的脚本：{path}')
    spec = importlib.util.spec_from_file_location(name, path)
    module = sys.modules[name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Table:
    """rows 的键：普通表是整数行号，子行表是“行.子行”。值是整行元组。"""

    def __init__(self, sheet, names, types, rows, strings):
        self.sheet, self.names, self.types, self.rows, self.strings = sheet, names, types, rows, strings

    def column(self, name):
        if self.names is None:
            raise Incomparable(f'{self.sheet} 的列结构和表头参照不一致，先更新 Workbench 快照')
        if self.names.count(name) != 1:
            raise Incomparable(f'{self.sheet} 没有唯一的列 {name}')
        return self.names.index(name)

    def label(self, index):
        return (self.names[index] if self.names else '') or f'第{index}列'


class Dataset:
    family = ''

    def __init__(self, spec, label):
        self.spec, self.label, self.build, self.build_basis = spec, label, spec.get('build'), '配置声明'
        self.notes = []

    def parts(self):
        """{表名小写: {分片: sha256}}。只要分片摘要相同，就不用解析内容。"""
        raise NotImplementedError

    def table(self, sheet, parts=None):
        raise NotImplementedError

    def structure(self, sheet):
        raise NotImplementedError

    def aligned(self, other, sheet):
        """两版的这张表能不能按列位置直接比较。"""
        return self.structure(sheet) == other.structure(sheet)

    def has(self, sheet):
        return sheet.lower() in self.parts()

    def fingerprint(self):
        text = json.dumps(self.parts(), sort_keys=True)
        return hashlib.sha256(text.encode()).hexdigest()

    def recheck(self):
        """收尾时确认数据源在运行期间没被更新。"""

    def exists(self, path):
        """客户端里有没有这个文件。只有客户端来源答得出来。"""
        return None


class HeaderNames:
    """用现成 CSV 的表头给 EXD 列起名，逐列核对基础类型，对不上就不用。"""

    def __init__(self, folders):
        self.files = {}
        for folder in folders:
            for file in Path(folder).glob('*.csv'):
                self.files.setdefault(file.stem.lower(), file)

    @lru_cache(maxsize=None)
    def read(self, sheet):
        file = self.files.get(sheet.lower())
        if not file:
            return None
        with file.open(encoding='utf-8-sig', newline='') as handle:
            reader = csv.reader(handle)
            next(reader)
            return next(reader)[1:], next(reader)[1:]

    def match(self, sheet, types):
        found = self.read(sheet)
        if not found or len(found[0]) != len(types):
            return None
        for named, actual in zip(found[1], types):
            basic = named in BASIC_TYPES or named.startswith('bit&')
            if basic and named != actual:
                return None
        return found[0]


class ExdDataset(Dataset):
    family = 'exd'

    def __init__(self, spec, label, names):
        super().__init__(spec, label)
        self.names, self.language = names, spec.get('language', 'chs')
        self._parts = None

    def read(self, path):
        raise NotImplementedError

    def contains(self, path):
        raise NotImplementedError

    def sheets(self):
        lines = self.read('exd/root.exl').decode('utf-8').splitlines()[1:]
        return [line.split(',')[0] for line in lines if line.strip()]

    @lru_cache(maxsize=512)
    def header(self, sheet):
        return Header(self.read(f'exd/{sheet}.exh'.lower()))

    def _pages(self, sheet, header):
        if '' in header.languages:
            suffix = ''
        elif self.language in header.languages:
            suffix = '_' + self.language
        else:
            return {}
        paths = (f'exd/{sheet}_{page}{suffix}.exd'.lower() for page in header.pages)
        return [path for path in paths if self.contains(path)]

    def parts(self):
        if self._parts is None:
            result = {}
            for sheet in self.sheets():
                name = f'exd/{sheet}.exh'.lower()
                blob = self.read(name)
                entry = {name: hashlib.sha256(blob).hexdigest()}
                for path in self._pages(sheet, Header(blob)):
                    entry[path] = hashlib.sha256(self.read(path)).hexdigest()
                result[sheet.lower()] = entry
            self._parts = result
        return self._parts

    def structure(self, sheet):
        return self.header(sheet.lower()).signature

    def table(self, sheet, parts=None):
        header = self.header(sheet.lower())
        rows = {}
        for path in self.parts()[sheet.lower()]:
            if path.endswith('.exd') and (parts is None or path in parts):
                rows.update(header.rows(self.read(path)))
        return Table(sheet, self.names.match(sheet, header.types), header.types, rows, header.strings)


def read_standard(handle, start):
    """读出 dat 里的一个普通文件。

    索引解析复用 ffxiv_sqpack.py，但它的 read_file_bytes 遇到未压缩块（长度标记 32000）会
    照读 32000 字节，把后面别的数据也带出来，会造成假差异。这里按块头里的真实长度读，并核对总长。
    """
    handle.seek(start)
    size, kind, length, _, _, count = struct.unpack('<6I', handle.read(24))
    need(kind == 2, f'不是普通文件，类型 {kind}')
    blocks = handle.read(8 * count)
    out = bytearray()
    for i in range(count):
        offset, = struct.unpack_from('<I', blocks, 8 * i)
        handle.seek(start + size + offset)
        _, _, packed, raw = struct.unpack('<4I', handle.read(16))
        out += handle.read(raw) if packed == 32000 else zlib.decompress(handle.read(packed), -15)
    need(len(out) == length, f'解出 {len(out)} 字节，应为 {length}')
    return bytes(out)


class ClientDataset(ExdDataset):
    """本机客户端，只读。"""

    CATEGORY = {'exd': 0x0A, 'cut': 0x03, 'sound': 0x07}

    def __init__(self, spec, label, names, reader):
        super().__init__(spec, label, names)
        self.root = Path(spec['path'])
        self.pack = load_module(reader, 'patchwb_sqpack').SqPack(self.root / 'sqpack')
        self.build, self.build_basis = self._version(), 'ffxivgame.ver'
        self.handles, self.index = {}, {}
        self.marks = self._marks()

    def _version(self):
        return (self.root / 'ffxivgame.ver').read_text(encoding='ascii').strip()

    def _marks(self):
        folder = self.root / 'sqpack' / 'ffxiv'
        return [[p.name, p.stat().st_size, p.stat().st_mtime_ns] for p in sorted(folder.glob('0a0000.*'))]

    def recheck(self):
        need(self._version() == self.build and self._marks() == self.marks, '运行期间客户端被更新了，请重跑')

    def _entries(self, expansion, category):
        key = expansion, category
        if key not in self.index:
            rows = self.pack.iter_index_entries(expansion, category)
            self.index[key] = {entry.hash64: entry for entry in rows}
        return self.index[key]

    def _find(self, path):
        folder, name = path.lower().rsplit('/', 1)
        parts = folder.split('/')
        expansion = int(parts[1][2:]) if len(parts) > 1 and parts[1][:2] == 'ex' and parts[1][2:].isdigit() else 0
        crc = [zlib.crc32(text.encode()) ^ 0xFFFFFFFF for text in (folder, name)]
        return self._entries(expansion, self.CATEGORY[parts[0]]).get(crc[0] << 32 | crc[1])

    def contains(self, path):
        return self._find(path) is not None

    def exists(self, path):
        return self.contains(path)

    def read(self, path):
        entry = self._find(path)
        need(entry, f'客户端里没有 {path}')
        file = self.pack._dat_path(entry.ex, entry.category, entry.dat)
        if file not in self.handles:
            self.handles[file] = retry(lambda: file.open('rb'))
        return read_standard(self.handles[file], entry.offset)


class ArchiveDataset(ExdDataset):
    """Workbench 桌面版的 .xivsnap：末尾是目录，内容按 zstd 分块。"""

    def __init__(self, spec, label, names, zstd):
        super().__init__(spec, label, names)
        self.zstd = self._library(zstd)
        self.file = Path(spec['path']).open('rb')
        self.file.seek(-24, 2)
        offset, length, magic = struct.unpack('<QQ8s', self.file.read(24))
        need(magic == b'XIVSNAP1', f'不是 xivsnap 归档：{spec["path"]}')
        self.file.seek(offset)
        raw = self._inflate(self.file.read(length))
        size, = struct.unpack_from('<I', raw)
        meta, at = json.loads(raw[4:4 + size]), 4 + size
        count, = struct.unpack_from('<I', raw, at)
        self.blocks = [struct.unpack_from('<QII', raw, at + 4 + 16 * i) for i in range(count)]
        at += 4 + 16 * count
        count, = struct.unpack_from('<I', raw, at)
        at, self.entries = at + 4, {}
        for _ in range(count):
            size, = struct.unpack_from('<H', raw, at)
            path = raw[at + 2:at + 2 + size].decode()
            self.entries[path.lower()] = struct.unpack_from('<III', raw, at + 2 + size)
            at += 14 + size
        self.cache = {}
        version = str(meta.get('gameVersion') or '')
        if version[:2] == '20':
            self.build, self.build_basis = version, '归档元数据'

    @staticmethod
    def _library(path):
        need(path and Path(path).is_file(), '配置里的 zstd 动态库不存在，无法读取 xivsnap')
        library = ctypes.CDLL(str(path))
        library.ZSTD_getFrameContentSize.restype = ctypes.c_ulonglong
        library.ZSTD_getFrameContentSize.argtypes = [ctypes.c_char_p, ctypes.c_size_t]
        library.ZSTD_decompress.restype = ctypes.c_size_t
        library.ZSTD_decompress.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t]
        library.ZSTD_isError.argtypes = [ctypes.c_size_t]
        return library

    def _inflate(self, blob, size=None):
        if size is None:
            size = self.zstd.ZSTD_getFrameContentSize(blob, len(blob))
            size = size if size < 1 << 31 else 1 << 26
        buffer = ctypes.create_string_buffer(size)
        length = self.zstd.ZSTD_decompress(buffer, size, blob, len(blob))
        need(not self.zstd.ZSTD_isError(length), 'xivsnap 解压失败，归档可能损坏')
        return buffer.raw[:length]

    def contains(self, path):
        return path in self.entries

    def read(self, path):
        need(path in self.entries, f'归档里没有 {path}')
        number, offset, size = self.entries[path]
        if number not in self.cache:
            if len(self.cache) >= 32:
                self.cache.pop(next(iter(self.cache)))
            at, packed, raw = self.blocks[number]
            self.file.seek(at)
            self.cache[number] = self._inflate(self.file.read(packed), raw)
        return self.cache[number][offset:offset + size]


class BaselineDataset(ExdDataset):
    """本工具的留底：一个 zip，内含一版客户端的全部 EXD。"""

    def __init__(self, spec, label, names):
        super().__init__(spec, label, names)
        self.zip = zipfile.ZipFile(spec['path'])
        self.paths = set(self.zip.namelist())
        meta = json.loads(self.zip.read('meta.json'))
        self.build, self.build_basis = meta['build'], '留底元数据'
        self.expected = meta['fingerprint']

    def contains(self, path):
        return path in self.paths

    def read(self, path):
        need(path in self.paths, f'留底里没有 {path}')
        return self.zip.read(path)

    def parts(self):
        first = self._parts is None
        result = super().parts()
        if first:
            need(self.fingerprint() == self.expected, '留底内容和记录的摘要不一致，文件可能损坏')
        return result


def packed(value):
    """不同导出把模型写成“8, 43, 0, 0”或一个大整数，统一成大整数。"""
    if ',' not in value:
        return value
    return str(sum((int(part) & 0xFFFF) << 16 * i for i, part in enumerate(value.split(','))))


class CsvDataset(Dataset):
    """冻结批次或 Workbench CSV 快照。按清单逐个核对 sha256，对不上就停。"""
    family = 'csv'

    def __init__(self, spec, label):
        super().__init__(spec, label)
        self.root, self.language = Path(spec['path']), spec.get('language', 'chs')
        self.files = {}
        folders = [self.root / 'csv' / self.language]
        if self.language == 'chs':
            folders.append(self.root / 'script' / 'cn')
        for folder in folders:
            for file in folder.rglob('*.csv'):
                self.files[file.relative_to(folder).with_suffix('').as_posix().lower()] = file
        need(self.files, f'目录里没有 {self.language} 表：{self.root}')
        self.expected = {}
        frozen, snapshot = self.root / 'manifest.json', self.root / 'csv-manifest.json'
        if snapshot.is_file():
            locale = next(x for x in read_json(snapshot)['locales'] if x['locale'] == self.language)
            self.build, self.build_basis = locale['gameVersion'], '快照清单'
            self.expected = {x['sheet'].lower(): x['sha256'] for x in locale['sheets']}
        elif frozen.is_file():
            rows = [x for x in read_json(frozen).get('sources', []) if x['locale'] == self.language]
            builds = {x.get('game_version') for x in rows if x.get('game_version')}
            if len(builds) == 1:
                self.build, self.build_basis = builds.pop(), '批次清单'
            self.expected = {x['sheet'].lower(): x['sha256'] for x in rows}
            foreign = [x['sheet'] for x in rows if x.get('repository') != 'local']
            if builds and foreign:
                self.notes.append(f'{len(foreign)} 张表不是本机导出，构建号对它们不适用：{"、".join(sorted(foreign)[:6])}')
        self._parts = None

    def parts(self):
        if self._parts is None:
            with ThreadPoolExecutor(8) as pool:
                hashes = list(pool.map(sha256_file, self.files.values()))
            result = {name: {name: value} for name, value in zip(self.files, hashes)}
            wrong = [name for name, value in self.expected.items() if result.get(name, {}).get(name) != value]
            need(not wrong, f'{self.label} 有 {len(wrong)} 张表和清单摘要不一致，例如 {wrong[:3]}')
            self._parts = result
        return self._parts

    def structure(self, sheet):
        with self.files[sheet.lower()].open(encoding='utf-8-sig', newline='') as handle:
            reader = csv.reader(handle)
            next(reader)
            return tuple(next(reader)), tuple(next(reader))

    def aligned(self, other, sheet):
        """类型一致、只有个别列改名，仍算同一布局。"""
        (names, types), (names2, types2) = self.structure(sheet), other.structure(sheet)
        renamed = sum(a != b for a, b in zip(names, names2))
        return types == types2 and renamed <= max(1, len(names) // 10)

    def table(self, sheet, parts=None):
        text = self.files[sheet.lower()].read_text(encoding='utf-8-sig')
        reader = csv.reader(io.StringIO(text, newline=''))
        next(reader)
        names, types = next(reader)[1:], next(reader)[1:]
        models = [i for i, name in enumerate(names, 1) if name.startswith('Model{')]
        rows = {}
        for row in reader:
            if row:
                need(len(row) == len(names) + 1, f'{sheet} 第 {reader.line_num} 行列数不对')
                for i in models:
                    row[i] = packed(row[i])
                rows[int(row[0]) if row[0].isdigit() else row[0]] = tuple(row[1:])
        return Table(sheet, names, types, rows, [i for i, kind in enumerate(types) if kind == 'str'])


def open_dataset(config, name):
    known = config['datasets']
    spec = known.get(name)
    if spec is None:
        path = Path(name)
        need(path.exists(), f'没有叫“{name}”的数据集，可用：{"、".join(known)}')
        spec = dict(path=str(path))
    kind = spec.get('kind') or detect(spec['path'])
    if kind == 'csv':
        return CsvDataset(spec, name)
    names = HeaderNames(config['headerSources'])
    if kind == 'client':
        return ClientDataset(spec, name, names, config['sqpackReader'])
    if kind == 'xivsnap':
        return ArchiveDataset(spec, name, names, config.get('zstd'))
    if kind == 'baseline':
        return BaselineDataset(spec, name, names)
    raise WorkbenchError(f'不认识的数据来源类型：{kind}')


def detect(path):
    path = Path(path)
    if path.suffix == '.xivsnap':
        return 'xivsnap'
    if path.suffix == '.zip':
        return 'baseline'
    if (path / 'ffxivgame.ver').is_file():
        return 'client'
    if (path / 'csv').is_dir():
        return 'csv'
    raise WorkbenchError(f'看不出这是哪种数据：{path}')


def write_baseline(dataset, writer, relative):
    """把当前客户端的 EXD 存成留底，下次更新时当旧版用。"""
    need(isinstance(dataset, ExdDataset), '只有客户端或归档能留底')
    parts = dataset.parts()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        meta = dict(build=dataset.build, language=dataset.language, fingerprint=dataset.fingerprint())
        archive.writestr('meta.json', json.dumps(meta, ensure_ascii=False))
        archive.writestr('exd/root.exl', dataset.read('exd/root.exl'))
        for entry in parts.values():
            for path in entry:
                archive.writestr(path, dataset.read(path))
    dataset.recheck()
    return writer.bytes(relative, buffer.getvalue())


__all__ = ['open_dataset', 'write_baseline', 'load_module', 'plain', 'LANGUAGES', 'Table', 'Dataset', 'ExdDataset']
