"""CSV 快照没有转换成功的客户端文字，回到客户端原始字节还原。

客户端用控制符在正文里引用别的表，例如“这里显示怪物名称表第 N 行”。CSV 快照有两种转换不了的写法：
有的整格原样写出，编号字节损坏成“�”；有的写成 <Sheet(…)/> 标签，清理标签后名字就没有了，标签里的编号也
不是真正的行号。所以重新读取客户端的同一格，按导出工具的规则再写一遍，与 CSV 逐字相同（包括表名、编号、列号和
语法参数），才确认是同一格。名字用的行号只从客户端字节里取，不从 CSV 的标签里取。
只认下面写明的控制符，其余一律报错，不删除、不猜测。
"""

from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
import re
import struct
from typing import Callable, Iterator
import zlib

from check_chronicle_data import RAW_TEXT
from quest_lore_matcher import FastExdSqPack

START, END = 0x02, b"\x03"
NEW_LINE, SOFT_HYPHEN, SHEET, GERMAN_NOUN = 0x10, 0x16, 0x28, 0x32
TABLES = ("BNpcName", "EventItem")  # 怪物名称、任务道具，名称都在第 0 列
REFERENCE = re.compile(r"<Sheet\w*\([^>]*>")


class ClientTextError(ValueError):
    """客户端文字与预期不符。需要人工查看，不能带着乱码或缺字继续生成。"""


def is_raw(text: str) -> bool:
    return bool(RAW_TEXT.search(text))


def read_int(data: bytes, pos: int) -> tuple[int, int]:
    """控制符里的整数：一个字节存 0–238，更大的数用标记字节说明后面有哪几个字节。"""
    try:
        code = data[pos]
        if 0 < code < 0xF0:
            return code - 1, pos + 1
        if not 0xF0 <= code <= 0xFE:
            raise ClientTextError(f"不是整数：{data[pos:pos + 4].hex(' ')}")
        value, pos = 0, pos + 1
        for shift in (3, 2, 1, 0):
            if code + 1 & 1 << shift:
                value |= data[pos] << 8 * shift
                pos += 1
        return value, pos
    except IndexError:
        raise ClientTextError("控制符不完整") from None


def split_macros(raw: bytes) -> Iterator[tuple[int, bytes]]:
    """依次给出 (0, 普通文字) 和 (控制符编号, 控制符内容)。"""
    pos = 0
    while pos < len(raw):
        if raw[pos] != START:
            stop = raw.find(START, pos)
            stop = len(raw) if stop < 0 else stop
            yield 0, raw[pos:stop]
            pos = stop
            continue
        size, body_at = read_int(raw, pos + 2)
        stop = body_at + size
        if raw[stop:stop + 1] != END:
            raise ClientTextError(f"控制符不完整：{raw[pos:stop + 1].hex(' ')}")
        yield raw[pos + 1], raw[body_at:stop]
        pos = stop + 1


def join_text(raw: bytes, macro: Callable[[int, bytes], str]) -> str:
    out = b"".join(macro(tag, body).encode("utf-8") if tag else body for tag, body in split_macros(raw))
    try:
        return out.decode("utf-8")
    except UnicodeDecodeError:
        raise ClientTextError(f"不是完整的文字：{out.hex(' ')}") from None


def restore(raw: bytes, name: Callable[..., str]) -> str:
    """还原一段客户端文字。name(表名, 行号) 返回同一种语言的名称，德语引用另带 (冠词, 格)。"""
    def macro(tag: int, body: bytes) -> str:
        if tag == NEW_LINE and not body:
            return "\n"
        if tag == SOFT_HYPHEN and not body:
            return ""
        if tag in (SHEET, GERMAN_NOUN):
            return name(*reference(tag, body))
        raise ClientTextError(f"还没有核实过的控制符：{tag:02x} {body.hex(' ')}")

    text = join_text(raw, macro)
    if is_raw(text):
        raise ClientTextError(f"还原后仍有控制符：{text!r}")
    return text


