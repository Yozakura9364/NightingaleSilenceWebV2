"""游戏 EXH/EXD 表解析，只用标准库。"""
from __future__ import annotations

import hashlib
import struct

from .util import need

LANGUAGES = {0: '', 1: 'ja', 2: 'en', 3: 'de', 4: 'fr', 5: 'chs', 6: 'cht', 7: 'ko'}
FORMATS = {0: 'I', 1: 'B', 2: 'b', 3: 'B', 4: 'h', 5: 'H', 6: 'i', 7: 'I', 9: 'f', 10: 'q', 11: 'Q'}
# 表头参照 CSV 里的基础类型名，用来核对列有没有错位。链接类型（Row、Stain 等）不参与核对。
# 现有导出把有符号和无符号的 64 位都写成 int64。
TYPE_NAMES = {0: 'str', 1: 'bool', 2: 'sbyte', 3: 'byte', 4: 'int16', 5: 'uint16',
              6: 'int32', 7: 'uint32', 9: 'single', 10: 'int64', 11: 'int64'}
BASIC_TYPES = set(TYPE_NAMES.values())


def type_name(code):
    return f'bit&{1 << (code - 0x19):02X}' if code >= 0x19 else TYPE_NAMES.get(code, str(code))


class Header:
    def __init__(self, blob):
        need(blob[:4] == b'EXHF', 'EXH 文件头不对')
        self.size, columns, pages, languages = struct.unpack_from('>4H', blob, 6)
        self.subrows = blob[0x11] == 2
        at = 0x20
        self.columns = [struct.unpack_from('>HH', blob, at + 4 * i) for i in range(columns)]
        at += 4 * columns
        self.pages = [struct.unpack_from('>II', blob, at + 8 * i)[0] for i in range(pages)]
        at += 8 * pages
        self.languages = [LANGUAGES.get(blob[at + 2 * i], '?') for i in range(languages)]
        self.signature = hashlib.sha256(repr((self.size, self.subrows, self.columns)).encode()).hexdigest()
        self.types = [type_name(code) for code, _ in self.columns]
        self.strings = [i for i, (code, _) in enumerate(self.columns) if code == 0]
        self._compile()

    def _compile(self):
        """把整行编译成一次 unpack。同一字节里的多个开关位共用一个字段。"""
        fields = {}
        for code, offset in self.columns:
            need(code in FORMATS or 0x19 <= code <= 0x20, f'未知列类型 {code}')
            fields.setdefault((offset, 'B' if code >= 0x19 else FORMATS[code]), None)
        ordered = sorted(fields)
        layout, end = '>', 0
        for position, (offset, kind) in enumerate(ordered):
            need(offset >= end, 'EXH 列偏移重叠')
            layout += f'{offset - end}x' * (offset > end) + kind
            end = offset + struct.calcsize('>' + kind)
            fields[offset, kind] = position
        self._struct = struct.Struct(layout)
        self._plan = []
        for code, offset in self.columns:
            if code >= 0x19:
                self._plan.append((fields[offset, 'B'], code - 0x19))
            else:
                self._plan.append((fields[offset, FORMATS[code]], -2 if code == 0 else -1))

    def _row(self, blob, at):
        raw = self._struct.unpack_from(blob, at)
        tail = at + self.size
        out = []
        for index, kind in self._plan:
            value = raw[index]
            if kind >= 0:
                value = value >> kind & 1
            elif kind == -2:
                start = tail + value
                value = blob[start:blob.index(b'\0', start)]
            out.append(value)
        return tuple(out)

    def rows(self, blob):
        need(blob[:4] == b'EXDF', 'EXD 文件头不对')
        length, = struct.unpack_from('>I', blob, 8)
        for i in range(length // 8):
            key, at = struct.unpack_from('>II', blob, 0x20 + 8 * i)
            _, count = struct.unpack_from('>IH', blob, at)
            if not self.subrows:
                yield key, self._row(blob, at + 6)
                continue
            for sub in range(count):
                start = at + 6 + sub * (self.size + 2)
                yield f'{key}.{struct.unpack_from(">H", blob, start)[0]}', self._row(blob, start + 2)


def _length(raw, at):
    first = raw[at]
    if first < 0xF0:
        return first - 1, at + 1
    value, at = 0, at + 1
    for bit in (8, 4, 2, 1):
        value <<= 8
        if first + 1 & bit:
            value |= raw[at]
            at += 1
    return value, at


def plain(value):
    """去掉游戏控制符，得到可读文本。换行保留，其余控制符写成 {编号}，这样只改控制符时也看得出来。"""
    if not isinstance(value, bytes):
        return value
    out, at = bytearray(), 0
    while at < len(value):
        if value[at] != 2:
            out.append(value[at])
            at += 1
            continue
        try:
            kind = value[at + 1]
            size, body = _length(value, at + 2)
            end = body + size
            if size < 0 or end >= len(value) or value[end] != 3:
                raise IndexError
        except IndexError:
            out += b'{?}'
            at += 1
            continue
        out += {0x10: b'\n', 0x1F: b'-', 0x1D: b' ', 0x16: b''}.get(kind, b'{%02X}' % kind)
        at = end + 1
    return out.decode('utf-8', 'replace')
