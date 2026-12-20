"""Exercise numerical checks from flat and relational synthetic downloads."""

import pandas as pd
import pytest

from hr_generator.presets import preset_config
from hr_generator.results import csv_bytes, download, excel_bytes, generate_result
from web.answer_check import verify_answer


@pytest.fixture
def roster(tmp_path):
    data = pd.DataFrame(
        {"salary": [123.5, None, 90.0], "reviewed": [True, True, False]}
    )
    path = tmp_path / "tiny.csv"
    path.write_bytes(csv_bytes(data))
    return {"csv": path}


@pytest.mark.parametrize("kind", ["csv", "xlsx"])
def test_roster_columns_and_nulls(roster, kind):
    path = roster["csv"]
    if kind == "xlsx":
        frame = pd.read_csv(path)
        path = path.with_suffix(".xlsx")
        path.write_bytes(excel_bytes(frame))
    verify_answer(
        """SELECT COUNT(*) AS people, COUNT(salary) AS paid, AVG(salary) AS mean_pay
           FROM roster WHERE reviewed = 'True';""",
        {"people": 2, "mean_pay": 123.5, "paid": 1},
        {kind: path},
    )
    verify_answer(
        "SELECT COUNT(*) AS n FROM roster",
        {"n": 3},
        {kind: path},
    )


def test_relational_archive(tmp_path):
    result = generate_result(
        preset_config(
            "workforce", start_month="2025-01", employee_count=50, num_months=2
        )
    )
    path = tmp_path / "tables.zip"
    path.write_bytes(download(result, "zip")[2])
    verify_answer(
        """WITH joined AS (
               SELECT c.salary
               FROM Monthly_Snapshot AS s
               JOIN Compensation AS c ON s.emp_id = c.emp_id AND s.base_date = c.base_date
               WHERE s.is_primary_position = 'True' AND s.base_date = '2025-01-01'
           )
           SELECT COUNT(*) AS people, AVG(salary) AS average_salary FROM joined""",
        {
            "people": 50,
            "average_salary": float(
                result.clean.query("base_date == '2025-01-01'").salary.mean()
            ),
        },
        {"zip": path},
    )


@pytest.mark.parametrize(
    "expected",
    [
        {"n": 2},
        {"n": 3.1},
        {"count": 3},
        {},
        {"n": True},
        {"n": float("inf")},
        {"n": float("nan")},
    ],
)
def test_rejects_incorrect_or_invalid_values(roster, expected):
    with pytest.raises(ValueError):
        verify_answer("SELECT COUNT(*) AS n FROM Roster", expected, roster)


@pytest.mark.parametrize(
    "query",
    [
        "SELECT SUM(3) AS n",
        "SELECT 3 AS n FROM Roster LIMIT 1",
        "SELECT MAX(3, 0) AS n FROM Roster WHERE salary = 90",
        "SELECT COUNT(*) AS n FROM Roster GROUP BY reviewed",
        "SELECT COUNT(*) AS n, COUNT(*) AS n FROM Roster",
        "SELECT SUM(NULL) AS n FROM Roster",
        "SELECT COUNT(*) AS n FROM Roster; SELECT 1",
        "SELECT COUNT(*) AS n FROM Roster -- skip",
        "SELECT COUNT(*) AS n FROM /* roster */ Roster",
        "SELECT COUNT(*) AS n FROM Roster WHERE sqlite_version() IS NOT NULL",
        "SELECT COUNT(*) AS n FROM Roster WHERE rowid > 0",
        "SELECT COUNT(*) AS n FROM Roster JOIN sqlite_master ON 1=1",
        "WITH c AS (SELECT 1) DELETE FROM Roster",
        "PRAGMA table_list",
    ],
)
def test_rejects_unverified_answers(roster, query):
    with pytest.raises(ValueError):
        verify_answer(query, {"n": 3}, roster)


def test_rejects_constant_beside_real_aggregate(roster):
    with pytest.raises(ValueError, match="without data"):
        verify_answer(
            "SELECT COUNT(*) AS n, 99 AS rate FROM Roster",
            {"n": 3, "rate": 99},
            roster,
        )


def test_limits_work(roster):
    path = roster["csv"]
    path.write_bytes(csv_bytes(pd.DataFrame({"salary": range(1000)})))
    with pytest.raises(ValueError, match="over-budget"):
        verify_answer(
            "SELECT COUNT(*) AS n FROM Roster a CROSS JOIN Roster b CROSS JOIN Roster c",
            {"n": 1_000_000_000},
            roster,
        )