def reference(tag: int, body: bytes) -> tuple[str, int] | tuple[str, int, int, int]:
    """普通引用是“表名、行号、列号”，德语引用是“表名、冠词、行号、数量、格、1”。"""
    if body[:1] != b"\xff":
        raise ClientTextError(f"引用里没有表名：{body.hex(' ')}")
    size, at = read_int(body, 1)
    table, at = body[at:at + size].decode("ascii", errors="replace"), at + size
    numbers = []
    while at < len(body):
        number, at = read_int(body, at)
        numbers.append(number)
    if tag == SHEET and table in TABLES and len(numbers) == 2 and numbers[1] == 0:
        return table, numbers[0]
    if tag == GERMAN_NOUN and table == "BNpcName" and len(numbers) == 5:
        article, row, amount, case, last = numbers
        if 1 <= article <= 6 and 1 <= case <= 4 and amount == last == 1:
            return table, row, article, case
    raise ClientTextError(f"还没有核实过的引用：{body.hex(' ')}")


# 导出工具的写法 ----------------------------------------------------------------------------------
# 照 FF14DataWorkbench 的 src/SeTagText.cs 逐条写成。它读编号时会错位，例如把 10815 读成 41 和 62，
# 这里连错位一起照做，因为要对照的是“同一段字节导出后应该是什么样”。

CONDITION, SWITCH, DASH, HIGHLIGHT, SPLIT = 0x08, 0x09, 0x1F, 0x29, 0x2C
EMPTY_TAGS = {0x16: "SoftHyphen", 0x1D: "Indent"}
SWITCH_TAGS = {0x19: "Emphasis2", 0x1A: "Emphasis"}
COLOR_TAGS = {0x48: "UIForeground", 0x49: "UIGlow"}  # 内容照原样写成十六进制
SHEET_TAGS = {0x28: "Sheet", 0x30: "SheetJa", 0x31: "SheetEn", 0x32: "SheetDe", 0x33: "SheetFr"}
COMPARISONS = {0xE0: "GreaterThanOrEqualTo", 0xE1: "GreaterThan", 0xE2: "LessThanOrEqualTo", 0xE3: "LessThan", 0xE4: "Equal", 0xE5: "NotEqual"}
# 只核实过导出写法，没有核实过在正文里怎样显示
NOT_SHOWN = re.compile(r"</?(?:Switch|Case|Highlight|Split|UIForeground|UIGlow)\b[^>]*>")
INTEGERS = {0xF0: 1, 0xF2: 2, 0xFA: 3, 0xFE: 4}
PARAMETERS = {0xE8: "IntegerParameter", 0xE9: "PlayerParameter", 0xEA: "StringParameter", 0xEB: "ObjectParameter"}


class Unreadable(ValueError):
    """导出工具读不下去的字节。它会放弃转换，把整格原样写出。"""


