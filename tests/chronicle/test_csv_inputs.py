"""CSV 输入检查：缺一张、坏一张、少一行都要在写文件前停下，正常增加不受影响。"""
import copy
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts/chronicle"
DATA = ROOT / "src/lib/chronicle/data"
sys.path.insert(0, str(SCRIPTS))
import csv_inputs
from client_text import ClientTextError
from csv_inputs import BASE, LANGS, SHEETS, SINGLE, TEXT, ClientSheet, CsvError, Sheet, Table, check_client, check_header, columns_of, compare, confirm_code, load_registry, load_tables, parse, read_layouts, registered, review, write_registry

# 小号的表，结构与真表相同
SMALL = {
    "Fate": Sheet("临危受命", {1: "Name:str", 3: "Level:Level"}, {2: "Rank:byte"}, links={3: "Level"}, langs=(BASE, "ja")),
    "Level": Sheet("坐标", {1: "Type:byte"}, listed=False),
    "Extra": Sheet("复核", {1: "Item:Item"}, required=False),
}


def encode(titles, rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    names, types = zip(*(t.rsplit(":", 1) for t in titles)) if titles else ((), ())
    writer.writerows([["key", *range(len(titles))], ["#", *names], ["int32", *types], *rows])
    return ("\ufeff" + out.getvalue()).encode("utf-8")


def small_files():
    fate = ["Name:str", "Rank:byte", "Level:Level"]
    return {
        ("chs", "Fate"): (fate, [[i, f"名称\n{i}", 0, 100 + i] for i in range(1, 41)]),
        ("ja", "Fate"): (fate, [[i, f"名前{i}" if i != 7 else "", 0, 100 + i] for i in range(1, 41)]),
        ("chs", "Level"): (["Type:byte"], [[i, 8] for i in range(100, 200)]),
        ("chs", "Extra"): (["Item:Item"], [["1.0", 5], ["1.1", 6]]),
    }


class Snapshot:
    """临时快照：csv 文件加导出清单。"""

    def __init__(self, folder, files):
        self.root = Path(folder) / "csv"
        for (lang, name), content in files.items():
            self.put(lang, name, content if isinstance(content, bytes) else encode(*content))
        self.sign()

    def put(self, lang, name, raw):
        path = self.root / lang / f"{name}.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)

    def sign(self):
        """按现有文件重写导出清单，相当于重新导出。"""
        listing = {}
        for path in self.root.glob("*/*.csv"):
            listing.setdefault(path.parent.name, []).append({"sheet": path.stem, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
        (self.root.parent / csv_inputs.MANIFEST).write_text(json.dumps({"locales": [{"locale": k, "sheets": v} for k, v in listing.items()]}), "utf-8")


class SmallCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.files = small_files()
        self.snapshot = Snapshot(folder.name, self.files)
        real, csv_inputs.REGISTRY = csv_inputs.REGISTRY, self.folder / "registry.json"
        self.addCleanup(setattr, csv_inputs, "REGISTRY", real)
        tables, issues = load_tables(self.snapshot.root, SMALL)
        self.assertEqual(issues, [])
        write_registry(tables, {"files": {}}, "旧快照", SMALL)

    def issues(self):
        return [(i["level"], i["code"], i["id"]) for i in load_tables(self.snapshot.root, SMALL)[1]]

    def changes(self, key=None, titles=None, rows=None):
        """重新导出一张改过的表，清单也随之更新，只剩登记表能发现。"""
        if key:
            old_titles, old_rows = self.files[key]
            self.snapshot.put(*key, encode(titles or old_titles, old_rows if rows is None else rows))
        self.snapshot.sign()
        tables, issues = load_tables(self.snapshot.root, SMALL)
        self.assertEqual([i for i in issues if i["level"] == "error"], [])
        return compare(tables, load_registry(), SMALL)


class FileTests(SmallCase):
    def test_same_files_pass(self):
        self.assertEqual(self.issues(), [])
        self.assertEqual(self.changes(), [])

    def test_missing_files(self):
        for (lang, name), expected in ((("chs", "Fate"), "error"), (("ja", "Fate"), "error"), (("chs", "Extra"), "warning")):
            path = self.snapshot.root / lang / f"{name}.csv"
            raw = path.read_bytes()
            path.unlink()
            self.assertEqual(self.issues(), [(expected, "csv-missing", f"{lang}/{name}.csv")])
            path.write_bytes(raw)

    def test_optional_file_must_still_be_whole(self):
        self.snapshot.put("chs", "Extra", b"")
        self.assertEqual(self.issues(), [("error", "csv-empty", "chs/Extra.csv")])

    def test_empty_files(self):
        titles, _ = self.files["ja", "Fate"]
        for raw in (b"", b"\xef\xbb\xbf\r\n", b"\0" * 64, encode(titles, [])):
            self.snapshot.put("ja", "Fate", raw)
            self.snapshot.sign()
            self.assertEqual(self.issues(), [("error", "csv-empty", "ja/Fate.csv")])

    def test_truncation_at_every_byte(self):
        raw = encode(*self.files["chs", "Fate"])
        whole = parse(raw).rows
        for size in range(1, len(raw)):
            try:
                rows = parse(raw[:size]).rows
            except CsvError:
                continue
            # 正好断在一行末尾时文件本身看不出问题，由导出清单和登记表发现
            self.assertLess(len(rows), len(whole), size)
        rows = self.files["chs", "Fate"][1][:-5]
        self.snapshot.put("chs", "Fate", encode(self.files["chs", "Fate"][0], rows))
        self.assertEqual(self.issues(), [("error", "csv-manifest", "chs/Fate.csv")])
        self.assertEqual({c["code"] for c in self.changes(("chs", "Fate"), rows=rows)}, {"csv-lost"})

    def test_wrong_headers(self):
        titles, rows = self.files["chs", "Fate"]
        cases = {
            "表头改名": (["Title:str", *titles[1:]], rows),
            "类型不同": (["Name:int32", *titles[1:]], rows),
            "少了关键列": (titles[:2], [r[:3] for r in rows]),
            "多出一列造成错位": (["New:byte", *titles], [[r[0], 0, *r[1:]] for r in rows]),
        }
        for name, content in cases.items():
            self.snapshot.put("chs", "Fate", encode(*content))
            self.snapshot.sign()
            self.assertEqual(self.issues(), [("error", "csv-header", "chs/Fate.csv")], name)
        for raw in (b"a,b\r\n1,2\r\n", encode(titles, rows).split(b"\r\n", 1)[1]):
            self.snapshot.put("chs", "Fate", raw)
            self.assertEqual(self.issues(), [("error", "csv-header", "chs/Fate.csv")])

    def test_two_columns_with_the_same_name(self):
        """按名字找列时，前面多一个同名列会取错，后面多一个也会取错。导出清单重新签过，仍然要停。"""
        titles, rows = self.files["chs", "Fate"]
        wide = ["Other:str", *titles[1:], "Name:str", "More:byte", ":byte", ":byte"]
        sheet = Sheet("临危受命", {4: "Name:str", 3: "Level:Level"}, {2: "Rank:byte"}, links={3: "Level"})
        content = [[r[0], "甲", 0, r[3], r[1], 0, 0, 0] for r in rows]
        cases = {
            "": {},
            "第 1、4 列都叫 Name": {0: "Name:str"},
            "第 4、5 列都叫 Name": {4: "Name:byte"},
            "第 5、6 列都叫 More": {5: "More:byte"},
            "第 2 列应为 Rank:byte，实际为 Level:byte；第 3 列应为 Level:Level，实际为 Rank:Level": {1: "Level:byte", 2: "Rank:Level"},
        }
        with mock.patch.dict(SMALL, Fate=sheet):
            for expected, change in cases.items():
                self.snapshot.put("chs", "Fate", encode([change.get(i, title) for i, title in enumerate(wide)], content))
                self.snapshot.sign()
                found = [(i["code"], i["id"], i["detail"]) for i in load_tables(self.snapshot.root, SMALL)[1]]
                self.assertEqual(found, [("csv-header", "chs/Fate.csv", f"{expected}。用途：临危受命")] if expected else [])

    def test_broken_rows(self):
        titles, rows = self.files["chs", "Fate"]
        for expected, content in (("csv-broken", [*rows, [99, "少列"]]), ("csv-broken", [*rows, [99, "多列", 0, 0, 0]]), ("csv-duplicate", [*rows, rows[3]])):
            self.snapshot.put("chs", "Fate", encode(titles, content))
            self.snapshot.sign()
            self.assertEqual(self.issues(), [("error", expected, "chs/Fate.csv")])
        self.snapshot.put("chs", "Fate", encode(titles, rows)[:-2] + b"\xff\r\n")
        self.assertEqual(self.issues(), [("error", "csv-broken", "chs/Fate.csv")])

    def test_export_manifest(self):
        path = self.snapshot.root / "ja/Fate.csv"
        # 编号齐全、表头正确，但内容被换成别的语言
        path.write_bytes((self.snapshot.root / "chs/Fate.csv").read_bytes())
        self.assertEqual(self.issues(), [("error", "csv-manifest", "ja/Fate.csv")])
        manifest = self.snapshot.root.parent / csv_inputs.MANIFEST
        manifest.write_text(json.dumps({"locales": []}), "utf-8")
        self.assertEqual({i[1] for i in self.issues()}, {"csv-manifest"})
        for content in ("", "{}", "[1]"):
            manifest.write_text(content, "utf-8")
            self.assertEqual(self.issues(), [("error", "csv-manifest", csv_inputs.MANIFEST)])
        manifest.unlink()
        self.assertEqual(self.issues(), [("error", "csv-manifest", csv_inputs.MANIFEST)])


    def test_text_in_the_wrong_language(self):
        """导出清单也跟着更新时，文件本身挑不出错，只能靠两种语言的文字相同来发现。"""
        titles, rows = self.files["chs", "Fate"]
        for content in (rows, rows[:-5], [[*row[:3], 7] for row in rows]):
            self.snapshot.put("ja", "Fate", encode(titles, content))
            self.snapshot.sign()
            self.assertEqual(self.issues(), [("error", "csv-language", "ja/Fate.csv")])
        # 个别名称相同是正常的，整张都没有文字也不算
        mixed = [row if row[0] % 2 else [row[0], f"名{row[0]}", *row[2:]] for row in rows]
        for content in (mixed, [[row[0], "", "", *row[3:]] for row in rows]):
            self.snapshot.put("ja", "Fate", encode(titles, content))
            self.snapshot.sign()
            self.assertEqual(self.issues(), [])


class RegistryTests(SmallCase):
    def test_lost_rows_are_named_per_language(self):
        rows = self.files["ja", "Fate"][1]
        changes = self.changes(("ja", "Fate"), rows=[r for r in rows if r[0] not in (3, 4, 5, 9)])
        self.assertEqual({(c["code"], c["id"]) for c in changes}, {("csv-lost", "ja/Fate.csv")})
        self.assertIn("行少了 4（40 → 36）：3-5,9", changes[0]["detail"])
        self.assertIn("第 1 Name 列有内容的行少了 4（39 → 35）：3-5,9", changes[1]["detail"])

    def test_blank_text_is_a_loss(self):
        rows = [[k, "" if k == 12 else name, *rest] for k, name, *rest in self.files["ja", "Fate"][1]]
        self.assertEqual([(c["code"], c["id"], c["detail"][-3:]) for c in self.changes(("ja", "Fate"), rows=rows)], [("csv-lost", "ja/Fate.csv", "：12")])

    def test_replaced_rows_do_not_hide_a_loss(self):
        # 总数不变，但第 40 行换成了第 41 行
        rows = [[41 if r[0] == 40 else r[0], *r[1:]] for r in self.files["chs", "Fate"][1]]
        levels = [(c["level"], c["code"]) for c in self.changes(("chs", "Fate"), rows=rows)]
        self.assertIn(("error", "csv-lost"), levels)
        self.assertIn(("warning", "csv-grown"), levels)

    def test_links_must_resolve(self):
        """实测过的漏洞：引用不存在的行，以前核对后带上确认码就能写入。"""
        titles, rows = self.files["chs", "Level"]
        self.snapshot.put("chs", "Level", encode(titles, [r for r in rows if r[0] != 120]))
        self.snapshot.sign()
        tables, issues = load_tables(self.snapshot.root, SMALL)
        self.assertEqual([(i["level"], i["code"], i["id"]) for i in issues], [("error", "csv-link", "chs/Level.csv")])
        self.assertIn("120（来自 20）", issues[0]["detail"])
        changes = compare(tables, load_registry(), SMALL)
        self.assertEqual({c["code"] for c in changes}, {"csv-lost"})
        code = confirm_code(changes, tables, load_registry(), "x", SMALL)
        for confirm in ("", code):
            with self.assertRaisesRegex(SystemExit, "输入有 1 处损坏.*确认码不能放行"):
                review(issues, changes, confirm, code)

    def test_kinds_of_links(self):
        sheets = {
            "Main": Sheet("主表", {1: "Item:Item", 2: "Any:Row"}, links={0: "Twin", 1: "Item", 2: ("Item", "Extra")}),
            "Twin": Sheet("同编号", {1: "X:byte"}), "Item": Sheet("物品", {1: "X:byte"}), "Extra": Sheet("另一张", {1: "X:byte"}),
        }
        good = {"Main": [[0, 0, 0], [1, 5, 5], [2, 2_000_001, 7]], "Twin": [[0, 1], [1, 1], [2, 1], [3, 1]], "Item": [[5, 1]], "Extra": [[7, 1]]}

        def links(**changed):
            with tempfile.TemporaryDirectory() as folder:
                tables = {("chs", name): (["Item:Item", "Any:Row"] if name == "Main" else ["X:byte"], rows) for name, rows in {**good, **changed}.items()}
                return [(i["code"], i["id"], i["detail"]) for i in load_tables(Snapshot(folder, tables).root, sheets)[1]]

        self.assertEqual(links(), [])
        # 200 万以上是任务道具，不在物品表里，但不能超出这个范围乱写
        self.assertEqual(links(Main=[[1, 1_999_999, 0]]), [("csv-link", "chs/Item.csv", "缺少 1 行，Main.csv 第 1 列用到它们：1999999（来自 1）")])
        self.assertEqual(links(Main=[[1, "", 0]])[0][:2], ("csv-link", "chs/Item.csv"))
        self.assertEqual(links(Main=[[1, 5, 8]]), [("csv-link", "chs/Item 或 Extra.csv", "缺少 1 行，Main.csv 第 2 列用到它们：8（来自 1）")])
        self.assertEqual(links(Main=[[9, 5, 5]]), [("csv-link", "chs/Twin.csv", "缺少 1 行，Main.csv 有同编号的行：9（来自 9）")])

    def test_growth(self):
        rows = self.files["chs", "Level"][1]
        few = self.changes(("chs", "Level"), rows=[*rows, *([i, 8] for i in range(200, 215))])
        self.assertEqual({(c["level"], c["code"]) for c in few}, {("warning", "csv-grown")})
        many = self.changes(("chs", "Level"), rows=[*rows, *([i, 8] for i in range(200, 260))])
        self.assertEqual({(c["level"], c["code"]) for c in many}, {("error", "csv-surge")})

    def test_new_columns_need_a_look(self):
        titles, rows = self.files["chs", "Fate"]
        changes = self.changes(("chs", "Fate"), titles=[*titles, "New:byte"], rows=[[*r, 0] for r in rows])
        self.assertEqual([(c["level"], c["code"], c["detail"]) for c in changes], [("error", "csv-columns", "表头与登记不同，3 列 → 4 列：新增第 4 列 New:byte")])

    def test_other_columns_may_change_after_a_look(self):
        """没有用到的列改名、变成空表头，读取不受影响，但要先看过差异。"""
        titles, rows = self.files["chs", "Fate"]
        wide = [[*r, 0, 0] for r in rows]
        self.changes(("chs", "Fate"), titles=[*titles, "New:byte", ":byte"], rows=wide)
        write_registry(load_tables(self.snapshot.root, SMALL)[0], load_registry(), "x", SMALL)
        self.assertEqual(self.changes(), [])
        for title, detail in (("Old:byte", "第 4 列 New:byte → Old:byte"), (":byte", "第 4 列 New:byte → （无名）:byte")):
            changes = self.changes(("chs", "Fate"), titles=[*titles, title, ":byte"], rows=wide)
            self.assertEqual([(c["code"], c["detail"]) for c in changes], [("csv-columns", f"表头与登记不同：{detail}")])

    def test_unregistered_files_stop(self):
        csv_inputs.REGISTRY.unlink()
        self.assertEqual([c["code"] for c in self.changes()], ["csv-unregistered"] * 4)

    def ask(self, confirm, rows=None):
        """重新导出一张日文表，再用确认码重新登记。返回这次的确认码。"""
        changes = self.changes(("ja", "Fate"), rows=rows)
        tables = load_tables(self.snapshot.root, SMALL)[0]
        code = confirm_code(changes, tables, load_registry(), "新快照", SMALL)
        try:
            review([], changes, confirm, code)
        except SystemExit as stop:
            return code, str(stop)
        return code, ""

    def test_registering_again(self):
        rows = self.files["ja", "Fate"][1]
        code, stop = self.ask("", rows[:-1])
        self.assertIn(f"--accept-csv {code}", stop)
        self.assertIn("不对应", self.ask("00000000", rows[:-1])[1])
        self.assertEqual(self.ask(code, rows[:-1])[1], "")
        # 差异又变了，旧确认码失效
        self.assertIn("不对应", self.ask(code, rows[:-2])[1])
        # 差异没变，只是文件里的文字换了，旧确认码同样失效
        changed = [[r[0], f"改{r[1]}" if r[0] == 3 else r[1], *r[2:]] for r in rows[:-1]]
        self.assertIn("不对应", self.ask(code, changed)[1])
        self.assertIn("不需要", self.ask(code, rows)[1])
        self.assertEqual(self.ask("", [*rows, [41, "x", 0, 101]])[1], "")
        # 坏文件不能靠确认码放行
        with self.assertRaisesRegex(SystemExit, "重新导出"):
            review([{"level": "error", "code": "csv-missing", "id": "x", "detail": ""}], [], code, code)

    def test_registry_round_trip(self):
        tables, _ = load_tables(self.snapshot.root, SMALL)
        known = registered(load_registry())
        self.assertEqual(known["ja/Fate.csv", "1 Name"], set(range(1, 41)) - {7})
        self.assertEqual(known["chs/Extra.csv", "行"], 2)
        # 生成脚本不再使用的列要提醒，才能重新登记
        fewer = {**SMALL, "Extra": Sheet("复核", required=False)}
        self.assertEqual([(c["level"], c["code"], c["id"]) for c in compare(tables, load_registry(), fewer)], [("warning", "csv-unused", "chs/Extra.csv")])
        # 可选表这次缺席，原来的登记不能丢
        before = load_registry()
        tables.tables["Extra", BASE] = None
        write_registry(tables, before, "新快照", SMALL)
        self.assertEqual(load_registry()["files"], before["files"])


KINDS = {"str": 0, "bool": 1, "byte": 3, "int16": 4, "int32": 6, "single": 9, "int64": 11, "bit&01": 25, "bit&04": 27}


def client_files(name, titles, rows, lang=""):
    """按客户端的格式写一张表：{路径: 内容}，每页 10 行。"""
    kinds = [KINDS.get(title.rsplit(":", 1)[1], 7) for title in titles]
    subrows = "." in str(rows[0][0])
    fixed = 8 * len(titles)
    head = bytearray(struct.pack(">4sHHHHH", b"EXHF", 3, fixed, len(titles), 0, 1).ljust(32, b"\0"))
    head[17] = 2 if subrows else 1
    head += b"".join(struct.pack(">HH", kind, 8 * i) for i, kind in enumerate(kinds))
    pages, files = {}, {}
    for row in rows:
        number = int(str(row[0]).split(".")[0])
        pages.setdefault(number // 10 * 10, {}).setdefault(number, []).append(row)
    for first, page in pages.items():
        head += struct.pack(">II", first, 10)
        table, body = b"", b""
        for number, parts in page.items():
            data = b""
            for part in parts:
                cells, texts = bytearray(fixed), b""
                for i, (kind, value) in enumerate(zip(kinds, part[1:])):
                    if kind == 0:
                        struct.pack_into(">I", cells, 8 * i, len(texts))
                        texts += (value if isinstance(value, bytes) else value.encode()) + b"\0"
                    elif kind >= 25:
                        cells[8 * i] = int(value) << kind - 25 | (0xFF ^ 1 << kind - 25)
                    elif kind == 11:
                        struct.pack_into(">4h", cells, 8 * i, *map(int, reversed(value.split(", "))))
                    else:
                        struct.pack_into({1: ">?", 3: ">B", 4: ">h", 6: ">i", 7: ">I", 9: ">f"}[kind], cells, 8 * i, value)
                data += (struct.pack(">H", int(str(part[0]).split(".")[1])) if subrows else b"") + cells + texts
            table += struct.pack(">II", number, 32 + 8 * len(page) + len(body))
            body += struct.pack(">IH", len(data), len(parts)) + data
        files[f"exd/{name}_{first}{f'_{lang}' if lang else ''}.exd"] = struct.pack(">4sHHII", b"EXDF", 2, 0, len(table), len(body)).ljust(32, b"\0") + table + body
    struct.pack_into(">H", head, 10, len(pages))
    return {f"exd/{name}.exh": bytes(head) + (bytes([1, 0]) if lang else b"\0\0"), **files}


class ClientTests(SmallCase):
    """每次都与客户端原表逐格对照，登记表没有变化时也一样。"""

    def setUp(self):
        super().setUp()
        self.client = {(lang, name): content for (lang, name), content in self.files.items()}
        patch = mock.patch.object(csv_inputs, "read_file", lambda pack, path: pack[path])
        patch.start()
        self.addCleanup(patch.stop)

    def pack(self, lang):
        out = {}
        for (each, name), content in self.client.items():
            if each == lang:
                out |= client_files(name, *content, lang if name == "Fate" else "")
        return out

    def damage(self, key, titles=None, rows=None, updated=False):
        """换掉一张 CSV。updated 表示客户端也是这样。"""
        content = (titles or self.files[key][0], rows or self.files[key][1])
        if updated:
            self.client[key] = content
        self.snapshot.put(*key, encode(*content))
        self.snapshot.sign()
        return self.compared()

    def compared(self, client=None):
        tables, issues = load_tables(self.snapshot.root, SMALL)
        self.assertEqual(issues, [])
        return [(i["level"], i["code"], i["id"], i["detail"]) for i in check_client(tables, client or self.pack, SMALL)]

    def test_types_must_match_the_client(self):
        """导出工具只看列数就把旧表头贴上来，列换了位置也看不出来。"""
        titles, rows = self.files["chs", "Fate"]
        wide = [[*r, 0, "甲", 0] for r in rows]
        self.assertEqual(self.damage(("chs", "Fate"), [*titles, "A:byte", "B:str", "C:Item"], wide, updated=True), [])
        for wrong, detail in (([*titles, "A:str", "B:byte", "C:Item"], "第 4 列写的是 str，客户端是 byte；第 5 列写的是 byte，客户端是 str"), ([*titles, "A:byte", "B:Item", "C:Item"], "第 5 列写的是 Item，客户端是 str")):
            found = self.damage(("chs", "Fate"), wrong, wide)
            self.assertEqual(found, [("error", "csv-header", "chs/Fate.csv", f"表头的类型与客户端不同，表头可能是另一个版本的：{detail}")])

    def test_version_update_that_moves_a_column(self):
        """游戏更新在用到的列前面插入一列：先指出新位置，改过列号才能核对和登记。"""
        titles, rows = self.files["chs", "Fate"]
        ja = [[r[0], 5, *r[1:]] for r in self.files["ja", "Fate"][1]]
        for lang, moved in ((BASE, [[r[0], 5, *r[1:]] for r in rows]), ("ja", ja)):
            self.client[lang, "Fate"] = (["New:byte", *titles], moved)
            self.snapshot.put(lang, "Fate", encode(*self.client[lang, "Fate"]))
        self.snapshot.sign()

        def ask(sheets, confirm=""):
            tables, issues = load_tables(self.snapshot.root, sheets)
            read_layouts(tables, self.pack)
            changes = compare(tables, load_registry(), sheets)
            issues += check_client(tables, self.pack, sheets)
            code = confirm_code(changes, tables, load_registry(), "新快照", sheets)
            return issues, {c["id"]: c["detail"] for c in changes if c["code"] == "csv-columns"}, code, lambda: review(issues, changes, confirm or code, code), tables

        # 旧登记表是没有客户端时写的，先补上列结构
        real = small_files()
        with tempfile.TemporaryDirectory() as folder:
            tables = load_tables(Snapshot(folder, real).root, SMALL)[0]
            read_layouts(tables, lambda lang: {k: v for (each, name), content in real.items() if each == lang for k, v in client_files(name, *content, lang if name == "Fate" else "").items()})
            write_registry(tables, load_registry(), "旧快照", SMALL)

        issues, changes, _, confirm, _ = ask(SMALL)
        self.assertEqual({i["code"] for i in issues}, {"csv-header"})
        self.assertIn("第 1 列应为 Name:str，实际为 New:byte，Name:str 在第 2 列", issues[0]["detail"])
        expected = "表头与登记不同，3 列 → 4 列：新增第 1 列 New:byte；原第 1-3 列移到第 2-4 列。客户端的列结构变了，新增第 1 列 byte；原第 1-3 列移到第 2-4 列。请确认用到的列没有错位"
        self.assertEqual(changes, {"chs/Fate.csv": expected, "ja/Fate.csv": expected})
        with self.assertRaisesRegex(SystemExit, "确认码不能放行.*先改 csv_inputs.SHEETS"):
            confirm()
        with mock.patch.dict(SMALL, Fate=Sheet("临危受命", {2: "Name:str", 4: "Level:Level"}, {3: "Rank:byte"}, links={4: "Level"}, langs=(BASE, "ja"))):
            issues, changes, _, confirm, tables = ask(SMALL)
            self.assertEqual((issues, changes), ([], {"chs/Fate.csv": expected, "ja/Fate.csv": expected}))
            confirm()
            write_registry(tables, load_registry(), "新快照", SMALL)
            self.assertEqual(ask(SMALL)[:2], ([], {}))
            self.assertNotIn("header", load_registry()["files"]["ja/Fate.csv"])

    def test_layout_changes_without_a_new_header(self):
        """表头没有变、客户端的列换了位置，说明表头可能是旧的；反过来说明不是游戏更新。"""
        tables, _ = load_tables(self.snapshot.root, SMALL)
        read_layouts(tables, self.pack)
        write_registry(tables, load_registry(), "x", SMALL)
        self.assertEqual(compare(tables, load_registry(), SMALL), [])
        tables.layouts["chs/Fate.csv"] = ["str@4", "byte@8", "uint32@0"]
        self.assertEqual([(c["code"], c["id"], c["detail"]) for c in compare(tables, load_registry(), SMALL)],
                         [("csv-columns", "chs/Fate.csv", "表头没有变。客户端的列结构变了，各列类型相同，存放位置不同。请确认用到的列没有错位")])
        read_layouts(tables, self.pack)
        tables.headers["ja/Fate.csv"][1] = "Class:byte"
        self.assertEqual([(c["id"], c["detail"]) for c in compare(tables, load_registry(), SMALL)], [("ja/Fate.csv", "表头与登记不同：第 2 列 Rank:byte → Class:byte。客户端的列结构没有变，不是游戏更新造成的")])
        old = load_registry()
        for entry in old["files"].values():
            entry.pop("client", None)
        self.assertEqual({c["detail"] for c in compare(tables, old, SMALL)}, {"没有登记表头和客户端的列结构"})

    def test_version_update_passes(self):
        titles, rows = self.files["ja", "Fate"]
        self.assertEqual(self.damage(("ja", "Fate"), rows=[*rows[5:], [41, "新", 0, 101]], updated=True), [])
        self.assertEqual(self.damage(("chs", "Fate"), [*self.files["chs", "Fate"][0], "New:byte"], [[*r, 1] for r in self.files["chs", "Fate"][1]], updated=True), [])

    def test_lost_and_invented_rows_are_damage(self):
        rows = self.files["ja", "Fate"][1]
        self.assertEqual(self.damage(("ja", "Fate"), rows=rows[:-3]), [("error", "csv-damaged", "ja/Fate.csv", "少了客户端里有的 3 行：38-40")])
        self.assertEqual(self.damage(("ja", "Fate"), rows=[*rows, [41, "多出来", 0, 101]]), [("error", "csv-damaged", "ja/Fate.csv", "多出客户端里没有的 1 行：41")])

    def test_blank_and_changed_cells_are_damage(self):
        rows = self.files["chs", "Fate"][1]
        self.assertEqual(self.damage(("chs", "Fate"), rows=[[r[0], "" if r[0] == 9 else r[1], *r[2:]] for r in rows]),
                         [("error", "csv-damaged", "chs/Fate.csv", "第 1 列 Name 有 1 格与客户端不同：9。第 9 行 CSV 是 ''，客户端是 '名称\\n9'")])
        self.assertEqual(self.damage(("chs", "Fate"), rows=[[*r[:3], 0 if r[0] == 9 else 150 if r[0] == 10 else r[3]] for r in rows]),
                         [("error", "csv-damaged", "chs/Fate.csv", "第 3 列 Level 有 2 格与客户端不同：9-10。第 9 行 CSV 是 '0'，客户端是 '109'")])

    def test_numbers_are_compared_without_registry_changes(self):
        """换成另一个存在的编号，清单重新签过，登记表也看不出来，只有客户端能发现。"""
        self.assertEqual(self.compared(), [])
        rows = [[*r[:3], 150 if r[0] == 9 else r[3]] for r in self.files["chs", "Fate"][1]]
        registry = self.changes()
        self.assertEqual(self.changes(("chs", "Fate"), rows=rows), registry)
        self.assertEqual(self.compared(), [("error", "csv-damaged", "chs/Fate.csv", "第 3 列 Level 有 1 格与客户端不同：9。第 9 行 CSV 是 '150'，客户端是 '109'")])

    def test_replaced_text_is_damage(self):
        """换成另一段正常的文字，原来只看有没有内容，发现不了。"""
        rows = self.files["ja", "Fate"][1]
        for text, detail in (("名前8", "CSV 是 '名前8'，客户端是 '名前9'"), ("名前9 ", "CSV 是 '名前9 '，客户端是 '名前9'"), ("名前９", "CSV 是 '名前９'，客户端是 '名前9'")):
            self.assertEqual(self.damage(("ja", "Fate"), rows=[[r[0], text if r[0] == 9 else r[1], *r[2:]] for r in rows]),
                             [("error", "csv-damaged", "ja/Fate.csv", f"第 1 列 Name 有 1 格与客户端不同：9。第 9 行 {detail}")])

    def test_long_text_shows_the_first_difference(self):
        titles, rows = self.files["ja", "Fate"]
        self.client["ja", "Fate"] = (titles, [[r[0], "あ" * 60 + "違う" + "い" * 60 if r[0] == 9 else r[1], *r[2:]] for r in rows])
        found = self.damage(("ja", "Fate"), rows=[[r[0], "あ" * 60 + "同じ" + "い" * 60 if r[0] == 9 else r[1], *r[2:]] for r in rows])
        self.assertEqual([i[3] for i in found], [f"第 1 列 Name 有 1 格与客户端不同：9。第 9 行 CSV 是 …'{'あ' * 10}同じ{'い' * 28}'…，客户端是 …'{'あ' * 10}違う{'い' * 28}'…"])

    def test_tags_are_compared_as_exported(self):
        titles, rows = self.files["ja", "Fate"]
        color = "\ue000<UIForeground>F201F4</UIForeground>\n"
        self.client["ja", "Fate"] = (titles, [[r[0], b"\xee\x80\x80\x02\x48\x04\xf2\x01\xf4\x03\x02\x10\x01\x03" if r[0] == 9 else r[1], *r[2:]] for r in rows])
        self.assertEqual(self.damage(("ja", "Fate"), rows=[[r[0], color if r[0] == 9 else r[1], *r[2:]] for r in rows]), [])
        found = self.damage(("ja", "Fate"), rows=[[r[0], color.replace("F4", "F5") if r[0] == 9 else r[1], *r[2:]] for r in rows])
        self.assertEqual([i[:3] for i in found], [("error", "csv-damaged", "ja/Fate.csv")])

    def test_unknown_tags_stop(self):
        """没有核实过的控制符不删除、不猜测、不跳过，指出在哪一格。"""
        titles, rows = self.files["ja", "Fate"]
        self.client["ja", "Fate"] = (titles, [[r[0], b"a\x02\x2b\x02\x02\x03" if r[0] in (9, 12) else r[1], *r[2:]] for r in rows])
        self.assertEqual(self.damage(("ja", "Fate"), rows=[[r[0], "a<Clickable(1)/>" if r[0] in (9, 12) else r[1], *r[2:]] for r in rows]),
                         [("error", "csv-client", "ja/Fate.csv", "第 1 列 Name 有 2 格无法核对：9,12。第 9 行还没有核实过这种控制符的导出写法：2b 02")])

    def test_subrows_and_row_order(self):
        self.assertEqual(self.damage(("chs", "Extra"), rows=[["1.0", 5], ["1.1", 7]]),
                         [("error", "csv-damaged", "chs/Extra.csv", "第 1 列 Item 有 1 格与客户端不同：1.1。第 1.1 行 CSV 是 '7'，客户端是 '6'")])
        self.assertEqual(self.damage(("chs", "Extra"), rows=[["1.1", 6], ["1.0", 5]]), [("error", "csv-damaged", "chs/Extra.csv", "行的顺序与客户端不同，从第 1.1 行开始")])

    def test_whole_rows_are_compared_when_the_generator_searches_them(self):
        titles, rows = self.files["chs", "Level"]
        self.files["chs", "Level"] = self.client["chs", "Level"] = ([*titles, "Quad:int64", "Other:int16"], [[*r, "-1, 2, 0, 258", 3] for r in rows])
        changed = [[*r[:2], "-1, 2, 0, 259" if r[0] == 101 else r[2], 4 if r[0] == 102 else 3] for r in self.files["chs", "Level"][1]]
        self.assertEqual(self.damage(("chs", "Level"), rows=changed), [])
        with mock.patch.dict(SMALL, Level=Sheet("坐标", {1: "Type:byte"}, listed=False, whole=True)):
            self.assertEqual(self.damage(("chs", "Level")), [])
            self.assertEqual([i[3] for i in self.damage(("chs", "Level"), rows=changed)], [
                "第 2 列 Quad 有 1 格与客户端不同：101。第 101 行 CSV 是 '-1, 2, 0, 259'，客户端是 '-1, 2, 0, 258'",
                "第 3 列 Other 有 1 格与客户端不同：102。第 102 行 CSV 是 '4'，客户端是 '3'"])

    def test_columns_must_match_the_client(self):
        titles, rows = self.files["chs", "Fate"]
        self.assertEqual(self.damage(("chs", "Fate"), [*titles, "New:byte"], [[*r, 0] for r in rows]), [("error", "csv-damaged", "chs/Fate.csv", "客户端有 3 列，CSV 有 4 列")])

    def test_unreadable_client_stops(self):
        def nothing(lang):
            raise ClientTextError(f"没有找到 {lang} 的客户端")

        for client in (nothing, lambda lang: {}, lambda lang: {path: raw[:40] for path, raw in self.pack(lang).items()}):
            self.assertEqual([i[:3] for i in self.compared(client)], [("error", "csv-client", f"{lang}/{name}.csv") for name, sheet in SMALL.items() for lang in sheet.langs])

    def test_reading_every_kind_of_cell(self):
        titles = ["B:byte", "C:single", "D:bit&04", "E:int16", "F:int32", "G:bool", "H:Row", "I:int64"]
        rows = [["3.0", 7, -1.5, 1, -2, -70000, 1, 3_000_000_000, "8, -1, 0, 1"], ["3.1", 0, 0.1, 0, 0, 0, 0, 0, "0, 0, 0, 0"], ["12.0", 1, 2.0, 1, 1, 1, 1, 1, "1, 0, 0, 0"]]
        sheet = ClientSheet(client_files("Mix", titles, rows), "Mix", "chs", range(1, 10))
        self.assertEqual((sheet.width, sheet.columns(None), sheet.columns(SINGLE), sheet.columns(TEXT)), (8, [1, 4, 5, 6, 7, 8, 3], [2], []))
        found = {key: values for key, *values in sheet.rows()}
        self.assertEqual(list(found), ["3.0", "3.1", "12.0"])
        self.assertEqual(found["3.0"], [["7", "-2", "-70000", "True", "3000000000", "8, -1, 0, 1", "True"], [-1.5], []])
        self.assertEqual(found["3.1"][0], ["0", "0", "0", "False", "0", "0, 0, 0, 0", "False"])
        with self.assertRaisesRegex(ValueError, "还没有核实过读法"):
            ClientSheet(client_files("Mix", ["A:str"], [["3.0", "甲"]]), "Mix", "chs", [1])
        unknown = {path: raw.replace(struct.pack(">HH", 6, 0), struct.pack(">HH", 8, 0)) for path, raw in client_files("Mix", ["A:int32"], [["3", 1]]).items()}
        with self.assertRaisesRegex(ValueError, "第 1 列的类型 8 还没有核实过读法"):
            ClientSheet(unknown, "Mix", "chs", [1])
        for text, value, same in (("0.1", found["3.1"][1][0], True), ("0.10001", found["3.1"][1][0], False), ("", 0.0, False), ("1e99", 1.0, False)):
            self.assertEqual(csv_inputs.same_single(text, value), same, (text, value))


class DeclarationTests(unittest.TestCase):
    def test_every_table_the_generator_reads_is_declared(self):
        all_names = (
            "build-gazetteer-lore",
            "cultural_geography_extractor",
            "hunt_rumours",
            "extract-local-assets",
            "quest_lore_matcher",
            "quest_speaker_resolver",
            "quest_sestring",
        )
        text = "".join((SCRIPTS / f"{name}.py").read_text("utf-8") for name in all_names)
        self.assertNotRegex(text, r"csv\.reader|\.csv\"\)?")
        used = (
            set(re.findall(r'load_multilang_sheet\(tables, "(\w+)"', text))
            | set(re.findall(r'\bsheet\("(\w+)"', text))
            | set(re.findall(r'sheets_cache\["(\w+)"\]', text))
            | set(re.findall(r'csv_tables\.read\("(\w+)"', text))
            | set(re.findall(r'load_multilang_by_col\(csv_tables, ko_tables, "(\w+)"', text))
        )
        for group in re.findall(r"for table in \(([^)]+)\):\s+cols, rows = csv_tables\.read\(table,", text):
            used |= set(re.findall(r'"(\w+)"', group))
        self.assertGreater(len(used), 55)
        self.assertEqual(used - SHEETS.keys(), set())
        # 声明了却没有任何地方读取的表，说明这份清单过时了
        self.assertEqual([name for name in SHEETS if f'"{name}"' not in text], [])
        for sheet in re.findall(r'load_multilang_sheet\(tables, "(\w+)"\)', text):
            self.assertEqual(SHEETS[sheet].langs, LANGS, sheet)
        for sheet in re.findall(r'load_multilang_by_col\(csv_tables, ko_tables, "(\w+)"', text):
            self.assertEqual(SHEETS[sheet].langs, LANGS, sheet)

    def test_columns_are_found_by_declared_position(self):
        """生成脚本按名字取的每一列都要在 SHEETS 里写明，并且不从文件的表头里找。"""
        seen = 0
        for name in (
            "build-gazetteer-lore",
            "cultural_geography_extractor",
            "extract-local-assets",
            "quest_lore_matcher",
            "quest_speaker_resolver",
            "quest_sestring",
        ):
            text = (SCRIPTS / f"{name}.py").read_text("utf-8")
            self.assertNotRegex(text, r"\.index\(\"|enumerate\(\w*(hdr|header)")
            owners = (
                {variable: sheet for variable, sheet in re.findall(r'(\w+), \w+ = load_multilang_sheet\(tables, "(\w+)"', text)}
                | dict(re.findall(r'(\w+) = headers_cache\["(\w+)"\]\n', text))
                | {variable: sheet for variable, sheet in re.findall(r'(\w+), \w+ = csv_tables\.read\("(\w+)"', text) if not variable.startswith("_")}
            )
            used = (
                [(sheet, title) for variable, sheet in owners.items() for title in re.findall(rf'\b{variable}\["([^"]+)"\]', text)]
                + re.findall(r'headers_cache\["(\w+)"\]\["([^"]+)"\]', text)
                + [(sheet, col) for sheet, col in re.findall(r'load_multilang_by_col\(csv_tables, ko_tables, "(\w+)", "(\w+)"', text)]
            )
            seen += len(used)
            for sheet, title in used:
                self.assertIn(title, columns_of(SHEETS[sheet]), (name, sheet, title))
        self.assertGreater(seen, 70)
        table = csv_inputs.CsvTables()
        table.tables["Level", BASE] = Table(["#", "Z", "X", "X"], ["int32"] * 4, {"1": ["1", "2", "3", "4"]})
        self.assertEqual(table.read("Level", BASE), ({"Type": 6, "Object": 7, "Map": 8, "X": 1, "Z": 3}, {"1": ["1", "2", "3", "4"]}))

    def test_real_headers_reject_every_mixup(self):
        """用登记的真实表头：每个没用到的列改成用到的列名，或与用到的列互换，都要停。空表头不受影响。"""
        files, tried, blank = load_registry()["files"], 0, 0
        for name, sheet in SHEETS.items():
            titles = [title.rsplit(":", 1) for title in files[f"{BASE}/{name}.csv"]["header"]]
            table = Table(["#", *(title[0] for title in titles)], ["int32", *(title[1] for title in titles)], {})
            check_header(table, sheet)
            blank += table.header.count("")
            declared = {**sheet.filled, **sheet.other}
            self.assertEqual(len(columns_of(sheet)), sum(not title.startswith(":") for title in declared.values()), name)
            # “第几件物品”这样成排的列，每十列取一列
            names = list(columns_of(sheet).items())
            for title, column in names[::10] if len(names) > 20 else names:
                for other in range(1, len(table.header)):
                    if other == column:
                        continue
                    kept = table.header[other]
                    table.header[other] = title
                    with self.assertRaisesRegex(CsvError, "都叫" if other not in declared else ""):
                        check_header(table, sheet)
                    if kept:
                        table.header[column] = kept
                        with self.assertRaisesRegex(CsvError, f"第 {column} 列应为"):
                            check_header(table, sheet)
                    table.header[column], table.header[other] = title, kept
                    tried += 1
            check_header(table, sheet)
        self.assertGreater(tried, 2000)
        self.assertGreater(blank, 100)

    def test_undeclared_table_is_not_read_as_empty(self):
        with self.assertRaisesRegex(KeyError, "没有在 csv_inputs.SHEETS 里写明"):
            csv_inputs.CsvTables().read("Fate", "ko")

    def test_registry_covers_every_table(self):
        files = load_registry()["files"]
        self.assertEqual(files.keys(), {f"{lang}/{name}.csv" for name, sheet in SHEETS.items() for lang in sheet.langs})
        known = registered(load_registry())
        for name, sheet in SHEETS.items():
            texts = [f"{c} {t.split(':')[0]}".strip() for c, t in sheet.filled.items() if t.endswith(":str")]
            for lang in sheet.langs:
                for column in ("行", *texts):
                    self.assertTrue(known[f"{lang}/{name}.csv", column], (lang, name, column))

    def test_every_file_and_column_is_guarded(self):
        """每张表各自缺失、每个登记的列各自清空，都要被发现。"""
        files = {}
        for name, sheet in SHEETS.items():
            columns = {**sheet.filled, **sheet.other}
            titles = [columns.get(i, ":byte") for i in range(1, max(columns, default=1) + 1)]
            for lang in sheet.langs:
                files[lang, name] = (titles, [[k, *(f"{lang}{k}" if title.endswith(":str") else k for title in titles)] for k in range(1, 4)])
        with tempfile.TemporaryDirectory() as folder:
            snapshot = Snapshot(folder, files)
            tables, issues = load_tables(snapshot.root)
            self.assertEqual(issues, [])
            shutil.rmtree(snapshot.root)
            missing = {i["id"]: i["level"] for i in load_tables(snapshot.root)[1]}
        self.assertEqual(missing, {f"{lang}/{name}.csv": "error" if SHEETS[name].required else "warning" for lang, name in files})
        real = csv_inputs.REGISTRY
        with tempfile.TemporaryDirectory() as folder:
            csv_inputs.REGISTRY = Path(folder) / "registry.json"
            try:
                write_registry(tables, {"files": {}}, "x")
                registry = load_registry()
            finally:
                csv_inputs.REGISTRY = real
        self.assertEqual(compare(tables, registry), [])
        for (name, lang), table in tables.tables.items():
            for column, title in SHEETS[name].filled.items():
                if lang != BASE and not title.endswith(":str"):
                    continue
                kept = table.rows["2"][column]
                table.rows["2"][column] = ""
                found = [c for c in csv_inputs.compare(tables, registry, {name: SHEETS[name]}) if c["code"] == "csv-lost"]
                table.rows["2"][column] = kept
                self.assertEqual([c["id"] for c in found], [f"{lang}/{name}.csv"], (name, column))


class RealSnapshotTests(unittest.TestCase):
    """本机有客户端快照时，用真实文件核对，并实际运行生成脚本。"""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(SCRIPTS))
        from importlib.machinery import SourceFileLoader

        generator = SourceFileLoader("_generator", str(SCRIPTS / "build-gazetteer-lore.py")).load_module()
        try:
            cls.root = generator.discover_wb_csv_root(ROOT)
        except (OSError, ValueError, KeyError):
            raise unittest.SkipTest("本机没有客户端快照") from None

    def test_real_tables_equal_the_client(self):
        """导出工具原样写出客户端的每一格。逐表改一格、换一次行序，都要准确指出位置。"""
        from importlib.machinery import SourceFileLoader

        paths = SourceFileLoader("_paths", str(SCRIPTS / "extract-local-assets.py")).load_module().discover_paths(ROOT)
        names = ("Fate", "MYCWarResultNotebook", "MountTransient", "WeatherRate", "SatisfactionSupply", "MJIItemPouch", "ExportedGatheringPoint", "Map", "TerritoryType", "FishingSpot", "CustomTalk", "TripleTriadCard")
        sheets = {name: SHEETS[name] for name in names}
        tables, issues = load_tables(self.root, sheets)
        self.assertEqual(issues, [])
        pack = csv_inputs.ClientText(*paths[:2]).pack
        self.assertEqual(check_client(tables, pack, sheets), [])
        cells = {("FishingSpot", 10): "1000", ("WeatherRate", 2): "7", ("SatisfactionSupply", 3): "1", ("ExportedGatheringPoint", 1): "0.5", ("Map", 9): "-1", ("CustomTalk", 20): "77", ("TripleTriadCard", 2): "9",
                 ("Fate", 1): "斑纹虾虎", ("MYCWarResultNotebook", 11): "蝲蛄"}
        expected = []
        for (name, column), value in cells.items():
            table = tables.tables[name, BASE]
            key = list(table.rows)[len(table.rows) // 2]
            self.assertNotEqual(table.rows[key][column], value, name)
            table.rows[key][column] = value
            expected.append((f"chs/{name}.csv", f"第 {column} 列", f"第 {key} 行 CSV 是 {value!r}，"))
        found = [i for i in check_client(tables, pack, sheets) if i["level"] == "error"]
        self.assertEqual(len(found), len(expected), found)
        for name, column, cell in expected:
            detail = next(i["detail"] for i in found if i["id"] == name)
            self.assertTrue(detail.startswith(column + " ") and cell in detail and "有 1 格" in detail, detail)

    def test_generator_stops_before_writing(self):
        """缺中文临危受命、缺日文临危受命、缺探索笔记，以前都会照常写入。"""
        gone = {"chs/Fate.csv", "ja/Fate.csv", "chs/Adventure.csv"}
        with tempfile.TemporaryDirectory() as folder:
            repo, workbench = Path(folder) / "repo", Path(folder) / "FF14DataWorkbench/data"
            shutil.copytree(SCRIPTS, repo / "scripts/chronicle", ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copytree(DATA, repo / "src/lib/chronicle/data")
            seed = Path("local-assets/chronicle/seed/eorzea-atlas-ready.jsonl")
            if not (ROOT / seed).is_file():
                self.skipTest("本机没有百科种子")
            (repo / seed).parent.mkdir(parents=True)
            shutil.copyfile(ROOT / seed, repo / seed)
            target = workbench / "snapshots/x"
            for name, sheet in SHEETS.items():
                for lang in sheet.langs:
                    if f"{lang}/{name}.csv" not in gone:
                        (target / "csv" / lang).mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(self.root / lang / f"{name}.csv", target / "csv" / lang / f"{name}.csv")
            shutil.copyfile(self.root.parent / csv_inputs.MANIFEST, target / csv_inputs.MANIFEST)
            (workbench / "current.json").write_text('{"snapshot": "x"}', "utf-8")

            def snapshot():
                return {p.relative_to(repo).as_posix(): p.read_bytes() for p in repo.rglob("*") if p.is_file() and "__pycache__" not in p.parts}

            before = snapshot()
            run = subprocess.run([sys.executable, "-W", "ignore", "scripts/chronicle/build-gazetteer-lore.py"], cwd=repo,
                                 capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
            self.assertNotEqual(run.returncode, 0)
            self.assertEqual(set(re.findall(r"! csv-missing (\S+)", run.stdout)), gone, run.stdout + run.stderr)
            self.assertIn("输入有 3 处损坏，未写入任何文件", run.stderr)
            self.assertEqual(snapshot(), before)

    def test_quest_extractor_stops_before_writing_on_resigned_bad_headers(self):
        """即使重新生成 csv-manifest.json，Quest.csv 同类型列换位或同名列也必须在写任何输出文件前中止。"""
        with tempfile.TemporaryDirectory() as folder:
            repo, workbench = Path(folder) / "repo", Path(folder) / "FF14DataWorkbench"
            shutil.copytree(SCRIPTS, repo / "scripts/chronicle", ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copytree(DATA, repo / "src/lib/chronicle/data")
            workbench.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.root.parents[3] / "sources.json", workbench / "sources.json")
            # 复制 ff14android 空目录骨架以满足 discover_paths
            (Path(folder) / "ff14android/data/imports/datamining").mkdir(parents=True, exist_ok=True)

            target = workbench / "data/snapshots/x"
            for name, sheet in SHEETS.items():
                for lang in sheet.langs:
                    src = self.root / lang / f"{name}.csv"
                    if src.is_file():
                        (target / "csv" / lang).mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(src, target / "csv" / lang / f"{name}.csv")

            # 在 chs/Quest.csv 中对两个同类型 :Row 列（第 40 列 Issuer{Start} 与第 43 列 Target{End}）做列数不变的同类型换位，并重新签发 csv-manifest.json
            q_path = target / "csv/chs/Quest.csv"
            q_lines = q_path.read_text("utf-8-sig").splitlines(keepends=True)
            hdr_cells = next(csv.reader([q_lines[1]]))
            hdr_cells[40], hdr_cells[43] = hdr_cells[43], hdr_cells[40]
            buf = io.StringIO()
            csv.writer(buf, lineterminator="\r\n").writerow(hdr_cells)
            q_lines[1] = buf.getvalue()
            q_path.write_bytes(("\ufeff" + "".join(q_lines)).encode("utf-8"))

            listing = {}
            for path in (target / "csv").glob("*/*.csv"):
                listing.setdefault(path.parent.name, []).append(
                    {"sheet": path.stem, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                )
            (target / csv_inputs.MANIFEST).write_text(
                json.dumps({"locales": [{"locale": k, "sheets": v} for k, v in listing.items()]}),
                "utf-8",
            )
            (workbench / "data/current.json").write_text('{"snapshot": "x"}', "utf-8")

            def snapshot():
                return {
                    p.relative_to(repo).as_posix(): p.read_bytes()
                    for p in repo.rglob("*")
                    if p.is_file() and "__pycache__" not in p.parts
                }

            before = snapshot()
            run = subprocess.run(
                [sys.executable, "-W", "ignore", "scripts/chronicle/extract-local-assets.py", "--skip-images"],
                cwd=repo,
                capture_output=True,
                text=True,
                encoding="utf-8",
                env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            )
            self.assertNotEqual(run.returncode, 0)
            self.assertIn("! csv-header chs/Quest.csv", run.stdout)
            self.assertIn("第 40 列应为 Issuer{Start}:Row，实际为 Target{End}:Row", run.stdout)
            self.assertIn("未写入任何文件", run.stderr)
            self.assertEqual(snapshot(), before)


class QuestGeneratorHeaderGuardTests(unittest.TestCase):
    """任务生成相关表（Quest / EventItem / MapMarker / Journal* / LoadingImage / ko 可选表）专项表头与关联异常测试。"""

    QUEST_SUBSET = {
        name: SHEETS[name]
        for name in (
            "Quest",
            "PlaceName",
            "Level",
            "Map",
            "MapMarker",
            "Aetheryte",
            "LoadingImage",
            "JournalSection",
            "JournalCategory",
            "JournalGenre",
            "ENpcResident",
            "ENpcBase",
            "CustomTalk",
            "EObjName",
            "EventItem",
            "Race",
            "Tribe",
            "BeastTribe",
        )
    }

    def _valid_files(self):
        files = {}
        for name, sheet in self.QUEST_SUBSET.items():
            columns = {**sheet.filled, **sheet.other}
            width = max(columns, default=1)
            titles = [columns.get(i, ":byte") for i in range(1, width + 1)]
            for lang in sheet.langs:
                if name == "MapMarker":
                    rows = [["1.0", *(f"{lang}{c}" if t.endswith(":str") else 1 for c, t in enumerate(titles, 1))]]
                else:
                    row1 = [1]
                    for col_i, title in enumerate(titles, 1):
                        if title.endswith(":str"):
                            row1.append(f"{lang}_{name}_{col_i}")
                        elif name == "Quest" and col_i in (10, 12, 13):
                            row1.append(0)
                        elif name == "ENpcBase" and 3 <= col_i <= 34:
                            row1.append(0)
                        else:
                            row1.append(1)
                    rows = [row1]
                    if name == "JournalCategory":
                        # 覆盖客户端第 0 行未分类哨兵 JournalSection=255
                        rows.append([0, "无效分类", 0, 0, 255])
                files[lang, name] = (titles, rows)
        return files

    def test_valid_quest_subset_including_unnamed_columns_passes(self):
        with tempfile.TemporaryDirectory() as folder:
            snap = Snapshot(folder, self._valid_files())
            tables, issues = load_tables(snap.root, self.QUEST_SUBSET)
            self.assertEqual(issues, [])
            # Quest 尾部合法未命名列 1642/1643/1649/1651 与 LoadingImage 未命名第 1 列均正常通过，且不进入按名列字典
            q_cols, q_rows = tables.read("Quest", BASE)
            self.assertNotIn("", q_cols)
            self.assertEqual(q_rows["1"][csv_inputs.QUEST_TAIL_COLUMNS["PlaceName"]], "1")
            li_cols, li_rows = tables.read("LoadingImage", BASE)
            self.assertEqual(li_cols, {})
            self.assertEqual(li_rows["1"][csv_inputs.LOADING_IMAGE_FILE_COLUMN], "chs_LoadingImage_1")

    def test_duplicate_nonempty_headers_and_prepended_or_appended_same_name_rejected_even_when_resigned(self):
        files = self._valid_files()
        with tempfile.TemporaryDirectory() as folder:
            snap = Snapshot(folder, files)
            q_titles, q_rows = files[BASE, "Quest"]
            # 1) 前置同名列：闲置第 3 列被贴成 Name（与第 1 列重名），即使重新签发 csv-manifest.json 也必须报错
            dup_front = list(q_titles)
            dup_front[2] = "Name:byte"
            snap.put(BASE, "Quest", encode(dup_front, q_rows))
            snap.sign()
            issues = load_tables(snap.root, self.QUEST_SUBSET)[1]
            self.assertEqual([(i["code"], i["id"]) for i in issues], [("csv-header", "chs/Quest.csv")])
            self.assertIn("第 1、3 列都叫 Name", issues[0]["detail"])

            # 2) 后置同名列：尾部无名列 1650 被贴成 Issuer{Location}（与第 41 列重名）
            dup_back = list(q_titles)
            dup_back[1649] = "Issuer{Location}:byte"
            snap.put(BASE, "Quest", encode(dup_back, q_rows))
            snap.sign()
            issues = load_tables(snap.root, self.QUEST_SUBSET)[1]
            self.assertEqual([(i["code"], i["id"]) for i in issues], [("csv-header", "chs/Quest.csv")])
            self.assertIn("第 41、1650 列都叫 Issuer{Location}", issues[0]["detail"])

            # 3) EventItem 前置/后置同名列（Singular 与 Name 之外再多一个 Name）
            snap.put(BASE, "Quest", encode(q_titles, q_rows))
            ei_titles, ei_rows = files["ja", "EventItem"]
            ei_dup = list(ei_titles)
            ei_dup[2] = "Name:byte"
            snap.put("ja", "EventItem", encode(ei_dup, ei_rows))
            snap.sign()
            issues = load_tables(snap.root, self.QUEST_SUBSET)[1]
            self.assertEqual([(i["code"], i["id"]) for i in issues], [("csv-header", "ja/EventItem.csv")])
            self.assertIn("第 3、10 列都叫 Name", issues[0]["detail"])

            # 4) 可选附加语言目录 ko/PlaceName.csv 出现同名列同样拒绝
            ko_dir = Path(folder) / "ko"
            ko_dir.mkdir()
            (ko_dir / "PlaceName.csv").write_bytes(encode(["Name:str", "Name:str"], [[1, "림사", "로민사"]]))
            _, ko_issues = csv_inputs.load_optional_locale_tables(ko_dir, ("PlaceName",), self.QUEST_SUBSET)
            self.assertEqual([(i["code"], i["id"]) for i in ko_issues], [("csv-header", "ko/PlaceName.csv")])

    def test_same_count_same_type_column_transposition_rejected_even_when_resigned(self):
        files = self._valid_files()
        cases = (
            # (表名, 互换列 1-based, 期望报错列)
            ("Quest", 40, 43, "Issuer{Start}:Row", "Target{End}:Row"),
            ("Quest", 10, 12, "PreviousQuest[0]:Quest", "PreviousQuest[2]:Quest"),
            ("Quest", 51, 52, "Script{Instruction}[0]:str", "Script{Instruction}[1]:str"),
            ("MapMarker", 1, 2, "X:int16", "Y:int16"),
            ("Level", 1, 3, "X:single", "Z:single"),
            ("Aetheryte", 9, 10, "PlaceName:PlaceName", "AethernetName:PlaceName"),
            ("EventItem", 1, 10, "Singular:str", "Name:str"),
        )
        with tempfile.TemporaryDirectory() as folder:
            snap = Snapshot(folder, files)
            for sheet_name, col_a, col_b, exp_a, exp_b in cases:
                titles, rows = files[BASE, sheet_name]
                swapped = list(titles)
                swapped[col_a - 1], swapped[col_b - 1] = swapped[col_b - 1], swapped[col_a - 1]
                snap.put(BASE, sheet_name, encode(swapped, rows))
                snap.sign()
                issues = load_tables(snap.root, self.QUEST_SUBSET)[1]
                self.assertEqual([(i["code"], i["id"]) for i in issues], [("csv-header", f"chs/{sheet_name}.csv")], sheet_name)
                self.assertIn(f"第 {col_a} 列应为 {exp_a}，实际为 {exp_b}", issues[0]["detail"])
                snap.put(BASE, sheet_name, encode(titles, rows))
                snap.sign()

    def test_unnamed_column_type_or_name_pollution_rejected(self):
        files = self._valid_files()
        with tempfile.TemporaryDirectory() as folder:
            snap = Snapshot(folder, files)
            q_titles, q_rows = files[BASE, "Quest"]
            for bad_idx, bad_title, expected in (
                (1642, ":uint32", "第 1642 列应为 :uint16，实际为 :uint32"),
                (1643, "JournalGenre:uint32", "第 1643 列应为 :uint32，实际为 JournalGenre:uint32"),
            ):
                mutated = list(q_titles)
                mutated[bad_idx - 1] = bad_title
                snap.put(BASE, "Quest", encode(mutated, q_rows))
                snap.sign()
                issues = load_tables(snap.root, self.QUEST_SUBSET)[1]
                self.assertEqual([(i["code"], i["id"]) for i in issues], [("csv-header", "chs/Quest.csv")])
                self.assertIn(expected, issues[0]["detail"])

    def test_missing_required_columns_tables_or_links_stop_even_with_confirm_code(self):
        files = self._valid_files()
        with tempfile.TemporaryDirectory() as folder:
            snap = Snapshot(folder, files)
            # 1) 缺少必需列（Quest 尾部被截断到 1600 列）
            q_titles, q_rows = files[BASE, "Quest"]
            snap.put(BASE, "Quest", encode(q_titles[:1600], [r[:1601] for r in q_rows]))
            snap.sign()
            issues = load_tables(snap.root, self.QUEST_SUBSET)[1]
            self.assertEqual([(i["code"], i["id"]) for i in issues], [("csv-header", "chs/Quest.csv")])
            self.assertIn("第 1642 列应为 :uint16，实际为 没有这一列", issues[0]["detail"])
            snap.put(BASE, "Quest", encode(q_titles, q_rows))

            # 2) 缺少必需表（ja/Quest.csv 与 chs/JournalGenre.csv）
            (snap.root / "ja/Quest.csv").unlink()
            (snap.root / "chs/JournalGenre.csv").unlink()
            snap.sign()
            issues = load_tables(snap.root, self.QUEST_SUBSET)[1]
            self.assertEqual(
                {(i["code"], i["id"]) for i in issues},
                {("csv-missing", "ja/Quest.csv"), ("csv-missing", "chs/JournalGenre.csv")},
            )
            snap.put("ja", "Quest", encode(*files["ja", "Quest"]))
            snap.put(BASE, "JournalGenre", encode(*files[BASE, "JournalGenre"]))

            # 3) 跨表外键关联缺失（Quest:41->Level、Quest:1642->PlaceName、Quest:1643->JournalGenre、Quest:10->Quest）
            bad_q_row = list(q_rows[0])
            bad_q_row[10] = 99999
            bad_q_row[41] = 88888
            bad_q_row[1642] = 77777
            bad_q_row[1643] = 66666
            snap.put(BASE, "Quest", encode(q_titles, [bad_q_row]))
            snap.sign()
            tables, issues = load_tables(snap.root, self.QUEST_SUBSET)
            self.assertEqual(
                {(i["code"], i["id"]) for i in issues},
                {
                    ("csv-link", "chs/Quest.csv"),
                    ("csv-link", "chs/Level.csv"),
                    ("csv-link", "chs/PlaceName.csv"),
                    ("csv-link", "chs/JournalGenre.csv"),
                },
            )
            code = confirm_code([], tables, {"files": {}}, "x", self.QUEST_SUBSET)
            with self.assertRaisesRegex(SystemExit, "确认码不能放行"):
                review(issues, [], code, code)


if __name__ == "__main__":
    unittest.main()
