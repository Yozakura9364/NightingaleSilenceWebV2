"""地图坐标的输入检查。

临危受命和冲突战的位置不在 CSV 里。CSV 只给出实例编号，坐标要按编号到中文客户端的地图文件（bg/…/level/*.lgb）里查。
读不到坐标的条目不会显示，所以缺一个索引文件，就会少掉整片地区的资料。写文件前分两步核对：

1. 文件：每个地区该用哪个索引由路径决定。路径看不懂、索引缺失、校验值不符、数据块损坏、结构读不通，都说明客户端不完整，一律停止，
   确认码也不能放行。
2. 登记表 map_inputs.json：逐条记下实例编号、地图文件、地图编号、坐标和实际挂到的地点，只要有一条不同就停止。

客户端更新后，用 build-gazetteer-lore.py --accept-map 预览全部差异，核对后再带上它给出的确认码重新登记。
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import struct
from typing import Callable, Iterable
import zlib

from check_chronicle_data import Collector, Issue
from csv_inputs import pack

REGISTRY = Path(__file__).with_name("map_inputs.json")
LAYERS = ("planevent.lgb", "planmap.lgb", "planlive.lgb")
PREVIEW = "预览"
STANDARD_FILE = 2


class MapFileError(ValueError):
    """客户端文件不完整，不能带着缺失的坐标继续生成。"""


# 客户端文件 --------------------------------------------------------------------------------------

def index_name(folder: str) -> str:
    """资料片和分区都写在路径里："ex5/01_xkt_x6/fld/x6f1/level" -> "ex5/020501.win32.index"。"""
    parts = folder.split("/")
    try:
        expansion = 0 if parts[0] == "ffxiv" else int(parts[0].removeprefix("ex"))
        chunk = int(parts[1][:2], 16) if expansion else 0
    except (IndexError, ValueError):
        raise MapFileError(f"看不出 {folder} 属于哪个索引") from None
    return f"{parts[0]}/02{expansion:02x}{chunk:02x}.win32.index"


def path_hash(path: str) -> int:
    folder, name = (zlib.crc32(part.encode("utf-8")) ^ 0xFFFFFFFF for part in path.lower().rsplit("/", 1))
    return folder << 32 | name


def read_index(path: Path) -> dict[int, tuple[Path, int]]:
    """{文件: (数据文件, 位置)}。索引自带内容的 SHA-1，少一条或错一个字节都能发现。"""
    try:
        raw = path.read_bytes()
        head = struct.unpack_from("<I", raw, 12)[0]
        start, size, digest = struct.unpack_from("<II20s", raw, head + 8)
    except OSError:
        raise MapFileError("缺少索引文件") from None
    except struct.error:
        raise MapFileError("索引文件不完整") from None
    body = raw[start:start + size]
    if raw[:6] != b"SqPack" or len(body) != size or size % 16 or hashlib.sha1(body).digest() != digest:
        raise MapFileError("索引文件损坏，内容与自带的校验值不符")
    stem = path.name.removesuffix(".index")
    return {key: (path.with_name(f"{stem}.dat{(data & 0xE) >> 1}"), (data & ~0xF) << 3) for key, data, _ in struct.iter_unpack("<QII", body)}


def read_file(path: Path, offset: int) -> bytes:
    try:
        with path.open("rb") as fp:
            fp.seek(offset)
            header, kind, length, _, _, count = struct.unpack("<6I", fp.read(24))
            if kind != STANDARD_FILE:
                raise MapFileError(f"{path.name} 里的文件类型不对")
            blocks = [struct.unpack("<IHH", fp.read(8))[0] for _ in range(count)]
            out = bytearray()
            for start in blocks:
                fp.seek(offset + header + start)
                _, _, packed, plain = struct.unpack("<4I", fp.read(16))
                block = zlib.decompress(fp.read(packed), -15) if packed < 32000 else fp.read(plain)
                if len(block) != plain:
                    raise MapFileError(f"{path.name} 里的数据不完整")
                out += block
    except OSError:
        raise MapFileError(f"读不到 {path.name}") from None
    except (struct.error, zlib.error):
        raise MapFileError(f"{path.name} 里的数据损坏") from None
    if len(out) != length:
        raise MapFileError(f"{path.name} 里的数据长度不对")
    return bytes(out)


def parse_layer(raw: bytes) -> list[tuple[int, float, float]]:
    """地图文件里每个实例的 (编号, x, z)。任何一处越界都说明文件损坏。"""
    try:
        magic, length, _, group, _, _, _, layers, count = struct.unpack_from("<4sII4sIIIII", raw)
        if magic != b"LGB1" or group != b"LGP1" or length != len(raw):
            raise MapFileError("不是完整的地图文件")
        out = []
        base = 20 + layers
        for layer in struct.unpack_from(f"<{count}I", raw, base):
            _, _, objects, size = struct.unpack_from("<4I", raw, base + layer)
            start = base + layer + objects
            for item in struct.unpack_from(f"<{size}I", raw, start):
                _, number, _, x, _, z = struct.unpack_from("<IIIfff", raw, start + item)
                if not (math.isfinite(x) and math.isfinite(z)):
                    raise MapFileError(f"实例 {number} 的坐标不是数字")
                if number:
                    out.append((number, x, z))
        return out
    except struct.error:
        raise MapFileError("地图文件的结构读不通") from None


class MapPlaces:
    """按实例编号查坐标，并记住每个条目用的是哪个编号、哪个文件、哪张地图。"""

    def __init__(self, sqpack: Path, folders: dict[str, tuple[str, str]], to_percent: Callable[[str, float, float], tuple[float, float] | None]) -> None:
        """folders 是 {地图目录: (地点, 地图编号)}，to_percent(地图编号, x, z) 换算成页面上的百分比。"""
        out = Collector()
        self.issues: list[Issue] = out.issues
        self.files: dict[str, dict] = {}
        self.at: dict[int, tuple[str, float, float]] = {}
        self.repeated: set[int] = set()
        self.sources: dict[str, dict] = {}
        self.unplaced: dict[str, list[int]] = {}
        indexes: dict[str, dict[int, tuple[Path, int]]] = {}
        broken: dict[str, tuple[str, list[str]]] = {}
        for folder, (zone, map_id) in folders.items():
            try:
                name = index_name(folder)
            except MapFileError as exc:
                # 目录本身不对，与任何索引文件无关
                out.error("map-folder", folder, f"{exc}，地点 {zone} 读不到坐标")
                continue
            if name not in indexes and name not in broken:
                try:
                    indexes[name] = read_index(sqpack / name)
                except MapFileError as exc:
                    broken[name] = str(exc), []
            if name in broken:
                broken[name][1].append(zone)
                continue
            for layer in LAYERS:
                path = f"bg/{folder}/{layer}"
                entry = indexes[name].get(path_hash(path))
                self.files[path] = {"zone": zone, "map": map_id} | ({} if entry else {"missing": True})
                if not entry:
                    continue
                try:
                    found = parse_layer(read_file(*entry))
                except MapFileError as exc:
                    out.error("map-file", path, f"{exc}。地点 {zone}")
                    continue
                for number, x, z in found:
                    place = to_percent(map_id, x, z)
                    if place is None:
                        out.error("map-number", path, f"Map.csv 里没有地图 {map_id}")
                        break
                    if number in self.at:
                        self.repeated.add(number)
                    self.at.setdefault(number, (path, *place))
        for name, (reason, zones) in broken.items():
            out.error("map-index", name, f"{reason}，{len(set(zones))} 个地点读不到坐标：{'、'.join(dict.fromkeys(zones))}")

    def find(self, item: str, table: str, row: list[str], columns: Iterable[int]) -> tuple[str, float, float] | None:
        """返回 (地点, x, y)。依次试 columns 里的实例编号，都查不到时记入 unplaced。"""
        for column in columns:
            if row[column].isdigit() and int(row[column]) in self.at:
                number = int(row[column])
                path, x, y = self.at[number]
                if number in self.repeated:
                    self.issues.append({"level": "error", "code": "map-ambiguous", "id": item, "detail": f"实例 {number} 在客户端里出现多次，无法确定位置"})
                self.sources[item] = {"from": f"{table} 第 {column} 列 {number}", "file": path, "map": self.files[path]["map"]}
                return self.files[path]["zone"], x, y
        self.unplaced.setdefault(table, []).append(int(row[0]))
        return None


# 登记表 ------------------------------------------------------------------------------------------

def map_links(places: MapPlaces, items: dict[str, dict], node_item_ids: dict[str, list[str]], names: dict[str, str]) -> dict:
    """按最终结果记录每个条目的来源、坐标和挂到的地点，不看生成脚本打算挂到哪里。"""
    nodes: dict[str, list[str]] = {}
    for node, ids in node_item_ids.items():
        for item in ids:
            nodes.setdefault(item, []).append(node)
    entries = {
        key: {"name": names[key], **places.sources.get(key, {"from": "", "file": "", "map": ""}), "zone": item["zoneId"], "x": item["xPct"], "y": item["yPct"], "nodes": sorted(nodes.get(key, []))}
        for key, item in items.items() if item["kind"] == "fate"
    }
    return {"files": places.files, "entries": entries, "unplaced": {table: pack(keys) for table, keys in sorted(places.unplaced.items())}}


def load_registry() -> dict:
    """没有登记表时按空表处理，所有条目都会报新增。"""
    empty = {"files": {}, "entries": {}, "unplaced": {}}
    return {**empty, **json.loads(REGISTRY.read_text(encoding="utf-8"))} if REGISTRY.is_file() else empty


def compare(now: dict, registry: dict, names: dict[str, str]) -> list[Issue]:
    """与登记表逐条对照。数量相同但编号、地图、坐标或地点变了，也要列出来。"""
    out = Collector()
    show = lambda ids: "、".join(f"{names.get(i, '名称不详')}（{i}）" for i in ids)  # noqa: E731
    before, after = registry["entries"], now["entries"]
    for key in dict.fromkeys((*before, *after)):
        old, new = before.get(key), after.get(key)
        if new is None:
            out.error("map-lost", key, f"{old['name']}，没有坐标了，原在 {show([old['zone']])} {old['x']}, {old['y']}")
            continue
        if old is None:
            out.error("map-new", key, f"{new['name']}，没有登记，{show([new['zone']])} {new['x']}, {new['y']}，取自 {new['from']}，{new['file']}")
            continue
        for field, label in (("from", "实例编号"), ("file", "地图文件"), ("map", "地图编号")):
            if old[field] != new[field]:
                out.error("map-source", key, f"{new['name']}，{label} {old[field]} → {new[field]}")
        if (old["zone"], old["nodes"]) != (new["zone"], new["nodes"]):
            out.error("map-relinked", key, f"{new['name']}，地点 {show(old['nodes'])} → {show(new['nodes'])}")
        if (old["x"], old["y"]) != (new["x"], new["y"]):
            out.error("map-moved", key, f"{new['name']}，坐标 {old['x']}, {old['y']} → {new['x']}, {new['y']}")
    describe = lambda file: f"{'没有这个文件，' if file.get('missing') else ''}{show([file['zone']])}，地图 {file['map']}" if file else "没有登记"  # noqa: E731
    for path in dict.fromkeys((*registry["files"], *now["files"])):
        old, new = registry["files"].get(path), now["files"].get(path)
        if old != new:
            out.error("map-files", path, f"{describe(old)} → {describe(new) if new else '不再使用'}")
    for table in dict.fromkeys((*registry["unplaced"], *now["unplaced"])):
        old, new = registry["unplaced"].get(table, ""), now["unplaced"].get(table, "")
        if old != new:
            out.error("map-unplaced", f"{table}.csv", f"有正文但地图上没有位置的编号 {old or '无'} → {new or '无'}")
    return out.issues


def registry_text(now: dict) -> str:
    """每个文件、每个条目一行，方便在 Git 里看差异。"""
    dump = lambda value: json.dumps(value, ensure_ascii=False)  # noqa: E731
    block = lambda group: ",\n".join(f"  {dump(key)}: {dump(group[key])}" for key in sorted(group))  # noqa: E731
    note = "地图坐标登记表，由 build-gazetteer-lore.py --accept-map 写入，不要手改。格式见 map_inputs.py。"
    groups = ",\n".join(f" {dump(name)}: {{\n{block(now[name])}\n }}" for name in ("files", "entries", "unplaced"))
    return f"{{\n \"_说明\": {dump(note)},\n{groups}\n}}\n"


def confirm_code(now: dict) -> str:
    """由将要写入的登记表算出。预览之后内容再变，旧的确认码就失效。"""
    return hashlib.sha256(registry_text(now).encode("utf-8")).hexdigest()[:8]


def review(changes: list[Issue], now: dict, confirm: str) -> None:
    """重新登记前先列出全部差异。确认码只在这里给出，对上才放行。"""
    if not changes:
        raise SystemExit("[map] 与登记表完全相同，不需要重新登记，未写入任何文件")
    print(f"[map] 与登记表有 {len(changes)} 处不同")
    for change in changes:
        print(f"  ! {change['code']} {change['id']} {change['detail']}")
    code = confirm_code(now)
    if confirm != code:
        reason = "这是预览" if confirm == PREVIEW else f"确认码 {confirm} 不对应现在的内容"
        raise SystemExit(f"[map] {reason}，未写入任何文件。逐条核对无误后，用 --accept-map {code} 重新登记")


def write_registry(now: dict) -> None:
    REGISTRY.write_text(registry_text(now), encoding="utf-8", newline="\n")
