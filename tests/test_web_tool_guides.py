"""Check the published exercise code against the downloadable file formats."""

import re
import sqlite3
import subprocess
import sys
from contextlib import closing
from io import BytesIO
from zipfile import ZipFile

import pandas as pd
import pytest
from openpyxl import load_workbook

from hr_generator.presets import preset_config
from hr_generator.results import download, generate_result
from web import tool_guides


@pytest.fixture(scope="module", params=["Japanese", "English"])
def samples(request):
    def sample(scenario, mode="clean"):
        config = preset_config(
            scenario,
            request.param,
            employee_count=160,
            start_month="2025-01",
            num_months=12,
        )
        return generate_result(config, mode, 5)

    return request.param == "Japanese", {
        "workforce": sample("workforce"),
        "pay": sample("pay"),
        "mixed": sample("workforce", "mixed"),
    }


def numbers(text):
    return [int(n) for n in re.findall(r"\d+", text.replace(",", ""))]


@pytest.mark.parametrize(
    "write, scenario, tables",
    [
        (tool_guides.sql_join, "workforce", ("Monthly_Snapshot", "Compensation")),
        (tool_guides.sql_recruitment, "workforce", ("Recruitment",)),
        (tool_guides.sql_lag_salary, "pay", ("Compensation",)),
    ],
)
def test_sql_from_downloaded_tables(samples, write, scenario, tables):
    ja, datasets = samples
    result = datasets[scenario]
    article = write(result, ja)
    archive = BytesIO(download(result, "zip")[2])
    with ZipFile(archive) as files, closing(sqlite3.connect(":memory:")) as db:
        for table in tables:
            with files.open(f"{table}.csv") as csv:
                frame = pd.read_csv(csv, dtype={"is_primary_position": str})
                frame.to_sql(table, db, index=False)
        (counts,) = db.execute(article.code).fetchall()
        assert tuple(numbers(article.answer)[: len(counts)]) == counts
        if write is tool_guides.sql_join:
            by_id = article.code.replace(" AND s.base_date = c.base_date", "")
            multiple = db.execute(by_id).fetchone()[0]
            assert multiple > counts[0]
            assert multiple == numbers(article.answer)[-1]
        else:
            assert f"{counts[-1] / counts[-2]:.1%}" in article.answer


def test_pandas_snippet(samples, tmp_path):
    ja, datasets = samples
    result = datasets["mixed"]
    article = tool_guides.data_cleaning(result, ja)
    (tmp_path / "practice.csv").write_bytes(download(result, "csv")[2])
    process = subprocess.run(
        [sys.executable, "-I", "-c", article.code],
        cwd=tmp_path,
        check=True,
        text=True,
        capture_output=True,
    )
    assert numbers(process.stdout) == numbers(article.answer)


def test_workbook_matches_formula_inputs(samples):
    ja, datasets = samples
    result = datasets["workforce"]
    article = tool_guides.excel_headcount(result, ja)
    workbook = load_workbook(BytesIO(download(result, "xlsx")[2]), read_only=True)
    try:
        rows = workbook.active.values
        header = next(rows)
        dates = [
            row[header.index("resign_date")]
            for row in rows
            if row[header.index("base_date")] == "2025-04-01"
            and row[header.index("is_primary_position")] is True
        ]
        exits = dates.count("2025-04-30")
        assert len(dates) > exits > 0
        assert numbers(article.answer)[:3] == [len(dates), exits, len(dates) - exits]
    finally:
        workbook.close()


def test_bi_answers_from_csv(samples):
    ja, datasets = samples
    result = datasets["workforce"]
    df = pd.read_csv(BytesIO(download(result, "csv")[2]))
    roster = df.loc[df.is_primary_position]
    hires = roster.loc[roster.hire_date.eq(roster.base_date)]
    april = hires.loc[hires.base_date.eq("2025-04-01"), "emp_id"].nunique()
    annual = hires.emp_id.nunique()
    answer = tool_guides.power_bi_hires(result, ja).answer
    assert f"{april / annual:.1%}" in answer

    def counts(date):
        return roster.loc[roster.base_date.eq(date)].groupby("org_lv2").emp_id.nunique()

    march, april = counts("2025-03-01"), counts("2025-04-01")
    top = (april - march).idxmax()
    answer = tool_guides.tableau_departments(result, ja).answer
    assert f"{top} ({march[top]} → {april[top]})" in answer
