"""客户端控制符的还原：只认核实过的结构，编号从原始字节读，认不出就停。"""
import copy
from importlib.machinery import SourceFileLoader
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "src/lib/chronicle/data"
SCRIPTS = ROOT / "scripts/chronicle"
sys.path.insert(0, str(SCRIPTS))
from check_chronicle_data import check_lore, has_raw_text
import client_text
from client_text import REFERENCE, ClientText, ClientTextError, german_noun, read_int, restore, snapshot_text

# 客户端 Fate 表的原始控制符，末尾两个字节是怪物编号 13542、13543、13549
MARKS = {"fate-1873": ("0228 0fff 0942 4e70 634e 616d 65f2 34e6 0103", 13542),
         "fate-1874": ("0228 0fff 0942 4e70 634e 616d 65f2 34e7 0103", 13543),
         "fate-1876": ("0228 0fff 0942 4e70 634e 616d 65f2 34ed 0103", 13549)}
NAMES = {"zh-CN": {13542: "鲿鲿", 13543: "贪婪角盗龙", 13549: "灰达奇"},
         "ja": {13542: "ジャウジャウ", 13543: "グリーディー・ケラトラプトル", 13549: "ウィデキ"}}
MARK = bytes.fromhex(MARKS["fate-1873"][0])
# fate-1865 引用的任务道具 2003673，fate-1831 德语正文里的“第 11075 号怪物，定冠词，第四格”
ITEM_MARK = bytes.fromhex("0228 11ff 0a45 7665 6e74 4974 656d f61e 92d9 0103")
GERMAN_MARK = bytes.fromhex("0232 12ff 0942 4e70 634e 616d 6503 f22b 4302 0502 03")

# 客户端 Attributive 表：每行按格分四组，每组依次是阳性、阴性、中性
ENDINGS = {1: "ein ,eine ,ein |eines ,einer ,eines |einem ,einer ,einem |einen ,eine ,ein ",
           2: "der ,die ,das |des ,der ,des |dem ,der ,dem |den ,die ,das ",
           3: "dein ,deine ,dein |deines ,deiner ,deines |deinem ,deiner ,deinem |deinen ,deine ,dein ",
           4: "kein ,keine ,kein |keines ,keiner ,keines |keinem ,keiner ,keinem |keinen ,keine ,kein ",
           5: ",,|,,|,,|,,",
           6: "dieser ,diese ,dieses |dieses ,dieser ,dieses |diesem ,dieser ,diesem |diesen ,diese ,dieses ",
           25: "e,e,e|en,en,en|en,en,en|en,e,e",
           26: "er,e,es|en,en,en|en,en,en|en,e,es",
           28: ",,|es,,es|,,|,,",
           29: ",,|,,|,,|,,",
           30: ",,|s,,s|,,|,,",
           37: "er,e,es|en,en,en|en,en,en|en,e,es",
           38: "er,e,es|en,er,en|em,en,em|en,e,es"}
# 怪物名称表：名称、词尾行、性、是否专名
NOUNS = {1330: ("Met schleppend[a] Wiesländer[p]", 4, 0, 0), 10143: ("Panzerwaffe[p] der IV. Legion", 3, 1, 0),
         10400: ("Chi", 3, 2, 1), 11072: ("Meletos", 3, 0, 1), 11073: ("Aigokeros", 3, 0, 1), 11074: ("Io-Prototyp", 4, 0, 0),
         11075: ("bekannt[a] Unbekannt[a]", 3, 2, 0), 11076: ("Ur-Kyklops", 2, 0, 0), 11143: ("N-6205", 3, 0, 1)}
# (行号, 冠词, 格)。第 1330 号的 24 种写法取自公开的客户端实现 Dalamud 的自检用例
DECLINED = {(1330, article, case): text for article, texts in {
    1: ("ein Met schleppender Wiesländer", "eines Met schleppenden Wiesländers", "einem Met schleppenden Wiesländer", "einen Met schleppenden Wiesländer"),
    2: ("der Met schleppende Wiesländer", "des Met schleppenden Wiesländers", "dem Met schleppenden Wiesländer", "den Met schleppenden Wiesländer"),
    3: ("dein Met schleppender Wiesländer", "deines Met schleppenden Wiesländers", "deinem Met schleppenden Wiesländer", "deinen Met schleppenden Wiesländer"),
    4: ("kein Met schleppender Wiesländer", "keines Met schleppenden Wiesländers", "keinem Met schleppenden Wiesländer", "keinen Met schleppenden Wiesländer"),
    5: ("Met schleppender Wiesländer", "Met schleppenden Wiesländers", "Met schleppendem Wiesländer", "Met schleppenden Wiesländer"),
    6: ("dieser Met schleppende Wiesländer", "dieses Met schleppenden Wiesländers", "diesem Met schleppenden Wiesländer", "diesen Met schleppenden Wiesländer"),
}.items() for case, text in enumerate(texts, 1)} | {
    (10143, 2, 3): "der Panzerwaffe der IV. Legion",
    (10400, 5, 1): "Chi", (11072, 5, 1): "Meletos", (11072, 5, 3): "Meletos", (11073, 5, 1): "Aigokeros", (11073, 2, 4): "Aigokeros",
    (11074, 2, 4): "den Io-Prototyp", (11075, 2, 4): "das bekannte Unbekannte", (11076, 2, 4): "den Ur-Kyklops", (11143, 5, 1): "N-6205"}