class Exporter:
    def __init__(self, data: bytes) -> None:
        self.data, self.pos, self.end = data, 0, len(data)

    def byte(self) -> int:
        if self.pos >= self.end:
            raise Unreadable
        self.pos += 1
        return self.data[self.pos - 1]

    def integer(self) -> int:
        code = self.byte()
        if code < 0xF0:
            return code - 1
        if code == 0xF1:
            return self.byte() * 256
        value = 0
        if code not in INTEGERS:
            raise Unreadable
        for _ in range(INTEGERS[code]):
            value = value << 8 | self.byte()
        return value

    def expression(self) -> str:
        code = self.byte()
        if code < 0xD0:
            return str(code - 1)
        if code < 0xE0:
            return f"TopLevelParameter({code - 1})"
        if code in COMPARISONS:
            left = self.expression()
            return f"{COMPARISONS[code]}({left},{self.expression()})"
        if code in PARAMETERS:
            return f"{PARAMETERS[code]}({self.expression()})"
        if code in (0xF0, 0xF2, 0xF4, 0xF6, 0xFE):
            return str(self.integer())
        if code in (0xF1, 0xF5):
            return str(self.integer() - 1)
        if code == 0xFA:
            high, middle, low = self.byte(), self.byte(), self.byte()
            return str((high % 0xFF) << 16 | (middle % 0xFF) << 8 | low % 0xFF)
        if code == 0xFD:
            return str(self.integer() << 8)
        if code == 0xFF:
            # 长度本身占一到五个字节，从长度后面算起
            size = self.integer()
            stop = self.pos + size
            if stop > self.end:
                raise Unreadable
            outer, self.end = self.end, stop
            text = self.text()
            self.end = outer
            return text
        raise Unreadable

    def tag(self) -> str:
        kind = self.byte()
        size = self.integer()
        stop = self.pos + size
        if stop > self.end:
            raise Unreadable
        if kind in (NEW_LINE, DASH):
            text = "\n" if kind == NEW_LINE else "–"
        elif kind in EMPTY_TAGS and size == 0:
            text = f"<{EMPTY_TAGS[kind]}/>"
        elif kind in SWITCH_TAGS:
            state = self.integer() if size == 1 else 2
            if state not in (0, 1):
                raise Unreadable
            text = f"<{'' if state else '/'}{SWITCH_TAGS[kind]}>"
        elif kind == CONDITION:
            test, parts = self.expression(), []
            while self.pos != stop:
                parts.append(self.expression())
            text = f"<If({test})>{'<Else/>'.join(parts[:2])}</If>"
        elif kind == SWITCH:
            test, cases = self.expression(), []
            while self.pos < stop:
                cases.append(self.expression())
            text = f"<Switch({test})>{''.join(f'<Case({i})>{case}</Case>' for i, case in enumerate(cases, 1))}</Switch>"
        elif kind == HIGHLIGHT:
            text = f"<Highlight>{self.expression()}</Highlight>" if size else "<Highlight/>"
        elif kind == SPLIT:
            text = f"<Split({','.join([self.expression() for _ in range(3)])})/>" if size else "<Split/>"
        elif kind in COLOR_TAGS:
            name, body = COLOR_TAGS[kind], self.data[self.pos:stop].hex().upper()
            text = f"<{name}>{body}</{name}>" if body else f"<{name}/>"
        elif kind in SHEET_TAGS:
            parts = []
            while self.pos < stop:
                parts.append(self.expression())
            text = f"<{SHEET_TAGS[kind]}({','.join(parts)})/>"
        else:
            raise ClientTextError(f"还没有核实过这种控制符的导出写法：{kind:02x} {self.data[self.pos:stop].hex(' ')}")
        self.pos = stop
        if self.byte() != END[0]:
            raise Unreadable
        return text

    def text(self) -> str:
        out, start = "", self.pos
        while self.pos < self.end:
            if self.data[self.pos] != START:
                self.pos += 1
                continue
            out += self.data[start:self.pos].decode("utf-8", errors="replace")
            self.pos += 1
            out += self.tag()
            start = self.pos
        return out + self.data[start:self.pos].decode("utf-8", errors="replace")


def snapshot_text(raw: bytes) -> str:
    """一段客户端文字导出到 CSV 快照后应有的写法。"""
    try:
        text = Exporter(raw).text() if START in raw else raw.decode("utf-8", errors="replace")
    except Unreadable:
        text = raw.decode("utf-8", errors="replace")
    return text.replace("\u00ad", "<SoftHyphen/>")


# 正文里的控制符 ----------------------------------------------------------------------------------
# 颜色、解锁条件和玩家名字，去掉标签后内容会留在正文里（颜色编号、没解锁时的提示、“ObjectParameter”），
# 所以按客户端原始字节逐个转换，不在文字里查找替换。下面没有写明的情况一律报错。

