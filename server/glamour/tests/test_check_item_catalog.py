import contextlib
import gc
import hashlib
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "tools" / "check_item_catalog.py"
sys.path.insert(0, str(TOOL.parent))

from check_item_catalog import CatalogError, check_item_catalog, expected_schema  # noqa: E402
from item_catalog import write_item_catalog  # noqa: E402


def names(value):
    return {"zh": value, "en": value}


def item(item_id, name, **extra):
    return {"item_id": item_id, "icon": 20000 + item_id, "names": names(name), **extra}


# Enough rows to spread the tables over many pages, so that damage lands on real data.
ITEMS = [
    item(2, "火之碎晶"),
    item(9, "测试书架", is_furniture=True),
    item(12, "测试长袍", equip_slot_category=4),
    *(item(number, f"测试物品{number}") for number in range(100, 3000)),
]
MOUNTS = [{"mount_id": 1, "icon": 4001, "names": names("陆行鸟")}]


class CheckItemCatalogTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.addCleanup(gc.collect)  # Windows cannot delete a database that is still open.
        self.path = Path(directory.name) / "item_catalog.sqlite3"

    def build(self, items=ITEMS, mounts=MOUNTS):
        write_item_catalog(self.path, items, {}, mounts)

    def execute(self, *statements):
        with contextlib.closing(sqlite3.connect(self.path)) as connection:
            for statement in statements:
                connection.execute(statement)
            connection.commit()

    def assert_rejected(self, message):
        with self.assertRaisesRegex(CatalogError, message):
            check_item_catalog(self.path)

    def test_valid_catalog_passes_without_touching_the_file(self):
        self.build()
        before = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.assertEqual(check_item_catalog(self.path), {"items": len(ITEMS), "mounts": 1})
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(), before)
        self.assertEqual([entry.name for entry in self.path.parent.iterdir()], [self.path.name])

    def test_missing_file(self):
        self.assert_rejected("file is missing")
        self.assertFalse(self.path.exists(), "a read-only check must not create the database")

    def test_empty_file(self):
        self.path.write_bytes(b"")
        self.assert_rejected("file is empty")

    def test_forged_header(self):
        self.path.write_bytes(b"SQLite format 3\0")
        self.assert_rejected("SQLite cannot read it")
        self.path.write_bytes(b"SQLite format 3\0" + b"<html>not a database</html>" * 500)
        self.assert_rejected("SQLite cannot read it")

    def test_damaged_pages(self):
        self.build()
        data = bytearray(self.path.read_bytes())
        middle = len(data) // 2 // 4096 * 4096
        data[middle:middle + 8192] = b"\xff" * 8192
        self.path.write_bytes(data)
        self.assert_rejected("corrupt|SQLite cannot read it")

    def test_truncated_file(self):
        self.build()
        data = self.path.read_bytes()
        self.path.write_bytes(data[: len(data) // 2 // 4096 * 4096])
        self.assert_rejected("corrupt|SQLite cannot read it")

    def test_each_required_table(self):
        tables = sorted(expected_schema())
        self.assertEqual(tables, ["item_names", "items", "metadata", "mount_names", "mounts"])
        for table in tables:
            with self.subTest(table=table):
                self.build()
                self.execute(f"DROP TABLE {table}")
                self.assert_rejected(f"missing table {table}$")

    def test_missing_column(self):
        self.build()
        self.execute("ALTER TABLE items RENAME COLUMN dye_count TO dyes")
        self.assert_rejected("table items is missing dye_count")

    def test_unexpected_schema_version(self):
        self.build()
        self.execute("UPDATE metadata SET value = '2' WHERE key = 'schema_version'")
        self.assert_rejected("schema version is 2, expected 3")

    def test_catalog_without_searchable_records(self):
        self.build(items=[], mounts=[])
        self.assert_rejected("no searchable zh records in category all")
        self.build(mounts=[])
        self.assert_rejected("no searchable zh records in category mount")

    def test_catalog_without_furniture(self):
        self.build()
        self.execute("UPDATE items SET is_furniture = 0")
        self.assert_rejected("no searchable zh records in category furniture")

    def test_record_that_the_search_cannot_find(self):
        # Names must be stored case-folded. The tables are intact here, only the search fails.
        self.build()
        self.execute("UPDATE item_names SET search_name = 'ÄÖ' WHERE item_id = 2")
        self.assert_rejected("search in category all did not return record 2")

    def test_command_line(self):
        self.build()
        run = lambda: subprocess.run(  # noqa: E731
            [sys.executable, "-I", "-B", str(TOOL), str(self.path)], capture_output=True, text=True
        )
        result = run()
        self.assertEqual((result.returncode, result.stdout.strip()), (0, f"OK {len(ITEMS)} items, 1 mounts"))
        self.path.unlink()
        result = run()
        self.assertEqual((result.returncode, result.stdout, result.stderr.strip()), (1, "", "file is missing"))


if __name__ == "__main__":
    unittest.main()
