"""手工拼出的最小游戏表和数据集，测试不依赖本机的真实数据。"""
import json
import struct
from hashlib import sha256
from pathlib import Path

SIZES = {0: 4, 1: 1, 3: 1, 5: 2, 7: 4, 11: 8}


def exh(columns, size, pages=((0, 100),), languages=(5,), subrows=False):
    head = bytearray(0x20)
    head[:4] = b'EXHF'
    struct.pack_into('>4H', head, 6, size, len(columns), len(pages), len(languages))
    head[0x11] = 2 if subrows else 1
    return bytes(head) + b''.join(struct.pack('>HH', *c) for c in columns) \
        + b''.join(struct.pack('>II', *p) for p in pages) + b''.join(bytes([x, 0]) for x in languages)


def exd(rows):
    """rows: {行号: 固定区加字符串区的原始字节}，子行表传 [字节, …]。"""
    body, index, at = b'', b'', 0x20 + 8 * len(rows)
    for key, raw in rows.items():
        many = isinstance(raw, list)
        data = b''.join(raw) if many else raw
        index += struct.pack('>II', key, at + len(body))
        body += struct.pack('>IH', len(data), len(raw) if many else 1) + data
    head = bytearray(0x20)
    head[:4] = b'EXDF'
    struct.pack_into('>I', head, 8, len(index))
    return bytes(head) + index + body


def text_row(name, model=0):
    """列：Name(str)@0、Model(uint32)@4。"""
    return struct.pack('>II', 0, model) + name + b'\0'


TEXT_COLUMNS = [(0, 0), (7, 4)]


def csv_batch(root, sheets, build, corrupt=None):
    """sheets: {表名: (列名, 类型, {行号: 值})}。写成冻结批次的目录和清单。"""
    root = Path(root)
    sources = []
    for sheet, (names, types, rows) in sheets.items():
        lines = [','.join(['key', *map(str, range(len(names)))]), ','.join(['#', *names]), ','.join(['int32', *types])]
        lines += [','.join([str(k), *(f'"{v}"' for v in row)]) for k, row in rows.items()]
        file = root / 'csv' / 'chs' / f'{sheet}.csv'
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text('\n'.join(lines) + '\n', encoding='utf-8')
        digest = sha256(file.read_bytes()).hexdigest()
        sources.append(dict(locale='chs', sheet=sheet, game_version=build, repository='local',
                            sha256='0' * 64 if sheet == corrupt else digest))
    (root / 'manifest.json').write_text(json.dumps(dict(sources=sources)), encoding='utf-8')
    return root


def snapshot(folder):
    """目录里全部文件的内容和修改时间，用来证明什么都没写。"""
    return {str(p): (p.stat().st_mtime_ns, sha256(p.read_bytes()).hexdigest()) for p in sorted(Path(folder).rglob('*')) if p.is_file()}


def entity(domain='装备', key='Item:1', kind='新增', name='甲', aspects=('启用',), **more):
    return dict(domain=domain, key=key, kind=kind, name=name, aspects=list(aspects), fields=[], **more)
