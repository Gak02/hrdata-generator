"""Check editorial answers against the site's own generated downloads."""

import csv
import math
import re
import sqlite3
from contextlib import closing
from io import TextIOWrapper
from itertools import count
from pathlib import Path
from zipfile import ZipFile

from openpyxl import load_workbook

_TABLES = (
    "Employee_Master",
    "Monthly_Snapshot",
    "Organization",
    "Compensation",
    "Performance",
    "Engagement",
    "Recruitment",
    "Resignation",
)
_NUMERIC = {"salary", "engagement_score", "bonus_amount"}
_FUNCTIONS = {
    "count",
    "sum",
    "avg",
    "min",
    "max",
    "round",
    "abs",
    "coalesce",
    "nullif",
    "substr",
    "substring",
    "length",
    "lower",
    "upper",
    "trim",
    "lag",
    "lead",
}


def _load(db, empty, kind, path):
    columns = {}

    def insert(table, rows):
        header = next(rows)
        if not all(re.fullmatch("[a-z][a-z0-9_]*", name) for name in header):
            raise ValueError("Invalid download header")
        columns[table.lower()] = set(header)
        fields = ", ".join(
            f'"{name}" {"REAL" if name in _NUMERIC else "TEXT"}' for name in header
        )
        for connection in (db, empty):
            connection.execute(f'CREATE TABLE "{table}" ({fields})')
        placeholders = ", ".join("?" for _ in header)
        # Excel stores the booleans natively. Match the CSV spellings in SQL.
        db.executemany(
            f'INSERT INTO "{table}" VALUES ({placeholders})',
            (tuple(None if v in (None, "") else str(v) for v in row) for row in rows),
        )

    if kind == "csv":
        with path.open(encoding="utf-8-sig", newline="") as stream:
            insert("Roster", csv.reader(stream))
    elif kind == "xlsx":
        with closing(load_workbook(path, read_only=True, data_only=True)) as book:
            if len(book.worksheets) != 1:
                raise ValueError("Expected one roster sheet")
            insert("Roster", book.active.values)
    else:
        with ZipFile(path) as archive:
            for table in _TABLES:
                with archive.open(f"{table}.csv") as stream:
                    insert(
                        table, csv.reader(TextIOWrapper(stream, encoding="utf-8-sig"))
                    )
    return columns


def _check(db, empty, query, expected, files):
    columns = _load(db, empty, *next(iter(files.items())))
    # Bound even a Cartesian product that only returns a single count.
    ticks = count()
    reads = set()

    def authorize(action, first, second, database, source):
        if action == sqlite3.SQLITE_SELECT:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_FUNCTION and second.lower() in _FUNCTIONS:
            return sqlite3.SQLITE_OK
        # SQLite reports an empty column for COUNT(*).
        if (
            action == sqlite3.SQLITE_READ
            and first.lower() in columns
            and (not second or second in columns[first.lower()])
        ):
            reads.add(first)
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY

    for connection in (db, empty):
        connection.execute("PRAGMA temp_store = MEMORY")
        connection.execute("PRAGMA query_only = ON")
        connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 65536)
        connection.setlimit(sqlite3.SQLITE_LIMIT_EXPR_DEPTH, 50)
        connection.set_progress_handler(lambda: next(ticks) >= 2000, 1000)
        connection.set_authorizer(authorize)
    # MAX(a,b) and MIN(a,b) are scalar functions in SQLite. Check for a
    # real aggregate operation, including the optimized COUNT(*) plan.
    operations = {row[1] for row in db.execute("EXPLAIN " + query)}
    if not reads or not operations.intersection({"AggStep", "Count"}):
        raise ValueError("Expected an aggregate over the supplied data")
    cursor = db.execute(query)
    names = [field[0] for field in cursor.description]
    rows = cursor.fetchmany(2)
    if len(rows) != 1 or len(names) != len(expected) or set(names) != set(expected):
        raise ValueError("Expected a single row with matching named columns")
    # A literal can hide next to a real aggregate. Require meaningful metrics
    # that change when the same query runs against empty copies of the tables.
    baseline = empty.execute(query).fetchone()
    if baseline and any(a == b for a, b in zip(rows[0], baseline)):
        raise ValueError("A metric was unchanged without data")
    for name, value in zip(names, rows[0]):
        target = expected[name]
        if not _number(value) or not (
            value == target
            or (
                isinstance(target, float)
                and math.isclose(value, target, abs_tol=1e-8, rel_tol=1e-12)
            )
        ):
            raise ValueError("Answer does not match the download")


def _number(value):
    return (type(value) is int and -(2**63) <= value < 2**63) or (
        type(value) is float and math.isfinite(value)
    )


def verify_answer(query: str, expected: dict, files: dict[str, Path]) -> None:
    """Require one aggregate SELECT with lowercase named numeric results.

    Pass one generated file. CSV and XLSX use Roster and ZIP uses the eight
    CSV basenames. Salary, engagement_score and bonus_amount are numbers.
    Other columns are text ('True'/'False' for flags). Blanks are NULL.
    Use ROUND in SQL when checking a rounded answer.
    """
    if len(files) != 1 or not files.keys() <= {"csv", "xlsx", "zip"}:
        raise ValueError("Expected one CSV, XLSX or ZIP download")
    if (
        not isinstance(expected, dict)
        or not expected
        or not all(
            isinstance(k, str)
            and re.fullmatch("[a-z][a-z0-9_]{0,39}", k)
            and _number(v)
            for k, v in expected.items()
        )
    ):
        raise ValueError("Expected named finite numbers")
    if (
        not isinstance(query, str)
        or len(query) > 4096
        or not re.fullmatch(r"\s*(?:SELECT|WITH)\b[^;]*;?\s*", query, re.IGNORECASE)
        or re.search(r"--|/\*|\x00", query)
    ):
        raise ValueError("Expected one SELECT statement without comments")
    try:
        with closing(sqlite3.connect(":memory:")) as db, closing(
            sqlite3.connect(":memory:")
        ) as empty:
            _check(db, empty, query, expected, files)
    except sqlite3.Error:
        raise ValueError(
            "Invalid, disallowed or over-budget verification query"
        ) from None