DISPLAY_TAGS = re.compile(r"<(?:UIForeground|UIGlow|Highlight|Split)\b|IntegerParameter\(")
# 战果记录用第 1 个参数区分是否已解锁：0 显示“完成特定任务后公开”，1 显示正文。资料库展示已解锁的内容
UNLOCKED = {"MYCWarResultNotebook": "1"}
STATE = re.compile(r"Equal\(IntegerParameter\(1\),([01])\)")
# 玩家姓名的第一段。换成泛称要合乎前后文，所以逐处核对过，按“行号: 每一处前面的文字”写明。
# 同一批手记的中文、日文、德文客户端本来就称“冒险者”；法语用阴性，与资料库里按玩家
# 性别写了两种说法的句子一致（都取第一种）；这四句没有需要跟着配合的词
PLAYER_NAME = ["<Highlight>ObjectParameter(1)</Highlight>", " ", "1"]
PLAYER_PLACES: dict[tuple[str, str], tuple[str, dict[str, tuple[str, ...]]]] = {
    ("VVDNotebookContents", "en"): ("the adventurer", {
        "25": ("Thank the Sisters ", "the creature that assailed Matsya and "),
        "27": ("the creature which attacked Matsya and ",),
        "29": ("later encountered by Matsya and ",),
        "36": ("for setting these events in motion, and to ",),
    }),
    ("VVDNotebookContents", "fr"): ("l'aventurière", {
        "36": ("qu'il serait utile à Matsya et à ",),
        "41": ("que nous avons parcouru avec ",),
        "43": ("La sirène qu'a combattue ",),
        "45": ("Au fond de la vallée, ",),
    }),
}
PLAYER = "<Player/>"


class Reader(Exporter):
    """写法与导出工具相同，只有颜色、解锁条件和玩家名字换成展示时的样子。"""

    def __init__(self, data: bytes, sheet: str) -> None:
        super().__init__(data)
        self.sheet = sheet

    def tag(self) -> str:
        start, kind, size = self.pos, self.byte(), self.integer()
        stop = self.pos + size
        if kind in COLOR_TAGS:
            if read_int(self.data[:stop], self.pos)[1] != stop:
                raise ClientTextError(f"不是颜色编号：{self.data[self.pos:stop].hex(' ')}")
            self.pos = stop
            text = ""
        elif kind == SPLIT and [self.expression() for _ in PLAYER_NAME] == PLAYER_NAME and self.pos == stop:
            text = PLAYER
        elif kind == CONDITION and "IntegerParameter" in (test := self.expression()):
            state, parts = STATE.fullmatch(test), []
            while self.pos < stop:
                parts.append(self.expression())
            if not state or self.sheet not in UNLOCKED or len(parts) != 2:
                raise ClientTextError(f"还没有核实过这个条件要展示哪一段：{self.sheet} {test}")
            text = parts[state[1] != UNLOCKED[self.sheet]]
        else:
            self.pos = start
            return super().tag()
        if self.byte() != END[0]:
            raise Unreadable
        return text


def difference(client: str, csv_text: str) -> str:
    if REFERENCE.sub("", client) == REFERENCE.sub("", csv_text):
        tags = lambda text: "、".join(REFERENCE.findall(text)) or "没有引用"  # noqa: E731
        return f"名称引用不同，客户端是 {tags(client)}，CSV 是 {tags(csv_text)}"
    return f"客户端与 CSV 快照不是同一段文字，版本可能不同。客户端是 {client!r}，CSV 是 {csv_text!r}"


# 德语引用要变格。客户端的 Attributive 表按“性、格”存放冠词和词尾：第 1–6 行是六种冠词，
# 第 26 行起是名词词尾，25、26、37、38 行是形容词词尾，用哪一行由冠词决定。
ADJECTIVE_ENDINGS = {1: 37, 2: 25, 3: 26, 4: 26, 5: 38, 6: 25}


