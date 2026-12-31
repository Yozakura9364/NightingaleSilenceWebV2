"""CSV 快照的输入检查。风物生成脚本只能从这里取表，检查过的内容就是生成时用的内容。

一张表缺失、损坏或少了几行，页面就会少一批资料，或者退回中文，而且看不出来。所以分四层核对，任何一层不过都不写文件：
1. 文件：存在、写完整、每行列数一致、编号不重复、用到的列表头正确、没有两列同名，并与导出工具自己的 csv-manifest.json 摘要相同；
2. 引用：一张表指向另一张表的行必须存在；
3. 登记表 csv_inputs.json：上次核对过的行和有内容的格子一个不能少，行数也不能突然大增，每一列的表头和客户端的列结构也要相同；
4. 客户端：每次都与客户端原表逐行逐格对照，数字必须相等，文字按导出工具的写法必须逐字相同。导出工具会原样写出客户端的每一行，所以客户端也变了才是
   版本更新，客户端没变就是导出损坏。

第 1、2、4 层不过说明输入损坏，只能重新导出，确认码不能放行。只剩第 3 层不同时，核对后用它给出的确认码重新登记。

表头要单独防：客户端里没有列名，导出工具是把另一份资料的表头按位置贴上去的，只看列数，贴错了数据仍与客户端逐格相同。所以生成脚本不从表头里找列，
只用 SHEETS 里写明的列号。游戏更新后用到的列换了位置，要先改 SHEETS，再核对其余差异。
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
import difflib
import hashlib
import io
import json
from pathlib import Path
import struct
from typing import Callable, Iterable, Iterator
import zlib

from check_chronicle_data import ERROR, Collector, Issue
from client_text import ClientText, ClientTextError, read_file, snapshot_text
from quest_lore_matcher import FastExdSqPack

REGISTRY = Path(__file__).with_name("csv_inputs.json")
MANIFEST = "csv-manifest.json"
BASE = "chs"
LANGS = (BASE, "ja", "en", "de", "fr")
EMPTY = {"", "0", "False"}
# 行数超过登记的一成、并且多出 20 行以上，算异常
GROWTH, GROWTH_ROWS = 0.1, 20
# 同一列可能指向几张表，由编号的范围区分。范围以外的编号不归这张表管，例如 200 万以上的物品是任务道具，255 是冒险录未分类占位
RANGES = {"Item": range(2_000_000), "CustomTalk": range(0xB0000, 0xC0000), "JournalSection": range(255)}

# Quest.csv 尾部 7.x 客户端无名列（已由 SHEETS["Quest"] 的类型、外键与 ClientSheet 逐格锁死）
QUEST_TAIL_COLUMNS = {
    "PlaceName": 1642,
    "JournalGenre": 1643,
    "EventIconType": 1649,
    "SortKey": 1651,
}
QUEST_PREV_COLUMNS = (10, 12, 13)
LOADING_IMAGE_FILE_COLUMN = 1


@dataclass(frozen=True)
class Sheet:
    use: str
    # 列号 -> "表头:类型"。登记哪些行有内容，文字列按语言分别登记，其余只看中文客户端
    filled: dict[int, str] = field(default_factory=dict)
    # 只核对表头和类型，内容允许是 0
    other: dict[int, str] = field(default_factory=dict)
    # 列号 -> 指向的表，第 0 列是行号本身。写成元组时，在其中一张表里就行
    links: dict[int, str | tuple[str, ...]] = field(default_factory=dict)
    langs: tuple[str, ...] = (BASE,)
    # 可选表：缺了不影响现有内容，只提醒
    required: bool = True
    # 编号稀疏的大表只登记行数，不逐行列出
    listed: bool = True
    # 生成脚本会在整行里找内容，所以没有写明的列也要与客户端核对
    whole: bool = False


def span(first: int, name: str, count: int) -> dict[int, str]:
    return {first + i: name.format(i) for i in range(count)}


SHEETS: dict[str, Sheet] = {
    # 五种语言的正文和名称
    "Adventure": Sheet("探索笔记", {1: "Level:Level", 14: "Description:str", 15: ":str", 16: ":str"}, links={1: "Level"}, langs=LANGS),
    "AkatsukiNoteString": Sheet("随身见闻录正文", {1: ":str"}, langs=LANGS),
    "BNpcName": Sheet("怪物名称，核对狩猎传闻与任务动态名词", {1: "Singular:str"}, langs=LANGS),
    "BeastTribe": Sheet("友好部族名称与徽章图标", {12: "Adjective:str"}, {5: "Icon:Image"}, langs=LANGS),
    "Companion": Sheet("宠物名称", {1: "Singular:str"}, links={0: "CompanionTransient"}, langs=LANGS),
    "CompanionTransient": Sheet("宠物介绍", {2: "Description{Enhanced}:str", 3: "Tooltip:str"}, links={0: "Companion"}, langs=LANGS),
    "ContentFinderCondition": Sheet("副本名称", {44: "Name:str"}, {5: "PvP:bit&01", 46: "ContentType:ContentType"}, links={0: "ContentFinderConditionTransient"}, langs=LANGS),
    "ContentFinderConditionTransient": Sheet("副本介绍", {1: "Description:str"}, links={0: "ContentFinderCondition"}, langs=LANGS),
    "DynamicEvent": Sheet("冲突战", {6: "LGBMapRange:uint32", 7: "Quest:Quest", 12: "Description:str", 13: ":str"}, langs=LANGS),
    "ENpcResident": Sheet("NPC 名称，用于任务对白说话人与狩猎传闻", {1: "Singular:str"}, links={0: "ENpcBase"}, langs=LANGS, listed=False),
    "EObjName": Sheet("场景交互物名称，用于任务对白与演员判定", {1: "Singular:str"}, langs=LANGS, listed=False),
    "EventItem": Sheet("任务道具名称，用于任务对白还原", {1: "Singular:str"}, {10: "Name:str"}, langs=LANGS, listed=False),
    "Fate": Sheet("临危受命", {1: "Name:str", 2: "Description:str", 10: "Location:uint32"}, {11: "ClassJobLevel:byte"}, langs=LANGS),
    "FishParameter": Sheet("鱼类介绍", {1: "Text:str", 5: "Item:Row", 11: "FishingSpot:FishingSpot"}, links={5: "Item", 11: "FishingSpot"}, langs=LANGS),
    "GrandCompany": Sheet("大国防联军", {1: "Name:str"}, langs=LANGS),
    "GuardianDeity": Sheet("十二神", {1: "Name:str", 2: "Description:str"}, langs=LANGS),
    "Item": Sheet(
        "物产、料理和鱼类名称",
        {9: "Description:str", 10: "Name:str"},
        {17: "ItemSearchCategory:ItemSearchCategory", 38: "IsCollectable:bit&40", 39: "AlwaysCollectable:bit&80"},
        langs=LANGS,
    ),
    "Leve": Sheet(
        "理符委托",
        {
            1: "Name:str", 2: "Description:str", 3: "LeveClient:LeveClient", 10: "PlaceName{Start}:PlaceName", 11: "PlaceName{Issued}:PlaceName",
            16: "PlaceName{StartZone}:PlaceName", 27: "Level{Levemete}:Level", 30: "Level{Start}:Level",
        },
        links={3: "LeveClient", 10: "PlaceName", 11: "PlaceName", 16: "PlaceName", 27: "Level", 30: "Level"},
        langs=LANGS,
    ),
    "LeveClient": Sheet("理符委托人", {1: "Name:str"}, langs=LANGS),
    "MKDLore": Sheet("新月岛手记", {6: "Name:str", 7: "Description:str"}, langs=LANGS),
    "MYCWarResultNotebook": Sheet("博兹雅战地笔记", {9: "NameJP:str", 10: "Name:str", 11: "Description:str"}, langs=LANGS),
    "Mount": Sheet("坐骑名称", {1: "Singular:str"}, links={0: "MountTransient"}, langs=LANGS),
    "MountTransient": Sheet("坐骑介绍", {2: "Description{Enhanced}:str", 3: "Tooltip:str"}, links={0: "Mount"}, langs=LANGS),
    "Orchestrion": Sheet("乐曲", {1: "Name:str", 2: "Description:str"}, links={0: "OrchestrionUiparam"}, langs=LANGS),
    "PlaceName": Sheet("地名", {1: "Name:str"}, langs=LANGS),
    # 导出工具在 11、1514、1515 列贴的是旧表头；客户端真实的前置任务在 10、12、13 列，地名与冒险录分类在尾部 1642、1643 列
    "Quest": Sheet(
        "任务元数据与演员绑定",
        {1: "Name:str", 2: "Id:str"},
        {
            5: "ClassJobLevel[0]:uint16",
            10: "PreviousQuest[0]:Quest",
            12: "PreviousQuest[2]:Quest",
            13: "PreviousQuest[3]:Quest",
            27: "Festival:Festival",
            40: "Issuer{Start}:Row",
            41: "Issuer{Location}:Level",
            43: "Target{End}:Row",
            **span(51, "Script{{Instruction}}[{}]:str", 50),
            **span(101, "Script{{Arg}}[{}]:uint32", 50),
            1642: ":uint16",
            1643: ":uint32",
            1649: ":byte",
            1651: ":uint16",
        },
        links={10: "Quest", 12: "Quest", 13: "Quest", 41: "Level", 1642: "PlaceName", 1643: "JournalGenre"},
        langs=LANGS,
        listed=False,
    ),
    "Race": Sheet("种族名称", {1: "Masculine:str"}, langs=LANGS),
    "SpearfishingItem": Sheet("刺鱼介绍", {1: "Description:str", 2: "Item:Item"}, links={2: "Item"}, langs=LANGS),
    "Tribe": Sheet("部族名称", {1: "Masculine:str"}, langs=LANGS),
    "TripleTriadCard": Sheet("幻卡介绍，用于族群简介", {1: "Name:str", 9: "Description:str"}, {3: ":str"}, langs=LANGS, whole=True),
    "VVDNotebookContents": Sheet("多变迷宫手记", {3: "Name:str", 4: "Description:str"}, langs=LANGS),
    "WKSPioneeringTrailString": Sheet("宇宙探索手记", {2: ":str", 3: ":str"}, langs=LANGS),
    "WKSPlanetSelect": Sheet("宇宙探索行星介绍", {5: ":str"}, langs=LANGS),
    "Weather": Sheet("天气", {1: "Icon:Image", 2: "Name:str"}, langs=LANGS),
    # 位置和对应关系，只读中文客户端
    "Aetheryte": Sheet(
        "以太之光地名关联",
        other={9: "PlaceName:PlaceName", 10: "AethernetName:PlaceName"},
        links={9: "PlaceName", 10: "PlaceName"},
    ),
    "CustomTalk": Sheet("狩猎传闻的剧本", {3: "Name:str"}, whole=True),
    "ENpcBase": Sheet("狩猎传闻由谁讲述", other={2: "Important:bit&01", **span(3, "ENpcData[{}]:Row", 32)}, links={0: "ENpcResident", **dict.fromkeys(range(3, 35), "CustomTalk")}, whole=True),
    "ExportedGatheringPoint": Sheet("采集点坐标", {1: "X:single", 2: "Y:single"}, links={0: "GatheringPointBase"}),
    "FishingSpot": Sheet(
        "钓场",
        {7: "TerritoryType:TerritoryType", **span(14, "Item[{}]:Item", 10), 24: "PlaceName:PlaceName"},
        {9: "PlaceName{Sub}:PlaceName", 10: "X:int16", 11: "Z:int16"},
        links={7: "TerritoryType", 9: "PlaceName", **dict.fromkeys(range(14, 24), "Item"), 24: "PlaceName"},
    ),
    "GatheringItem": Sheet("采集物", {1: "Item:Row"}, links={1: "Item"}),
    # 导出工具给这张表的列名错开了一位，4、8、9 列实际是采集点、地区、地名
    "GatheringPoint": Sheet(
        "采集点",
        {4: "Count:int32", 8: "PlaceName:PlaceName", 9: "GatheringSubCategory:GatheringSubCategory"},
        links={4: "GatheringPointBase", 8: "TerritoryType", 9: "PlaceName"},
    ),
    "GatheringPointBase": Sheet("采集点出产", span(3, "Item[{}]:Row", 8), links=dict.fromkeys(range(3, 11), ("GatheringItem", "SpearfishingItem"))),
    "JournalCategory": Sheet("冒险录分类", {1: "Name:str", 4: "JournalSection:JournalSection"}, links={4: "JournalSection"}),
    "JournalGenre": Sheet("冒险录子分类", {2: "JournalCategory:JournalCategory", 4: "Name:str"}, links={2: "JournalCategory"}),
    "JournalSection": Sheet("冒险录大类", {1: "Name:str"}),
    "Level": Sheet("坐标", {6: "Type:byte", 7: "Object:Row", 8: "Map:Map"}, {1: "X:single", 3: "Z:single"}, links={8: "Map"}, listed=False),
    "LoadingImage": Sheet("区域载入插画", {1: ":str"}),
    "MJIItemPouch": Sheet("无人岛物产", {1: "Item:Item"}, links={1: "Item"}),
    "Map": Sheet(
        "地图",
        {7: "Id:str"},
        {6: "MapMarkerRange:uint16", 8: "SizeFactor:uint16", 9: "Offset{X}:int16", 10: "Offset{Y}:int16", 12: "PlaceName:PlaceName"},
        links={12: "PlaceName"},
    ),
    "MapMarker": Sheet(
        "地图标记与聚落坐标",
        {1: "X:int16", 2: "Y:int16"},
        {3: "Icon:Image", 4: "PlaceName{Subtext}:PlaceName", 8: "Data{Type}:byte", 9: "Data{Key}:Row"},
        links={4: "PlaceName"},
        listed=False,
    ),
    "NotoriousMonster": Sheet("精英怪物", {2: "Rank:byte", 3: "BNpcName:BNpcName"}, links={3: "BNpcName"}),
    "NotoriousMonsterTerritory": Sheet("精英怪物出没地区", span(1, "NotoriousMonsters[{}]:NotoriousMonster", 10), links=dict.fromkeys(range(1, 11), "NotoriousMonster")),
    "OrchestrionUiparam": Sheet("乐曲分类", {1: "OrchestrionCategory:OrchestrionCategory"}, links={0: "Orchestrion"}),
    "SpearfishingNotebook": Sheet(
        "刺鱼渔场",
        {3: "TerritoryType:TerritoryType", 8: "PlaceName:PlaceName", 10: "GatheringPointBase:GatheringPointBase"},
        {4: "X:int16", 5: "Y:int16"},
        links={3: "TerritoryType", 8: "PlaceName", 10: "GatheringPointBase"},
    ),
    "TerritoryType": Sheet(
        "地区",
        {2: "Bg:str", 7: "Map:Map", 13: "WeatherRate:byte", 44: ":uint16"},
        {6: "PlaceName:PlaceName", 8: "LoadingImage:LoadingImage", 10: "TerritoryIntendedUse:TerritoryIntendedUse"},
        links={6: "PlaceName", 7: "Map", 8: "LoadingImage", 13: "WeatherRate"},
    ),
    "WeatherRate": Sheet(
        "天气概率",
        {1 + 2 * i: f"Weather[{i}]:Weather" for i in range(8)},
        {2 + 2 * i: f"Rate[{i}]:byte" for i in range(8)},
        links=dict.fromkeys(range(1, 16, 2), "Weather"),
    ),
    # 可选：排除清单和复核用。拿掉后现有内容不变，但新出的收藏品可能混进物产
    "AkatsukiNote": Sheet("随身见闻录分组，目前没有用到", required=False),
    "BankaCraftWorksSupply": Sheet("排除交纳品", other={i: ":uint32" for i in range(5, 9)}, required=False),
    "CollectablesShopItem": Sheet("排除收藏品", {1: "Item:Item"}, links={1: "Item"}, required=False),
    "HWDGathererInspection": Sheet("排除重建交纳品", other=span(1, "ItemRequired[{}]:GatheringItem", 79), links=dict.fromkeys(range(1, 80), "GatheringItem"), required=False),
    "MobHuntTarget": Sheet("复核狩猎传闻的地图", {1: "Name:BNpcName", 4: "TerritoryType:Map"}, links={1: "BNpcName", 4: "Map"}, required=False),
    "SatisfactionSupply": Sheet("排除老主顾交纳品", {3: "Item:Item"}, links={3: "Item"}, required=False),
    "SharlayanCraftWorksSupply": Sheet("排除交纳品", other={i: ":uint32" for i in range(5, 9)}, required=False),
}


class CsvError(ValueError):
    """这个文件不能用，需要重新导出。"""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code


@dataclass
class Table:
    header: list[str]
    types: list[str]
    rows: dict[str, list[str]]

    def titles(self) -> list[str]:
        """每一列的“名称:类型”，不含行号那一列。没有名称的列是“:类型”。"""
        return [f"{name}:{kind}" for name, kind in zip(self.header[1:], self.types[1:])]


def parse(raw: bytes) -> Table:
    """前三行是列号、表头、类型。读不完整、列数不齐、编号重复都不接受。"""
    if not raw.strip(b"\xef\xbb\xbf \r\n\t\0"):
        raise CsvError("csv-empty", "文件是空的")
    if not raw.endswith(b"\n"):
        raise CsvError("csv-broken", "最后一行没有写完，文件可能被截断")
    try:
        lines = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True))
    except (UnicodeDecodeError, csv.Error) as exc:
        raise CsvError("csv-broken", f"读不出来，文件可能被截断：{exc}") from None
    if len(lines) < 3 or lines[0] != ["key", *map(str, range(len(lines[0]) - 1))] or lines[1][:1] != ["#"]:
        raise CsvError("csv-header", "前三行不是列号、表头、类型")
    rows: dict[str, list[str]] = {}
    for number, line in enumerate(lines[1:], 2):
        if len(line) != len(lines[0]):
            raise CsvError("csv-broken", f"第 {number} 条记录有 {len(line)} 列，应为 {len(lines[0])} 列")
    for line in lines[3:]:
        if line[0] in rows:
            raise CsvError("csv-duplicate", f"编号 {line[0]} 重复")
        rows[line[0]] = line
    if not rows:
        raise CsvError("csv-empty", "只有表头，没有内容")
    return Table(lines[1], lines[2], rows)


def check_header(table: Table, sheet: Sheet) -> None:
    """用到的列名称和类型都要对，整张表不能有两列同名。没有名称的列是正常的。"""
    wrong, titles = [], table.titles()
    for column, expected in sorted({**sheet.filled, **sheet.other}.items()):
        found = titles[column - 1] if column <= len(titles) else "没有这一列"
        if found != expected:
            moved = "" if expected.startswith(":") else "、".join(str(i) for i, title in enumerate(titles, 1) if title == expected)
            wrong.append(f"第 {column} 列应为 {expected}，实际为 {found}{f'，{expected} 在第 {moved} 列' if moved else ''}")
    places: dict[str, list[int]] = {}
    for column, name in enumerate(table.header):
        places.setdefault(name.strip(), []).append(column)
    wrong += [f"第 {'、'.join(map(str, columns))} 列都叫 {name}" for name, columns in places.items() if name and len(columns) > 1]
    if wrong:
        raise CsvError("csv-header", "；".join(wrong))


def read_csv_table(path: Path) -> tuple[list[str], dict[str, list[str]]]:
    table = parse(path.read_bytes())
    return table.header, table.rows


class CsvTables:
    """检查过的表。只能取 SHEETS 里写明的表和语言，忘了写明会直接报错，不会当成空表。"""

    def __init__(self) -> None:
        self.tables: dict[tuple[str, str], Table | None] = {}
        self.digests: dict[str, str] = {}
        # 文件 -> 每一列的表头和客户端的列结构。表头不对的文件也留着，用来列出差异
        self.headers: dict[str, list[str]] = {}
        self.layouts: dict[str, list[str]] = {}

    def read(self, sheet: str, lang: str) -> tuple[dict[str, int], dict[str, list[str]]]:
        """列名对应的列号，和全部行。列名只有 SHEETS 里写明并核对过的，不把文件里的表头交出去。"""
        if (sheet, lang) not in self.tables:
            raise KeyError(f"{sheet}.csv {lang} 没有在 csv_inputs.SHEETS 里写明")
        table = self.tables[sheet, lang]
        return columns_of(SHEETS[sheet]), table.rows if table else {}


def columns_of(sheet: Sheet) -> dict[str, int]:
    return {title.rsplit(":", 1)[0]: column for column, title in {**sheet.filled, **sheet.other}.items() if not title.startswith(":")}


def load_tables(csv_root: Path, sheets: dict[str, Sheet] | None = None) -> tuple[CsvTables, list[Issue]]:
    """读入全部表，核对每个文件和表间引用。有 error 就不能继续，确认码也不能放行。"""
    out, tables = Collector(), CsvTables()
    sheets = SHEETS if sheets is None else sheets
    try:
        manifest = json.loads((csv_root.parent / MANIFEST).read_bytes())
        exported = {(part["locale"], entry["sheet"]): entry["sha256"] for part in manifest["locales"] for entry in part["sheets"]}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        out.error("csv-manifest", MANIFEST, f"读不到导出清单，无法核对文件：{exc}")
        return tables, out.issues
    for name, sheet in sheets.items():
        for lang in sheet.langs:
            label = f"{lang}/{name}.csv"
            tables.tables[name, lang] = None
            try:
                raw = (csv_root / lang / f"{name}.csv").read_bytes()
            except OSError:
                (out.error if sheet.required else out.warn)("csv-missing", label, f"{'必需' if sheet.required else '可选'}，用途：{sheet.use}")
                continue
            try:
                table = parse(raw)
                tables.headers[label] = table.titles()
                check_header(table, sheet)
            except CsvError as exc:
                out.error(exc.code, label, f"{exc}。用途：{sheet.use}")
                continue
            tables.digests[label] = hashlib.sha256(raw).hexdigest()
            if tables.digests[label] != exported.get((lang, name)):
                out.error("csv-manifest", label, "与导出清单不符，文件在导出后变过" if (lang, name) in exported else "导出清单里没有这张表")
                continue
            for other in sheet.langs[:sheet.langs.index(lang)]:
                if same_text(sheet, table, tables.tables[name, other]):
                    out.error("csv-language", label, f"文字与 {other}/{name}.csv 完全相同，语言放错了。用途：{sheet.use}")
            tables.tables[name, lang] = table
    return tables, [*out.issues, *broken_links(tables, sheets)]


def load_optional_locale_tables(
    locale_dir: Path,
    sheet_names: Iterable[str],
    sheets: dict[str, Sheet] | None = None,
) -> tuple[dict[str, dict[str, list[str]]], list[Issue]]:
    """读取可选附加语言目录（如韩文 datamining ko/）中的名称表，同样执行 parse 与 check_header 表头核验。"""
    out = Collector()
    loaded: dict[str, dict[str, list[str]]] = {}
    sheets = SHEETS if sheets is None else sheets
    if not locale_dir.is_dir():
        return loaded, out.issues
    loc = locale_dir.name
    for name in sheet_names:
        sheet = sheets[name]
        path = locale_dir / f"{name}.csv"
        if not path.is_file():
            continue
        label = f"{loc}/{name}.csv"
        try:
            table = parse(path.read_bytes())
            str_filled = {c: t for c, t in sheet.filled.items() if t.endswith(":str")}
            check_header(table, Sheet(sheet.use, str_filled))
            loaded[name] = table.rows
        except (OSError, CsvError) as exc:
            code = exc.code if isinstance(exc, CsvError) else "csv-broken"
            out.error(code, label, f"{exc}。用途：{sheet.use}")
    return loaded, out.issues


def same_text(sheet: Sheet, table: Table, other: Table | None) -> bool:
    """两种语言共有的行里，文字列是否全部一样。"""
    columns = [column for column, title in sheet.filled.items() if title.endswith(":str")]
    texts = [([row[c] for c in columns], [other.rows[key][c] for c in columns]) for key, row in table.rows.items() if key in other.rows] if other else []
    return any(any(mine) for mine, _ in texts) and all(mine == theirs for mine, theirs in texts)


# 登记表 ------------------------------------------------------------------------------------------

def pack(keys: Iterable[int]) -> str:
    """{1, 2, 3, 7} -> "1-3,7"。"""
    runs: list[list[int]] = []
    for key in sorted(keys):
        if runs and key == runs[-1][1] + 1:
            runs[-1][1] = key
        else:
            runs.append([key, key])
    return ",".join(str(a) if a == b else f"{a}-{b}" for a, b in runs)


def unpack(text: str) -> set[int]:
    out: set[int] = set()
    for run in filter(None, text.split(",")):
        first, _, last = run.partition("-")
        out.update(range(int(first), int(last or first) + 1))
    return out


def coverage(tables: CsvTables, sheets: dict[str, Sheet]) -> dict[tuple[str, str], set[int] | int]:
    """{(表 语言, 列): 有内容的行号}，列为“行”时是全部行号。只登记行数的表给出数量。"""
    out: dict[tuple[str, str], set[int] | int] = {}
    for name, sheet in sheets.items():
        for lang in sheet.langs:
            table = tables.tables.get((name, lang))
            if not table:
                continue
            # 带小数点的是子行编号，也只登记数量
            listed = sheet.listed and not any("." in key for key in table.rows)
            found: dict[str, list[str]] = {"行": list(table.rows)}
            for column, title in sheet.filled.items():
                if lang == BASE or title.endswith(":str"):
                    found[f"{column} {title.split(':')[0]}".strip()] = [key for key, row in table.rows.items() if row[column].strip() not in EMPTY]
            for column, keys in found.items():
                out[f"{lang}/{name}.csv", column] = set(map(int, keys)) if listed else len(keys)
    return out


def broken_links(tables: CsvTables, sheets: dict[str, Sheet]) -> list[Issue]:
    """指向不存在的行，说明至少有一张表是坏的，与版本更新无关。"""
    out = Collector()
    for name, sheet in sheets.items():
        source = tables.tables.get((name, BASE))
        for column, target in sheet.links.items():
            names = target if isinstance(target, tuple) else (target,)
            targets = [tables.tables.get((each, BASE)) for each in names]
            if not source or not all(targets):
                continue
            limits = RANGES.get(names[0])
            lost: dict[str, list[str]] = {}
            for key, row in source.rows.items():
                value = row[column]
                if value != "0" and not any(value in each.rows for each in targets) and not (limits and value.isdigit() and int(value) not in limits):
                    lost.setdefault(value, []).append(key)
            if lost:
                listing = "、".join(f"{row}（来自 {'、'.join(keys[:3])}{' 等' if len(keys) > 3 else ''}）" for row, keys in list(lost.items())[:20])
                where = f"第 {column} 列用到它们" if column else "有同编号的行"
                out.error("csv-link", f"{BASE}/{' 或 '.join(names)}.csv", f"缺少 {len(lost)} 行，{name}.csv {where}：{listing}{' 等' if len(lost) > 20 else ''}")
    return out.issues


# 客户端原表 --------------------------------------------------------------------------------------

TEXT, SINGLE = 0, 9
CELLS = {TEXT: "I", 1: "?", 2: "b", 3: "B", 4: "h", 5: "H", 6: "i", 7: "I", SINGLE: "f", 10: "8s", 11: "8s"}  # 文字存的是它的位置
WORDS = (10, 11)  # 64 位整数，CSV 里拆成四个 16 位数，低位在前
PACKED_BOOL = 25  # 25–32 依次是同一个字节里的第 1–8 位
# 导出工具给每种类型写的名字。指向别的表的列写的是表名
KINDS = {TEXT: "str", 1: "bool", 2: "sbyte", 3: "byte", 4: "int16", 5: "uint16", 6: "int32", 7: "uint32", SINGLE: "single", 10: "int64", 11: "int64", **{PACKED_BOOL + i: f"bit&{1 << i:02X}" for i in range(8)}}
SUBROWS = 2


class ClientSheet:
    """客户端原表里指定的列。行号和列号都与 CSV 相同，列号从 1 数。逐行给出，不把整张表留在内存里。"""

    def __init__(self, pack: FastExdSqPack, sheet: str, lang: str, columns: Iterable[int]) -> None:
        self.pack, self.sheet, self.head = pack, sheet, read_file(pack, f"exd/{sheet}.exh")
        self.fixed, self.width, self.pages = struct.unpack_from(">3H", self.head, 6)
        self.suffix = f"_{lang}" if self.head[0x20 + 4 * self.width + 8 * self.pages] else ""
        cells = sorted((offset, kind, column) for column in columns if column <= self.width for kind, offset in [struct.unpack_from(">HH", self.head, 0x20 + 4 * (column - 1))])
        self.bits = [(offset, 1 << kind - PACKED_BOOL, column) for offset, kind, column in cells if kind >= PACKED_BOOL]
        self.plain = [(kind, column) for _, kind, column in cells if kind < PACKED_BOOL]
        layout, at = ">", 0
        for offset, kind, column in cells:
            if kind >= PACKED_BOOL:
                continue
            if kind not in CELLS:
                raise ValueError(f"第 {column} 列的类型 {kind} 还没有核实过读法")
            layout += f"{offset - at}x{CELLS[kind]}"
            at = offset + struct.calcsize(CELLS[kind])
        self.layout = struct.Struct(layout)
        if self.head[17] == SUBROWS and self.columns(TEXT):
            raise ValueError("带子行的表里有文字，还没有核实过读法")

    def structure(self) -> list[str]:
        """每一列的类型和存放位置，例如“str@0”。"""
        return [f"{KINDS.get(kind, kind)}@{offset}" for kind, offset in struct.iter_unpack(">HH", self.head[0x20:0x20 + 4 * self.width])]

    def columns(self, group: int | None) -> list[int]:
        """rows 给出的三组值各是哪几列：整数和布尔（None）、SINGLE、TEXT。"""
        if group is None:
            return [column for kind, column in self.plain if kind not in (TEXT, SINGLE)] + [column for _, _, column in self.bits]
        return [column for kind, column in self.plain if kind == group]

    def lines(self) -> Iterator[tuple[str, bytes, int]]:
        """每一行的编号、所在的页和数据开始的位置。"""
        for i in range(self.pages):
            first = struct.unpack_from(">I", self.head, 0x20 + 4 * self.width + 8 * i)[0]
            page = read_file(self.pack, f"exd/{self.sheet}_{first}{self.suffix}.exd")
            for number, start in struct.iter_unpack(">II", page[0x20:0x20 + struct.unpack_from(">I", page, 8)[0]]):
                if self.head[17] != SUBROWS:
                    yield str(number), page, start + 6
                    continue
                for j in range(struct.unpack_from(">H", page, start + 4)[0]):
                    part = start + 6 + j * (self.fixed + 2)
                    yield f"{number}.{struct.unpack_from('>H', page, part)[0]}", page, part + 2

    def rows(self) -> Iterator[tuple[str, list[str], list[float], list[bytes]]]:
        """每一行的编号和三组值。整数和布尔已经写成 CSV 里的样子。"""
        exact = [(i, kind in WORDS) for i, (kind, _) in enumerate(self.plain) if kind not in (TEXT, SINGLE)]
        singles, texts = ([i for i, (kind, _) in enumerate(self.plain) if kind == group] for group in (SINGLE, TEXT))
        for key, page, start in self.lines():
            values = self.layout.unpack_from(page, start)
            shown = [", ".join(map(str, struct.unpack(">4h", values[i])[::-1])) if words else str(values[i]) for i, words in exact]
            if self.bits:
                shown += ["True" if page[start + offset] & bit else "False" for offset, bit, _ in self.bits]
            strings = []
            for i in texts:
                begin = start + self.fixed + values[i]
                strings.append(page[begin:page.index(b"\0", begin)])
            yield key, shown, [values[i] for i in singles], strings


def same_single(text: str, value: float) -> bool:
    """客户端的小数是单精度，CSV 写的是它的最短十进制形式。"""
    try:
        return struct.pack(">f", float(text)) == struct.pack(">f", value)
    except (ValueError, OverflowError):
        return False


def read_layouts(tables: CsvTables, client: Callable[[str], FastExdSqPack]) -> None:
    """记下客户端每张表的列结构，与登记表对照时用。读不到的留给 check_client 报错。"""
    for label in tables.headers:
        lang, name = label.removesuffix(".csv").split("/")
        try:
            tables.layouts[label] = ClientSheet(client(lang), name, lang, ()).structure()
        except (ClientTextError, OSError, LookupError, ValueError, struct.error, zlib.error):
            pass


def check_client(tables: CsvTables, client: Callable[[str], FastExdSqPack], sheets: dict[str, Sheet] | None = None) -> list[Issue]:
    """全部表与客户端原表逐行逐格对照，与登记表有没有变化无关。client(语言) 给出客户端文件。"""
    out = Collector()
    sheets = SHEETS if sheets is None else sheets
    listing = lambda keys: pack(map(int, keys)) if all(key.isdigit() for key in keys) else "、".join(sorted(keys)[:20])  # noqa: E731
    for (name, lang), table in tables.tables.items():
        if table is None:
            continue
        label, sheet = f"{lang}/{name}.csv", sheets[name]
        columns = range(1, len(table.header)) if sheet.whole else [c for c, title in {**sheet.filled, **sheet.other}.items() if lang == BASE or title.endswith(":str")]
        lost: list[str] = []
        wrong: dict[int, list[tuple[str, str]]] = {}
        unknown: dict[int, list[tuple[str, str]]] = {}
        try:
            source = ClientSheet(client(lang), name, lang, columns)
            if source.width != len(table.header) - 1:
                out.error("csv-damaged", label, f"客户端有 {source.width} 列，CSV 有 {len(table.header) - 1} 列")
                continue
            kinds = [cell.split("@")[0] for cell in source.structure()]
            stale = [f"第 {i} 列写的是 {title}，客户端是 {kind}" for i, (title, kind) in enumerate(zip(table.types[1:], kinds), 1) if title != kind and (title in KINDS.values() or kind in (KINDS[TEXT], KINDS[SINGLE]))]
            if stale:
                out.error("csv-header", label, f"表头的类型与客户端不同，表头可能是另一个版本的：{'；'.join(stale[:5])}{f' 等 {len(stale)} 列' if len(stale) > 5 else ''}")
                continue
            exact, singles, texts = (source.columns(group) for group in (None, SINGLE, TEXT))
            invented, order = dict.fromkeys(table.rows), []
            for key, shown, decimals, strings in source.rows():
                row = table.rows.get(key)
                if row is None:
                    lost.append(key)
                    continue
                del invented[key]
                order.append(key)
                if [row[c] for c in exact] != shown:
                    for column, value in zip(exact, shown):
                        if row[column] != value:
                            wrong.setdefault(column, []).append((key, value))
                for column, value in zip(singles, decimals):
                    if not same_single(row[column], value):
                        wrong.setdefault(column, []).append((key, f"{value:.9g}"))
                for column, value in zip(texts, strings):
                    try:
                        text = snapshot_text(value)
                    except ClientTextError as exc:
                        unknown.setdefault(column, []).append((key, str(exc)))
                        continue
                    if row[column] != text:
                        wrong.setdefault(column, []).append((key, text))
        except (ClientTextError, OSError, LookupError, ValueError, struct.error, zlib.error) as exc:
            out.error("csv-client", label, f"读不到客户端原表，无法核对：{exc}")
            continue
        for keys, reason in ((lost, "少了客户端里有的"), (invented, "多出客户端里没有的")):
            if keys:
                out.error("csv-damaged", label, f"{reason} {len(keys)} 行：{listing(keys)}")
        # 同名的资料只留第一条，所以行的顺序也会影响结果
        moved = next((mine for mine, theirs in zip(filter(lambda key: key not in invented, table.rows), order) if mine != theirs), None)
        if moved:
            out.error("csv-damaged", label, f"行的顺序与客户端不同，从第 {moved} 行开始")
        for column, cells in sorted(wrong.items()):
            key, value = cells[0]
            out.error("csv-damaged", label, f"第 {column} 列 {table.header[column]} 有 {len(cells)} 格与客户端不同：{listing([key for key, _ in cells])}。"
                      f"第 {key} 行 CSV 是 {brief(table.rows[key][column], value)}，客户端是 {brief(value, table.rows[key][column])}")
        for column, cells in sorted(unknown.items()):
            out.error("csv-client", label, f"第 {column} 列 {table.header[column]} 有 {len(cells)} 格无法核对：{listing([key for key, _ in cells])}。第 {cells[0][0]} 行{cells[0][1]}")
    return out.issues


def brief(text: str, other: str) -> str:
    """长文字只列出第一处不同附近的 40 个字。"""
    same = next((i for i, (a, b) in enumerate(zip(text, other)) if a != b), min(len(text), len(other)))
    start = max(same - 10, 0) if len(text) > 40 or len(other) > 40 else 0
    return f"{'…' if start else ''}{text[start:start + 40]!r}{'…' if len(text) > start + 40 else ''}"


# 对照与重新登记 ----------------------------------------------------------------------------------

def load_registry() -> dict:
    """没有登记表时按空表处理，每张表都会报没有登记。"""
    return json.loads(REGISTRY.read_text(encoding="utf-8")) if REGISTRY.is_file() else {"files": {}}


def registered(registry: dict) -> dict[tuple[str, str], set[int] | int]:
    out: dict[tuple[str, str], set[int] | int] = {}
    for label, entry in registry["files"].items():
        for column, value in entry["filled"].items():
            if isinstance(value, str) and value.startswith("~"):
                # 外文只记与中文的差别："~少的行~多的行"
                less, more = map(unpack, value[1:].split("~"))
                base = out[f"{BASE}/{label.split('/')[1]}", column]
                out[label, column] = base - less | more
            else:
                out[label, column] = value if isinstance(value, int) else unpack(value)
    return out


def moved_columns(old: list[str], new: list[str]) -> str:
    """逐列写出变化。列数变了就先对齐相同的列，插入一列时不会把后面每一列都算成改名。"""
    show = lambda title: title if title[:1] != ":" else f"（无名）{title}"  # noqa: E731
    parts = [f"第 {i} 列 {show(a)} → {show(b)}" for i, (a, b) in enumerate(zip(old, new), 1) if a != b]
    if len(old) != len(new) or len(parts) > 20:
        parts = []
        for tag, a, b, c, d in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
            if tag != "equal":
                parts += [f"去掉原第 {i + 1} 列 {show(old[i])}" for i in range(a, b)] + [f"新增第 {i + 1} 列 {show(new[i])}" for i in range(c, d)]
            elif a != c:
                parts.append(f"原第 {pack(range(a + 1, b + 1))} 列移到第 {pack(range(c + 1, d + 1))} 列")
    return "；".join(parts[:40]) + (f"；等 {len(parts)} 处" if len(parts) > 40 else "")


def compare_columns(label: str, titles: list[str], layout: list[str] | None, files: dict[str, dict]) -> str:
    """一张表的表头和客户端列结构与登记时有什么不同。外文与中文相同时只登记中文的。"""
    known = lambda key: files[label].get(key, files.get(f"{BASE}/{label.split('/')[1]}", {}).get(key))  # noqa: E731
    header, before = known("header"), known("client")
    if header is None or layout is not None and before is None:
        return "没有登记表头和客户端的列结构"
    text = f"表头与登记不同{f'，{len(header)} 列 → {len(titles)} 列' if len(header) != len(titles) else ''}：{moved_columns(header, titles)}" if header != titles else ""
    if layout is None:
        return text
    if before == layout:
        return f"{text}。客户端的列结构没有变，不是游戏更新造成的" if text else ""
    kinds, old = ([cell.split("@")[0] for cell in cells] for cells in (layout, before))
    change = moved_columns(old, kinds) if old != kinds else "各列类型相同，存放位置不同"
    return f"{text or '表头没有变'}。客户端的列结构变了，{change}。请确认用到的列没有错位"


def compare(tables: CsvTables, registry: dict, sheets: dict[str, Sheet] | None = None) -> list[Issue]:
    """与登记表逐表对照，列出全部不同。少了内容是错误，正常增加只提醒。"""
    out = Collector()
    sheets = SHEETS if sheets is None else sheets
    now, before = coverage(tables, sheets), registered(registry)
    for label, titles in tables.headers.items():
        if label not in registry["files"]:
            out.error("csv-unregistered", label, "没有登记")
        elif change := compare_columns(label, titles, tables.layouts.get(label), registry["files"]):
            out.error("csv-columns", label, change)
    for (label, column), value in now.items():
        if (label, column) not in before:
            if label in registry["files"]:
                out.error("csv-unregistered", label, f"{column} 没有登记")
            continue
        old = before[label, column]
        title = "行" if column == "行" else f"第 {column} 列有内容的行"
        if isinstance(value, int) or isinstance(old, int):
            size, was = (value if isinstance(value, int) else len(value)), (old if isinstance(old, int) else len(old))
            less, more, details = max(was - size, 0), max(size - was, 0), ("", "")
        else:
            size, was, less, more = len(value), len(old), len(old - value), len(value - old)
            details = (f"：{pack(old - value)}", f"：{pack(value - old)}")
        if less:
            out.error("csv-lost", label, f"{title}少了 {less}（{was} → {size}）{details[0]}")
        if more > max(GROWTH_ROWS, was * GROWTH):
            out.error("csv-surge", label, f"{title}异常增加 {more}（{was} → {size}）{details[1]}")
        elif more:
            out.warn("csv-grown", label, f"{title}多了 {more}（{was} → {size}）{details[1]}")
    present = {f"{lang}/{name}.csv" for (name, lang), table in tables.tables.items() if table}
    for label, column in sorted(before.keys() - now.keys()):
        if label in present:
            out.warn("csv-unused", label, f"登记里有“{column}”，生成脚本已经不用")
    return out.issues


def confirm_code(changes: list[Issue], tables: CsvTables, registry: dict, snapshot: str, sheets: dict[str, Sheet] | None = None) -> str:
    """由差异、每个文件的摘要和将要写入的登记表算出，其中任何一项再变，旧的确认码就失效。"""
    text = [sorted(f"{c['code']} {c['id']} {c['detail']}" for c in changes), sorted(tables.digests.items()), registry_text(tables, registry, snapshot, sheets)]
    return hashlib.sha256(json.dumps(text, ensure_ascii=False).encode("utf-8")).hexdigest()[:8]


def review(issues: list[Issue], changes: list[Issue], confirm: str, code: str) -> None:
    """输入损坏一律停止。与登记不同的地方逐条列出，确认码与 code 相同才放行。"""
    for item in (*issues, *changes):
        print(f"  {'!' if item['level'] == ERROR else '-'} {item['code']} {item['id']} {item['detail']}")
    bad = sum(i["level"] == ERROR for i in issues)
    if bad:
        upgrade = "。如果是游戏更新移动了用到的列，先改 csv_inputs.SHEETS 里的列号，再核对其余差异" if any(i["code"] == "csv-header" for i in issues) else ""
        raise SystemExit(f"[csv] 输入有 {bad} 处损坏，未写入任何文件，确认码不能放行。请在 FF14DataWorkbench 重新导出{upgrade}")
    if confirm:
        if not changes:
            raise SystemExit("[csv] 与登记表相同，不需要 --accept-csv，未写入任何文件")
        if confirm != code:
            raise SystemExit(f"[csv] 确认码 {confirm} 不对应现在的内容，未写入任何文件。核对后用 --accept-csv {code}")
        return
    if any(c["level"] == ERROR for c in changes):
        raise SystemExit(f"[csv] 输入与登记表不同，未写入任何文件。逐条核对以上差异，确认无误后加 --accept-csv {code}")
    if changes:
        print(f"[csv] 没有减少，继续生成。核对后可加 --accept-csv {code} 重新登记")


def registry_text(tables: CsvTables, registry: dict, snapshot: str, sheets: dict[str, Sheet] | None = None) -> str:
    """登记表全文。每列一行，方便在 Git 里看差异。这次缺席的可选表保留原来的登记。"""
    sheets = SHEETS if sheets is None else sheets
    now = coverage(tables, sheets)
    files: dict[str, dict] = {}
    for name, sheet in sheets.items():
        for lang in sheet.langs:
            label = f"{lang}/{name}.csv"
            table = tables.tables.get((name, lang))
            if not table:
                if label in registry["files"]:
                    files[label] = registry["files"][label]
                continue
            filled: dict[str, str | int] = {}
            for (owner, column), value in now.items():
                if owner != label:
                    continue
                base = now.get((f"{BASE}/{name}.csv", column))
                if isinstance(value, int):
                    filled[column] = value
                elif lang != BASE and isinstance(base, set):
                    filled[column] = f"~{pack(base - value)}~{pack(value - base)}"
                else:
                    filled[column] = pack(value)
            columns = {"header": tables.headers[label], "client": tables.layouts.get(label)}
            base = files.get(f"{BASE}/{name}.csv", {}) if lang != BASE else {}
            files[label] = {**{key: value for key, value in columns.items() if value is not None and value != base.get(key)}, "filled": filled}
    dump = lambda value: json.dumps(value, ensure_ascii=False)  # noqa: E731
    blocks = []
    for label, entry in files.items():
        lines = ",\n".join(f"      {dump(column)}: {dump(value)}" for column, value in entry["filled"].items())
        columns = "".join(f"     {dump(key)}: {dump(entry[key])},\n" for key in ("header", "client") if key in entry)
        blocks.append(f"    {dump(label)}: {{\n{columns}     \"filled\": {{\n{lines}\n     }}\n    }}")
    note = "由 build-gazetteer-lore.py --accept-csv 写入，不要手改。格式见 csv_inputs.py。"
    return f"{{\n  \"_说明\": {dump(note)},\n  \"snapshot\": {dump(snapshot)},\n  \"files\": {{\n" + ",\n".join(blocks) + "\n  }\n}\n"


def write_registry(tables: CsvTables, registry: dict, snapshot: str, sheets: dict[str, Sheet] | None = None) -> None:
    REGISTRY.write_text(registry_text(tables, registry, snapshot, sheets), encoding="utf-8", newline="\n")
