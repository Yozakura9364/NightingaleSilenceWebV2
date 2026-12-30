"""Read-only check that item_catalog.sqlite3 can actually serve the item search.

The file is git-ignored, so a release packaged from a clean checkout silently loses it and
/api/search-catalog-items answers 503. Usage:

    python server/glamour/tools/check_item_catalog.py [path/to/item_catalog.sqlite3]

The expected schema comes from write_item_catalog() and the queries run through ItemCatalog,
so this check cannot drift from what the server uses.
"""

import argparse
import contextlib
import sqlite3
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Set


SERVER_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVER_DIR))

from item_catalog import SCHEMA_VERSION, ItemCatalog, write_item_catalog  # noqa: E402


DEFAULT_PATH = SERVER_DIR / "data" / "item_catalog.sqlite3"
PROBE_LOCALE = "zh"
ITEM_PROBE = """
    SELECT items.item_id AS id, search_name FROM items
    JOIN item_names ON item_names.item_id = items.item_id
    WHERE locale = ? AND search_name GLOB '*[^0-9]*' {condition}
    ORDER BY items.item_id LIMIT 1
"""
# One probe per catalog-backed search category: (SQL that picks a real record, expected category).
PROBES = {
    "all": ITEM_PROBE.format(condition=""),
    "other": ITEM_PROBE.format(condition="AND equip_slot_category = 0 AND is_furniture = 0"),
    "furniture": ITEM_PROBE.format(condition="AND is_furniture = 1"),
    "mount": """
        SELECT mounts.mount_id AS id, search_name FROM mounts
        JOIN mount_names ON mount_names.mount_id = mounts.mount_id
        WHERE locale = ? AND search_name GLOB '*[^0-9]*'
        ORDER BY mounts.mount_id LIMIT 1
    """,
}


class CatalogError(Exception):
    """The catalog cannot serve the item search."""


def open_read_only(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    return connection


def read_schema(connection: sqlite3.Connection) -> Dict[str, Set[str]]:
    tables = connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    return {
        table["name"]: {
            column["name"]
            for column in connection.execute("SELECT name FROM pragma_table_info(?)", (table["name"],))
        }
        for table in tables
    }


def expected_schema() -> Dict[str, Set[str]]:
    with tempfile.TemporaryDirectory() as directory:
        reference = Path(directory) / "reference.sqlite3"
        write_item_catalog(reference, [], {})
        with contextlib.closing(open_read_only(reference)) as connection:
            return read_schema(connection)


def check_schema(connection: sqlite3.Connection) -> None:
    actual = read_schema(connection)
    problems: List[str] = []
    for table, columns in sorted(expected_schema().items()):
        if table not in actual:
            problems.append(f"missing table {table}")
        elif columns - actual[table]:
            problems.append(f"table {table} is missing {', '.join(sorted(columns - actual[table]))}")
    if problems:
        raise CatalogError("; ".join(problems))

    row = connection.execute("SELECT value FROM metadata WHERE key = 'schema_version'").fetchone()
    version = row["value"] if row else None
    if version != str(SCHEMA_VERSION):
        raise CatalogError(f"schema version is {version}, expected {SCHEMA_VERSION}")


def check_search(connection: sqlite3.Connection, path: Path) -> None:
    catalog = ItemCatalog(path)
    for category, sql in PROBES.items():
        probe = connection.execute(sql, (PROBE_LOCALE,)).fetchone()
        if probe is None:
            raise CatalogError(f"no searchable {PROBE_LOCALE} records in category {category}")
        # The lowest matching ID ranks first on an exact name, so the answer is known in advance.
        for query in (str(probe["id"]), probe["search_name"]):
            results = catalog.search(query, PROBE_LOCALE, 1, category=category)
            if [result["key"] for result in results] != [probe["id"]]:
                raise CatalogError(f"search in category {category} did not return record {probe['id']}")


def check_item_catalog(path: Path) -> Dict[str, int]:
    if not path.is_file():
        raise CatalogError("file is missing")
    if path.stat().st_size == 0:
        raise CatalogError("file is empty")
    try:
        with contextlib.closing(open_read_only(path)) as connection:
            findings = [row[0] for row in connection.execute("PRAGMA integrity_check(3)")]
            if findings != ["ok"]:
                raise CatalogError(f"database is corrupt: {'; '.join(findings)}")
            check_schema(connection)
            check_search(connection, path)
            return {
                table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                for table in ("items", "mounts")
            }
    except sqlite3.Error as error:
        raise CatalogError(f"SQLite cannot read it: {error}") from error


def main() -> int:
    parser = argparse.ArgumentParser(description="Check that item_catalog.sqlite3 can serve the item search.")
    parser.add_argument("path", nargs="?", type=Path, default=DEFAULT_PATH)
    args = parser.parse_args()
    try:
        counts = check_item_catalog(args.path)
    except CatalogError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"OK {counts['items']} items, {counts['mounts']} mounts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