def german_noun(cells: dict[int, bytes | int], ending: Callable[[int, int], str], article: int, case: int) -> str:
    """单数名词的变格。cells 是名称表的一行，ending(行号, 列号) 读取 Attributive 表。"""
    column = 4 * case + 4 + cells[6]  # 第 6 列是性：0 阳性、1 阴性、2 中性
    text = cells[0].decode("utf-8")
    noun_ending = ending(26 + cells[1], column)
    text = text.replace("[p]", noun_ending) if "[p]" in text else text + noun_ending
    text = text.replace("[a]", ending(ADJECTIVE_ENDINGS[article], column))
    return text if cells[7] else ending(article, column) + text  # 第 7 列为 1 的专名不加冠词


@lru_cache(maxsize=64)
def read_file(pack: FastExdSqPack, path: str) -> bytes:
    found = pack.entries.get(pack.hash_vpath(path))
    if not found:
        raise ClientTextError(f"客户端里没有 {path}")
    dat, offset = found
    with dat.open("rb") as fp:
        fp.seek(offset)
        header, _type, size, _, _, blocks = struct.unpack("<IIIIIH", fp.read(22))
        fp.seek(offset + 24)
        table = [struct.unpack("<IHH", fp.read(8)) for _ in range(blocks)]
        out = bytearray()
        for start, _, _ in table:
            fp.seek(offset + header + start)
            _, _, packed, plain = struct.unpack("<IIII", fp.read(16))
            out += zlib.decompress(fp.read(packed), -15) if packed < 32000 else fp.read(plain)
    return bytes(out[:size])


@lru_cache(maxsize=64)
def row_starts(pack: FastExdSqPack, path: str) -> dict[int, int]:
    page = read_file(pack, path)
    return dict(struct.iter_unpack(">II", page[0x20:0x20 + struct.unpack_from(">I", page, 8)[0]]))


@lru_cache(maxsize=16)
def read_cells(pack: FastExdSqPack, sheet: str, lang: str, row: int) -> dict[int, bytes | int]:
    """一行里的全部文字和单字节整数，{列号: 原始字节或数值}。列号从 0 数，CSV 的第 0 列是行号，所以比 CSV 小 1。"""
    head = read_file(pack, f"exd/{sheet}.exh")
    fixed, columns, pages = struct.unpack_from(">HHH", head, 6)
    kinds = [struct.unpack_from(">HH", head, 0x20 + 4 * i) for i in range(columns)]
    for i in range(pages):
        first, count = struct.unpack_from(">II", head, 0x20 + 4 * columns + 8 * i)
        if not first <= row < first + count:
            continue
        path = f"exd/{sheet}_{first}_{lang}.exd"
        page, start = read_file(pack, path), row_starts(pack, path).get(row)
        if start is None:
            continue
        data = start + 6
        cells: dict[int, bytes | int] = {}
        for column, (kind, offset) in enumerate(kinds):
            if kind == 0:
                begin = data + fixed + struct.unpack_from(">I", page, data + offset)[0]
                cells[column] = page[begin:page.index(b"\0", begin)]
            elif kind == 2:
                cells[column] = struct.unpack_from(">b", page, data + offset)[0]
        return cells
    raise ClientTextError(f"{sheet} {lang} 没有第 {row} 行")