def by_row(names):
    return lambda table, row: names[row]


def decline(row, article, case):
    name, noun, gender, proper = NOUNS[row]
    cells = {0: name.encode(), 1: noun, 6: gender, 7: proper}
    return german_noun(cells, lambda number, column: ENDINGS[number].split("|")[column // 4 - 2].split(",")[column % 4], article, case)


class RestoreTests(unittest.TestCase):
    def test_row_number_comes_from_the_raw_bytes(self):
        for mark, row in MARKS.values():
            for lang in ("zh-CN", "ja"):
                raw = "打倒".encode() + bytes.fromhex(mark) + "！".encode()
                self.assertEqual(restore(raw, by_row(NAMES[lang])), f"打倒{NAMES[lang][row]}！")

    def test_new_lines_and_plain_text(self):
        self.assertEqual(restore("甲".encode() + b"\x02\x10\x01\x03" + "乙".encode(), str), "甲\n乙")
        self.assertEqual(restore("没有控制符".encode(), str), "没有控制符")
        self.assertEqual(restore(b"wieder\x02\x16\x01\x03herstellen", str), "wiederherstellen")

    def test_references_name_their_table_and_grammar(self):
        for mark, found in ((MARK, ("BNpcName", 13542)), (ITEM_MARK, ("EventItem", 2003673)), (GERMAN_MARK, ("BNpcName", 11075, 2, 4))):
            self.assertEqual(restore(b"(" + mark + b")", lambda *ref: repr(ref)), f"({found!r})")

    def test_snapshot_writes_references_as_tags(self):
        raw = "甲".encode() + MARK.replace(b"\x34\xe6", b"\x2a\x3f") + b"\x02\x10\x01\x03" + ITEM_MARK + b"\x02\x16\x01\x03" + GERMAN_MARK
        tags = "甲<Sheet(BNpcName,41,62,0)/>\n<Sheet(EventItem,29,145,TopLevelParameter(216),0)/><SoftHyphen/><SheetDe(BNpcName,2,42,66,1,4,1)/>"
        self.assertEqual(snapshot_text(raw), tags)

    def test_snapshot_rules(self):
        """照导出工具的 src/SeTagText.cs 逐条核对，读法错位的地方也要一样。"""
        sheet = lambda body: b"\x02\x28" + bytes([len(body) + 1]) + body + b"\x03"  # noqa: E731
        for body, text in (("01", "0"), ("cf", "206"), ("d9", "TopLevelParameter(216)"), ("f0 f0 41", "65"), ("f0 41", "64"), ("f1 f1 02", "511"), ("f1 03", "1"), ("f2 f2 01 02", "258"),
                           ("f4 05", "4"), ("f5 09", "7"), ("f6 fa 01 00 02", "65538"), ("fa 01 ff 03", "65539"), ("fd 02", "256"), ("fe fe 00 01 00 00", "65536"), ("e8 05", "IntegerParameter(4)"),
                           ("e9 05", "PlayerParameter(4)"), ("ea 02", "StringParameter(1)"), ("eb 02", "ObjectParameter(1)"), ("e0 02 03", "GreaterThanOrEqualTo(1,2)"), ("e1 02 e4 03 04", "GreaterThan(1,Equal(2,3))"),
                           ("e2 02 03", "LessThanOrEqualTo(1,2)"), ("e5 02 03", "NotEqual(1,2)"), ("ff 03 41 42 05", "AB,4"), ("e3 02", "LessThan(1,2)")):
            self.assertEqual(snapshot_text(b"<" + sheet(bytes.fromhex(body)) + b">"), f"<<Sheet({text})/>>", body)
        for raw, text in ((b"\x02\x1a\x02\x02\x03a\x02\x1a\x02\x01\x03", "<Emphasis>a</Emphasis>"), (b"\x02\x19\x02\x02\x03", "<Emphasis2>"), (b"\x02\x1f\x01\x03", "–"), (b"\x02\x1d\x01\x03", "<Indent/>"),
                          ("软\u00ad连".encode(), "软<SoftHyphen/>连"), (b"\x02\x08\x0b\xe9\x05\xff\x03la\xff\x03le\x03", "<If(PlayerParameter(4))>la<Else/>le</If>"), (b"\x02\x33\x02\x05\x03", "<SheetFr(4)/>")):
            self.assertEqual(snapshot_text(raw), text, raw)

    def test_snapshot_rules_for_colors_and_choices(self):
        """颜色照抄十六进制，另外三种带参数。参数可以是另一段带控制符的文字。"""
        nested = lambda body: b"\xff" + bytes([len(body) + 1]) + body  # noqa: E731
        tag = lambda kind, body=b"": bytes([2, kind, len(body) + 1]) + body + b"\x03"  # noqa: E731
        highlight = tag(0x29, b"\xeb\x02")
        for raw, text in ((tag(0x48, b"\xf2\x01\xf4"), "<UIForeground>F201F4</UIForeground>"), (tag(0x49, b"\x01"), "<UIGlow>01</UIGlow>"), (tag(0x48), "<UIForeground/>"), (tag(0x49), "<UIGlow/>"),
                          (highlight, "<Highlight>ObjectParameter(1)</Highlight>"), (tag(0x29), "<Highlight/>"), (tag(0x2C), "<Split/>"),
                          (tag(0x2C, nested(highlight) + nested(b" ") + b"\x02"), "<Split(<Highlight>ObjectParameter(1)</Highlight>, ,1)/>"),
                          (tag(0x09, b"\xe9\x48"), "<Switch(PlayerParameter(71))></Switch>"),
                          (tag(0x09, b"\xe9\x48" + nested("帝星".encode()) + nested(tag(0x08, b"\xe9\x05" + nested("帝星".encode()) + nested("北极星".encode())))),
                           "<Switch(PlayerParameter(71))><Case(1)>帝星</Case><Case(2)><If(PlayerParameter(4))>帝星<Else/>北极星</If></Case></Switch>")):
            self.assertEqual(snapshot_text("前".encode() + raw + "后".encode()), f"前{text}后", raw.hex(" "))
        # 参数不够、长度超出时，整格照原样写出
        for raw in (tag(0x2C, b"\x02"), tag(0x09, b"\xf3"), b"\x02\x48\x05\x01\x03", tag(0x09, b"\x02\xff\x09a")):
            self.assertEqual(snapshot_text(raw), raw.decode("utf-8", errors="replace"))

    def test_nested_text_of_any_length(self):
        """嵌套文字的长度自己占一到五个字节，要从长度后面算起。"""
        for size, length in ((3, b"\x04"), (238, b"\xef"), (239, b"\xf0\xef"), (512, b"\xf1\x02"), (300, b"\xf2\x01\x2c"), (70000, b"\xfa\x01\x11\x70"), (300, b"\xfe\x00\x00\x01\x2c")):
            body = b"\xe9\x05\xff" + length + b"a" * size + b"\xff\x02b"
            raw = b"\x02\x08\xfe" + struct.pack(">I", len(body)) + body + b"\x03"
            self.assertEqual(snapshot_text(raw), f"<If(PlayerParameter(4))>{'a' * size}<Else/>b</If>", length.hex(" "))

    def test_snapshot_keeps_unreadable_cells_as_they_are(self):
        for mark, _ in MARKS.values():
            self.assertEqual(snapshot_text(b"a" + bytes.fromhex(mark)), "a\x02(\x0f\ufffd\tBNpcName\ufffd4\ufffd\x01\x03")
        # 三条的编号不同，导出后却完全一样，所以编号不能从 CSV 里认
        self.assertEqual(len({snapshot_text(bytes.fromhex(mark)) for mark, _ in MARKS.values()}), 1)
        for raw in (MARK[:-1], b"\x02\x28\xff", b"\x02\x1a\x02\x05\x03", b"\x02"):
            self.assertEqual(snapshot_text(raw), raw.decode("utf-8", errors="replace"))

    def test_snapshot_stops_at_rules_not_checked_yet(self):
        for raw in (b"\x02\x2b\x02\x02\x03", b"\x02\x13\x02\x02\x03", b"\x02\x16\x02\x02\x03", b"\x02\x2c\x07\xff\x05\x02\x40\x01\x03\x03"):
            with self.assertRaisesRegex(ClientTextError, "还没有核实过这种控制符的导出写法"):
                snapshot_text(raw)

    def test_german_declension(self):
        for key, text in DECLINED.items():
            self.assertEqual(decline(*key), text, key)

    def test_integers(self):
        for raw, value in (("01", 0), ("ef", 238), ("f0 ef", 239), ("f1 01", 256), ("f2 34 e6", 13542), ("f6 01 00 02", 65538)):
            data = bytes.fromhex(raw)
            self.assertEqual(read_int(data, 0), (value, len(data)), raw)
        for raw in ("", "00", "ff", "f2 34"):
            with self.assertRaises(ClientTextError):
                read_int(bytes.fromhex(raw), 0)

    def test_anything_unknown_stops(self):
        cases = {
            "还没有核实过的控制符": b"\x02\x08\x02\x01\x03",
            "没有表名": b"\x02\x28\x03\x01\x01\x03",
            "不完整": MARK[:-1],
            "不是完整的文字": b"\xe9\xb2",
            "仍有控制符": b"\x07",
        }
        for reason, raw in cases.items():
            with self.assertRaisesRegex(ClientTextError, reason):
                restore(raw, str)
        # 换成别的表，或取的不是名称列
        unknown = [MARK.replace(b"BNpcName", b"ItemName"), MARK[:-2] + b"\x02\x03", ITEM_MARK[:-2] + b"\x02\x03", GERMAN_MARK.replace(b"BNpcName", b"ItemName")]
        # 德语：冠词 0 和 7，数量 2，格 0 和 5，最后一个数不是 1；普通引用的写法配上德语的编号，反过来也一样
        unknown += [GERMAN_MARK.replace(b"e\x03\xf2", b"e" + bytes([n + 1]) + b"\xf2") for n in (0, 7)]
        unknown += [GERMAN_MARK[:-4] + tail + b"\x03" for tail in (b"\x03\x05\x02", b"\x02\x01\x02", b"\x02\x06\x02", b"\x02\x05\x01")]
        unknown += [MARK.replace(b"\x02\x28", b"\x02\x32"), GERMAN_MARK.replace(b"\x02\x32", b"\x02\x28")]
        for raw in unknown:
            with self.assertRaisesRegex(ClientTextError, "还没有核实过的引用", msg=raw.hex(" ")):
                restore(raw, str)
        for mark in (MARK, ITEM_MARK, GERMAN_MARK):
            for size in range(1, len(mark)):
                with self.assertRaises(ClientTextError):
                    restore(mark[:size], str)


class CellTests(unittest.TestCase):
    def setUp(self):
        self.client = ClientText(Path("cn"), None)

    def cell(self, raw, text, client=None):
        """客户端的这一格是 raw，CSV 写的是 text。"""
        client = client or self.client
        with mock.patch.object(client_text, "read_cells", lambda *_: {0: raw}), mock.patch.object(ClientText, "pack", lambda *_: None), \
                mock.patch.object(ClientText, "name", lambda _self, _lang, table, row, *rest: f"[{table} {row}]"):
            return client.cell("Fate", "chs", "1", 1, text)

    def test_cells_without_references(self):
        for raw, text in ((b"", ""), ("普通文字\n第二行".encode(), "普通文字\n第二行"), (b"\x02\x1a\x02\x02\x03wieder\x02\x1a\x02\x01\x03\x02\x16\x01\x03", "<Emphasis>wieder</Emphasis><SoftHyphen/>")):
            self.assertEqual(self.cell(raw, text), text)
        with self.assertRaisesRegex(ClientTextError, "Fate 1 chs 第 1 列：客户端与 CSV 快照不是同一段文字"):
            self.cell("普通文字".encode(), "普通文宇")

    def test_checked_export_is_not_enough_to_show_a_tag(self):
        """颜色和多选一只核实过导出写法。两边相同也不能带着标签进正文。"""
        for raw in (b"\x02\x48\x04\xf2\x01\xf4\x03", b"\x02\x29\x03\xeb\x02\x03", b"\x02\x09\x05\xe9\x48\xff\x01\x03", MARK.replace(b"\x34\xe6", b"\x2a\x3f") + b"\x02\x2c\x01\x03"):
            with self.assertRaisesRegex(ClientTextError, "还没有核实过这种控制符在正文里怎样显示"):
                self.cell(raw, snapshot_text(raw))

    def test_every_part_of_a_reference_must_match(self):
        """实测过的漏洞：把一条的引用换成另一条的，只要表名相同就能通过。"""
        # fate-1823 引用第 10815 号怪物，fate-1864 引用第 13271 号
        first, second = (bytes.fromhex(f"0228 0fff 0942 4e70 634e 616d 65f2 {number} 0103") for number in ("2a3f", "33d7"))
        one, two = "<Sheet(BNpcName,41,62,0)/>", "<Sheet(BNpcName,50,TopLevelParameter(214),0)/>"
        self.assertEqual((snapshot_text(first), snapshot_text(second)), (one, two))
        self.assertEqual(self.cell(b"a" + first, "a" + one), "a[BNpcName 10815]")
        self.assertEqual(self.cell(first + second, one + two), "[BNpcName 10815][BNpcName 13271]")
        for raw, text in ((first, two), (first, one.replace("62", "63")), (first, one.replace(",0)", ",1)")), (first, one.replace("BNpcName", "EventItem")), (first, one.replace("Sheet", "SheetDe")), (first, one.replace(",0)", ",0,0)")),
                          (first, ""), (first, one + one), (first + second, two + one), (b"", one), (GERMAN_MARK, "<SheetDe(BNpcName,2,42,66,1,1,1)/>"), (GERMAN_MARK, "<SheetDe(BNpcName,1,42,66,1,4,1)/>")):
            with self.assertRaisesRegex(ClientTextError, "名称引用不同，客户端是 .*，CSV 是 ", msg=text):
                self.cell(raw, text)

    def test_damaged_numbers_need_the_same_version(self):
        text = snapshot_text(MARK)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "csv").mkdir()
            client = ClientText(root / "game/sqpack", None, root / "csv")
            manifest, version = root / "csv-manifest.json", root / "game/ffxivgame.ver"
            version.parent.mkdir()
            for exported, installed, stop in ((None, "7.5", "查不到"), ("7.5", None, "查不到"), ("7.5", "7.4", "快照版本 7.5 与客户端版本 7.4 不同"), ("", "", "不同"), ("7.5", "7.5\n", "")):
                manifest.unlink(missing_ok=True)
                version.unlink(missing_ok=True)
                if exported is not None:
                    manifest.write_text(json.dumps({"locales": [{"locale": "chs", "gameVersion": exported}]}), "utf-8")
                if installed is not None:
                    version.write_text(installed, "ascii")
                if stop:
                    with self.assertRaisesRegex(ClientTextError, stop):
                        self.cell(MARK, text, client)
                else:
                    self.assertEqual(self.cell(MARK, text, client), "[BNpcName 13542]")
            # 编号没有损坏的格子已经逐字核对，不需要再看版本
            manifest.unlink()
            self.assertEqual(self.cell(ITEM_MARK, snapshot_text(ITEM_MARK), client), "[EventItem 2003673]")
        with self.assertRaisesRegex(ClientTextError, "查不到"):
            self.cell(MARK, text)

    def test_missing_client_stops(self):
        with self.assertRaisesRegex(ClientTextError, "Fate 1 ja 第 1 列：没有找到 ja 的客户端"):
            self.client.cell("Fate", "ja", "1", 1, "\x02")
        with self.assertRaisesRegex(ClientTextError, "客户端里没有"):
            self.client.cell("Fate", "chs", "1", 1, "\x02")
        for text in ("消灭<Sheet(BNpcName,42,64,0)/>！", "<SheetDe(BNpcName,5,42,63,1,1,1)/> hat"):
            with self.assertRaisesRegex(ClientTextError, "没有找到 de 的客户端"):
                self.client.cell("Fate", "de", "1", 2, text)


class ShownTests(unittest.TestCase):
    """颜色、解锁条件和玩家名字从客户端字节转换，正文里本来就有的数字和字母不动。"""
    ON, OFF = bytes.fromhex("024804f201f403 024904f201f503"), bytes.fromhex("0249020103 0248020103")
    NAME = bytes.fromhex("022c0d ff07 022903eb0203 ff0220 02 03")

    def shown(self, raw, sheet="Leve", lang="en", row="1", text=None):
        raw = raw if isinstance(raw, bytes) else raw.encode()
        with mock.patch.object(client_text, "read_cells", lambda *_: {0: raw}), mock.patch.object(ClientText, "pack", lambda *_: None):
            return ClientText(Path("cn"), None).shown(sheet, lang, row, 1, snapshot_text(raw) if text is None else text)

    @staticmethod
    def choice(first, second="", test="e4 e802 01"):
        """两段文字二选一，默认条件是“第 1 个参数等于 0”。"""
        parts = [part if isinstance(part, bytes) else part.encode() for part in (first, second)]
        body = bytes.fromhex(test) + b"".join(b"\xff" + bytes([len(part) + 1]) + part for part in parts)
        return b"\x02\x08" + bytes([len(body) + 1]) + body + b"\x03"

    def test_colors_go_and_numbers_stay(self):
        raw = self.ON + "采集方法：钓鱼".encode() + self.OFF + "\n原文里的 0101、0211 和 F201F4F201F5".encode()
        self.assertEqual(snapshot_text(raw), "<UIForeground>F201F4</UIForeground><UIGlow>F201F5</UIGlow>采集方法：钓鱼<UIGlow>01</UIGlow><UIForeground>01</UIForeground>\n原文里的 0101、0211 和 F201F4F201F5")
        self.assertEqual(self.shown(raw), "采集方法：钓鱼\n原文里的 0101、0211 和 F201F4F201F5")
        # 其他标签照旧留给后面的清理
        self.assertEqual(self.shown(b"\x02\x1a\x02\x02\x03" + self.ON + b"a" + self.OFF + b"\x02\x1a\x02\x01\x03\x02\x16\x01\x03b\x02\x10\x01\x03"), "<Emphasis>a</Emphasis><SoftHyphen/>b\n")
        with self.assertRaisesRegex(ClientTextError, "Leve 1 en 第 1 列：不是颜色编号：f2 01 f4 05"):
            self.shown(bytes.fromhex("024805f201f40503"))

    def test_unlocked_text_is_shown(self):
        hint, sheet = self.ON + "※完成特定任务后公开。".encode() + self.OFF + b"\x02\x10\x01\x03", "MYCWarResultNotebook"
        unlocked = "e4 e802 02"
        self.assertEqual(self.shown("68岁。".encode() + self.choice(hint) + self.choice("返回行省……", test=unlocked), sheet), "68岁。返回行省……")
        self.assertEqual(self.shown(self.choice("提示", "正文") + self.choice("甲", "乙", unlocked), sheet), "正文甲")
        # 按玩家性别选的句子不归这里管，里面的颜色照样去掉
        self.assertEqual(self.shown(self.choice(self.ON + "她".encode() + self.OFF, "他", "e905"), sheet), "<If(PlayerParameter(4))>她<Else/>他</If>")
        # 换一张表、换一个参数、换一种比较或多一种状态，都没有核对过
        for raw, other in ((self.choice(hint), "Leve"), (self.choice("甲", "乙", "e4 e803 01"), sheet), (self.choice("甲", "乙", "e5 e802 01"), sheet), (self.choice("甲", "乙", "e4 e802 03"), sheet)):
            with self.assertRaisesRegex(ClientTextError, "还没有核实过这个条件要展示哪一段"):
                self.shown(raw, other)

    def test_player_name_becomes_the_adventurer(self):
        sheet, before = "VVDNotebookContents", b"the creature which attacked Matsya and "
        self.assertEqual(self.shown(before + self.NAME + b" was in truth", sheet, "en", "27"), "the creature which attacked Matsya and the adventurer was in truth")
        self.assertEqual(self.shown("La sirène qu'a combattue ".encode() + self.NAME + b" au bout", sheet, "fr", "43"), "La sirène qu'a combattue l'aventurière au bout")
        # 行号、语言、前文或次数不同，句子就没有核对过
        for raw, where in ((before + self.NAME, (sheet, "en", "28")), (before + self.NAME, (sheet, "de", "27")), (before + self.NAME, ("Leve", "en", "27")), (self.NAME + before, (sheet, "en", "27")),
                           (before + self.NAME + before + self.NAME, (sheet, "en", "27")), (before + self.ON, (sheet, "en", "27"))):
            with self.assertRaisesRegex(ClientTextError, "玩家名字的前后文没有核对过"):
                self.shown(raw, *where)
        # 取的不是玩家姓名的第一段
        for changed in (self.NAME.replace(b"\xeb\x02", b"\xeb\x03"), self.NAME[:-2] + b"\x03\x03"):
            with self.assertRaisesRegex(ClientTextError, "玩家名字的前后文没有核对过|还没有核实过这种控制符"):
                self.shown(before + changed, sheet, "en", "27")
            with self.assertRaisesRegex(ClientTextError, "还没有核实过这种控制符在正文里怎样显示：<"):
                self.shown(before + changed, sheet, "en", "28")

    def test_client_and_snapshot_must_agree(self):
        raw = self.ON + b"a" + self.OFF
        for text in (snapshot_text(raw) + "b", snapshot_text(raw).replace("F4", "F6")):
            with self.assertRaisesRegex(ClientTextError, "不是同一段文字"):
                self.shown(raw, text=text)
        with self.assertRaisesRegex(ClientTextError, "Leve 1 ja 第 2 列：没有找到 ja 的客户端"):
            ClientText(Path("cn"), None).shown("Leve", "ja", "1", 2, snapshot_text(raw))
        # 没有这几种控制符的格子原样返回，不用读客户端
        for text in ("", "原文 0101", "<Emphasis>a</Emphasis><If(PlayerParameter(4))>她<Else/>他</If>"):
            self.assertEqual(ClientText(Path("cn"), None).shown("Leve", "ja", "1", 2, text), text)

    def test_generator_refuses_unconverted_text(self):
        """直接去掉标签，颜色编号就会留在正文里，所以没有转换过的文字不能清理。"""
        clean = SourceFileLoader("_lore_builder", str(SCRIPTS / "build-gazetteer-lore.py")).load_module().clean_ff14_text
        self.assertEqual(clean("　编号 0101\n<Emphasis>a</Emphasis><If(PlayerParameter(4))>她<Else/>他</If>"), "编号 0101\na她")
        for text in ("<UIForeground>F201F4</UIForeground>a", "a<UIGlow>01</UIGlow>", "<Split(<Highlight>ObjectParameter(1)</Highlight>, ,1)/>", "<If(Equal(IntegerParameter(1),0))>a<Else/></If>"):
            with self.assertRaisesRegex(ValueError, "要先用 ClientText.shown 转换"):
                clean(text)


class CommittedTextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gaz = json.loads((DATA / "gazetteer.json").read_bytes())
        cls.shards = {p.stem: json.loads(p.read_bytes()) for p in (DATA / "lore").glob("*.json")}

    def test_three_fates_name_their_monsters(self):
        for key, (_, row) in MARKS.items():
            for lang in ("zh-CN", "ja"):
                item = self.shards[lang]["items"][key]
                self.assertIn(NAMES[lang][row], item["body"], (lang, key))
                if key != "fate-1874":  # 1874 的名称里本来就没有怪物名
                    self.assertIn(NAMES[lang][row], item["name"], (lang, key))

    def test_other_languages_name_the_same_monsters(self):
        # 英文、法文原文不用控制符，直接写出了怪物名，用来旁证编号没有认错
        for lang, key, name in (("en", "fate-1873", "Outjaw"), ("en", "fate-1874", "ceratoraptor"), ("fr", "fate-1876", "Hwittaeki")):
            item = self.shards[lang]["items"][key]
            self.assertIn(name, item["name"] + item["body"], (lang, key))

    def test_references_are_filled_in(self):
        expected = {
            ("zh-CN", "fate-1823", "name"): "创造计划：角山羊观察任务",
            ("zh-CN", "fate-1864", "name"): "死而复生的恶棍——阴魂不散 扎特夸",
            ("zh-CN", "fate-1865", "body"): "迎曦之民采集者来收集绒毛织毛毯了。快来帮忙收集太阳须毛球的绒毛吧！",
            ("zh-CN", "fate-1869", "body"): "老猎人布鲁克·瓦想要收集材料引出蛇王。帮助他收集土灵水晶吧！",
            ("ja", "fate-1865", "body"): "トナワータ族の採集人が\n織物に使う毛を求めている\n「サンベアードのふわ毛」を集めろ",
            ("de", "fate-1824", "body"): "Ein neues Konzept von Meletos muss getestet werden. Unterziehe den Io-Prototyp einer Kampfprobe!",
            ("de", "fate-1843", "name"): "Aus dem Speicher von Chi: Aufrüstung des Kommunikators",
        }
        for (lang, key, field), text in expected.items():
            self.assertEqual(self.shards[lang]["items"][key][field], text)
        self.assertIn("地霊水晶", self.shards["ja"]["items"]["fate-1869"]["body"])
        self.assertIn("Vernichte das bekannte Unbekannte!", self.shards["de"]["items"]["fate-1831"]["body"])
        self.assertIn("Vernichte den Ur-Kyklops!", self.shards["de"]["items"]["fate-1832"]["body"])

    def test_colors_conditions_and_player_names_are_converted(self):
        lines = {"zh-CN": "采集方法：钓鱼", "ja": "採集手段：釣り", "en": "Requires: Fishing Tackle", "de": "Sammelmethode: Angeln", "fr": "Mode de pêche : à la ligne"}
        # 莱昂·库奥·赫尔索斯：没解锁时的提示，和解锁后的第一句
        lyon = {"zh-CN": ("※", "\n返回行省达尔马斯卡的莱昂因战败而被追责"), "ja": ("※", "\n属州ダルマスカへ帰還したライアンは"), "en": ("※", "\nFormerly a beastmaster of the IVth Imperial Legion"),
                "de": ("※", "\nNach seiner Rückkehr nach Dalmasca wurde Lyon"), "fr": ("Accomplir", "\nUne fois de retour dans la province de Dalmasca")}
        for lang, line in lines.items():
            items = self.shards[lang]["items"]
            self.assertIn(line, items["leve-754"]["body"].split("\n"))
            self.assertNotIn(lyon[lang][0], items["myc-44"]["body"])
            self.assertIn(lyon[lang][1], items["myc-44"]["body"])
        sentences = {
            ("en", "prod-10-4809"): ("La Noscea.\nEXP Bonus: +3% Duration: 30m\n(Duration",),
            ("en", "vvd-25"): ("Thank the Sisters the adventurer was there!”", "the creature that assailed Matsya and the adventurer was but one."),
            ("en", "vvd-27"): ("the creature which attacked Matsya and the adventurer was in truth this Ketuduke.",),
            ("en", "vvd-29"): ("later encountered by Matsya and the adventurer. Alas,",),
            ("en", "vvd-36"): ("and to the adventurer for keeping my dear friend safe",),
            ("fr", "vvd-36"): ("utile à Matsya et à l'aventurière. Toutefois,",),
            ("fr", "vvd-41"): ("que nous avons parcouru avec l'aventurière. Dans cette version",),
            ("fr", "vvd-43"): ("La sirène qu'a combattue l'aventurière au bout de la baie dégageait",),
            ("fr", "vvd-45"): ("Au fond de la vallée, l'aventurière a combattu une sabreuse",),
        }
        for (lang, key), texts in sentences.items():
            for text in texts:
                self.assertIn(text, self.shards[lang]["items"][key]["body"])

    def test_no_shard_keeps_raw_text(self):
        for lang, shard in self.shards.items():
            self.assertFalse(has_raw_text(shard), lang)

    def test_checker_reports_raw_text(self):
        for text in ("打倒\x02(\x0f\ufffd", "\ufffd", "a\tb", "F201F4F201F5采集方法", "and <Split(ObjectParameter(1), ,1)/> was", "<UIGlow>01"):
            shards = {**self.shards, "ja": copy.deepcopy(self.shards["ja"])}
            shards["ja"]["items"]["fate-1873"]["body"] = text
            shards["ja"]["chronology"][0]["title"] = text
            found = [i["id"] for i in check_lore(self.gaz, shards) if i["code"] == "raw-text"]
            self.assertEqual(sorted(found), sorted(["fate-1873", shards["ja"]["chronology"][0]["id"]]))


class ClientTests(unittest.TestCase):
    """本机有客户端时，直接从客户端核对。"""

    def test_client_cells(self):
        tools = SourceFileLoader("_local_assets", str(SCRIPTS / "extract-local-assets.py")).load_module()
        try:
            cn, gl, csv_root, _ = tools.discover_paths(ROOT)
        except (OSError, StopIteration):
            self.skipTest("本机没有客户端资料")
        if not gl or not cn.is_dir() or not csv_root.is_dir():
            self.skipTest("本机没有客户端资料")
        from csv_inputs import read_csv_table

        client = ClientText(cn, gl, csv_root)
        for lang, folder in (("zh-CN", "chs"), ("ja", "ja")):
            rows = read_csv_table(csv_root / folder / "Fate.csv")[1]
            shard = json.loads((DATA / "lore" / f"{lang}.json").read_bytes())["items"]
            for key, (_, row) in MARKS.items():
                self.assertEqual(client.name(folder, "BNpcName", row), NAMES[lang][row])
                fate = key.removeprefix("fate-")
                self.assertEqual(client.cell("Fate", folder, fate, 2, rows[fate][2]), shard[key]["body"], (lang, key))
                # CSV 与客户端不是同一格时不能套用
                with self.assertRaisesRegex(ClientTextError, "不是同一段文字"):
                    client.cell("Fate", folder, fate, 2, rows[fate][2] + "\x02")
        with self.assertRaisesRegex(ClientTextError, "没有第"):
            client.name("chs", "BNpcName", 99999999)

        with self.subTest("五种语言的每一格都与导出规则写出的相同"):
            for folder in ("chs", "ja", "en", "de", "fr"):
                for fate, row in read_csv_table(csv_root / folder / "Fate.csv")[1].items():
                    cells = client_text.read_cells(client.pack(folder), "Fate", folder, int(fate))
                    self.assertEqual([snapshot_text(cells[0]), snapshot_text(cells[1])], row[1:3], (folder, fate))

        with self.subTest("快照里写成标签的格子逐条还原，分片要与客户端一致"):
            clean = SourceFileLoader("_lore_builder", str(SCRIPTS / "build-gazetteer-lore.py")).load_module().clean_ff14_text
            for lang, folder in (("zh-CN", "chs"), ("ja", "ja"), ("de", "de")):
                rows = read_csv_table(csv_root / folder / "Fate.csv")[1]
                shard = json.loads((DATA / "lore" / f"{lang}.json").read_bytes())["items"]
                tagged = [(fate, column, row[column]) for fate, row in rows.items() if f"fate-{fate}" in shard
                          for column in (1, 2) if REFERENCE.search(row[column])]
                self.assertTrue(tagged, lang)
                for fate, column, text in tagged:
                    found = clean(client.cell("Fate", folder, fate, column, text))
                    self.assertEqual(found, shard[f"fate-{fate}"]["name" if column == 1 else "body"], (lang, fate))
                # 文字、引用个数或引用的表与客户端不同时，不能套用
                fate, column, text = tagged[0]
                swapped = next(REFERENCE.sub(REFERENCE.search(t)[0], text) for *_, t in tagged if REFERENCE.search(t)[0] not in text)
                for other, reason in ((text + "多", "不是同一段文字"), (text + "<Sheet(BNpcName,1,0)/>", "名称引用不同"), (text.replace("BNpcName", "EventItem"), "名称引用不同"),
                                      (REFERENCE.sub("", text), "名称引用不同"), (swapped, "名称引用不同")):
                    with self.assertRaisesRegex(ClientTextError, reason):
                        client.cell("Fate", folder, fate, column, other)

        with self.subTest("带颜色、解锁条件和玩家名字的格子，分片要与客户端一致"):
            clean = SourceFileLoader("_lore_builder", str(SCRIPTS / "build-gazetteer-lore.py")).load_module().clean_ff14_text
            for lang, folder in (("zh-CN", "chs"), ("ja", "ja"), ("en", "en"), ("de", "de"), ("fr", "fr")):
                items, seen = json.loads((DATA / "lore" / f"{lang}.json").read_bytes())["items"], 0
                for prefix, sheet, column in (("leve-", "Leve", 2), ("prod-", "Item", 9), ("myc-", "MYCWarResultNotebook", 11), ("vvd-", "VVDNotebookContents", 4)):
                    rows = read_csv_table(csv_root / folder / f"{sheet}.csv")[1]
                    for key in (key for key in items if key.startswith(prefix)):
                        row = key.rsplit("-", 1)[1]
                        if client_text.DISPLAY_TAGS.search(rows[row][column]):
                            self.assertEqual(clean(client.shown(sheet, folder, row, column, rows[row][column])), items[key]["body"], (lang, key))
                            seen += 1
                self.assertGreater(seen, 40, lang)

        with self.subTest("德语变格和任务道具"):
            for (row, article, case), text in DECLINED.items():
                self.assertEqual(client.name("de", "BNpcName", row, article, case), text)
            # 没有冠词和格时，带变格标记的名称不能直接使用
            with self.assertRaisesRegex(ClientTextError, "不能直接使用"):
                client.name("de", "BNpcName", 11075)
            self.assertEqual(client.name("chs", "EventItem", 2003673), "太阳须毛球的绒毛")
            self.assertEqual(client.name("chs", "EventItem", 2003674), "土灵水晶")


if __name__ == "__main__":
    unittest.main()