class ClientText:
    def __init__(self, cn_sqpack: Path, gl_sqpack: Path | None, csv_root: Path | None = None) -> None:
        self.csv_root = csv_root
        self.folders = {"chs": cn_sqpack, "ja": gl_sqpack, "en": gl_sqpack, "de": gl_sqpack, "fr": gl_sqpack}
        self.packs: dict[Path, FastExdSqPack] = {}

    def pack(self, lang: str) -> FastExdSqPack:
        folder = self.folders[lang]
        if folder is None:
            raise ClientTextError(f"没有找到 {lang} 的客户端")
        if folder not in self.packs:
            self.packs[folder] = FastExdSqPack(folder)
        return self.packs[folder]

    def name(self, lang: str, table: str, row: int, *grammar: int) -> str:
        """名称表里的一个名字。grammar 是德语引用的 (冠词, 格)。"""
        cells = read_cells(self.pack(lang), table, lang, row)
        if grammar:
            text = german_noun(cells, lambda number, column: read_cells(self.pack(lang), "Attributive", lang, number)[column].decode("utf-8"), *grammar)
        else:
            text = cells[0].decode("utf-8", errors="replace")
        # 德语名称带 [a] 等变格标记，没有变格的不能直接放进句子
        if not cells[0] or is_raw(text) or "\n" in text or "[" in text:
            raise ClientTextError(f"{table} 第 {row} 行的 {lang} 名称不能直接使用：{text!r}")
        return text

    def check_version(self, lang: str) -> None:
        """整格原样写出的格子，CSV 里的编号已经损坏，换了编号也看不出来。只有快照与客户端版本相同，才能用客户端的编号。"""
        try:
            parts = json.loads((self.csv_root.parent / "csv-manifest.json").read_bytes())["locales"]
            exported = next(part["gameVersion"] for part in parts if part["locale"] == lang)
            installed = self.folders[lang].with_name("ffxivgame.ver").read_text(encoding="ascii").strip()
        except (AttributeError, OSError, ValueError, KeyError, TypeError, StopIteration):
            raise ClientTextError("CSV 里的引用编号已经损坏，又查不到快照或客户端的版本，无法确认是同一格") from None
        if not installed or exported != installed:
            raise ClientTextError(f"CSV 里的引用编号已经损坏，快照版本 {exported} 与客户端版本 {installed or '不详'} 不同，无法确认是同一格")

    def shown(self, sheet: str, lang: str, row: str, column: int, csv_text: str) -> str:
        """带颜色、解锁条件或玩家名字的格子，与客户端逐字核对后从原始字节转换，其余原样返回。column 是 CSV 的列号。"""
        if not DISPLAY_TAGS.search(csv_text):
            return csv_text
        try:
            raw = read_cells(self.pack(lang), sheet, lang, int(row)).get(column - 1, b"")
            if not isinstance(raw, bytes) or snapshot_text(raw) != csv_text:
                raise ClientTextError("客户端与 CSV 快照不是同一段文字，版本可能不同")
            parts = Reader(raw, sheet).text().replace("\u00ad", "<SoftHyphen/>").split(PLAYER)
            phrase, places = PLAYER_PLACES.get((sheet, lang), ("", {}))
            before = places.get(row, ())
            if len(before) != len(parts) - 1 or not all(part.endswith(words) for part, words in zip(parts, before)):
                raise ClientTextError("玩家名字的前后文没有核对过，不能换成泛称")
            text = phrase.join(parts)
            if unknown := DISPLAY_TAGS.search(text) or NOT_SHOWN.search(text):
                raise ClientTextError(f"还没有核实过这种控制符在正文里怎样显示：{unknown[0]}")
            return text
        except (ClientTextError, Unreadable) as exc:
            raise ClientTextError(f"{sheet} {row} {lang} 第 {column} 列：{exc}") from None

    def cell(self, sheet: str, lang: str, row: str, column: int, csv_text: str) -> str:
        """与客户端的同一格逐字核对后返回，带引用的从客户端还原。column 是 CSV 的列号。"""
        try:
            raw = read_cells(self.pack(lang), sheet, lang, int(row)).get(column - 1, b"")
            if not isinstance(raw, bytes):
                raise ClientTextError("这一列不是文字")
            expected = snapshot_text(raw)
            if expected != csv_text:
                raise ClientTextError(difference(expected, csv_text))
            if unknown := NOT_SHOWN.search(expected):
                raise ClientTextError(f"还没有核实过这种控制符在正文里怎样显示：{unknown[0]}")
            if is_raw(csv_text):
                self.check_version(lang)
            elif not REFERENCE.search(csv_text):
                return csv_text
            return restore(raw, lambda *ref: self.name(lang, *ref))
        except ClientTextError as exc:
            raise ClientTextError(f"{sheet} {row} {lang} 第 {column} 列：{exc}") from None
