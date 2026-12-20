"""Check both editions of the worked examples against the files readers receive."""

import re
import subprocess
import sys
from contextlib import closing
from io import BytesIO

import pytest
from openpyxl import load_workbook

from hr_generator.presets import preset_config
from hr_generator.results import download, generate_result
from web.analysis_guides import GUIDES
from web.guides import SETTINGS


@pytest.fixture(params=["Japanese", "English"])
def sample(request, guide):
    config = preset_config(guide.scenario, request.param, **SETTINGS)
    result = generate_result(config, guide.mode)
    return guide.write(result, request.param == "Japanese"), result


@pytest.mark.parametrize(
    "guide", [g for g in GUIDES if "csv" in g.formats], ids=lambda guide: guide.slug
)
def test_published_python_examples(guide, sample, tmp_path):
    article, result = sample
    filename, _, csv = download(result, "csv")
    (tmp_path / filename).write_bytes(csv)
    output = subprocess.run(
        [sys.executable, "-I", "-c", article.code],
        cwd=tmp_path,
        check=True,
        text=True,
        capture_output=True,
    ).stdout
    if guide.scenario == "engagement":
        # The question concerns Engineering, not the other departments printed.
        label = (
            "エンジニアリング"
            if result.config.language == "Japanese"
            else "Engineering"
        )
        rows = output.splitlines()
        output = next(row for row in rows if row.startswith(label)) + " " + rows[-1]
    values = re.findall(r"[+-]?\d[\d,]*(?:\.\d+)?%?", output)
    assert len(values) >= 3
    assert all(value in article.answer for value in values)


@pytest.mark.parametrize(
    "guide", [g for g in GUIDES if "xlsx" in g.formats], ids=lambda guide: guide.slug
)
def test_excel_answers_from_workbook(guide, sample):
    article, result = sample
    raw = BytesIO(download(result, "xlsx")[2])
    with closing(load_workbook(raw, read_only=True)) as workbook:
        data = workbook.active.values
        headers = next(data)
        fields = re.findall(r"\[@?([a-z_]+)\]", article.code)
        assert fields and set(fields) <= set(headers)
        rows = [dict(zip(headers, row)) for row in data]
    primary = [r for r in rows if r["is_primary_position"] is True]

    if guide.scenario == "growth":
        hires = [r for r in primary if r["hire_date"][:7] == r["base_date"][:7]]
        second_half = sum(r["base_date"] >= "2025-07-01" for r in hires)
        exits = sum(r["resign_date"][:7] == r["base_date"][:7] for r in primary)
        opening = len({r["emp_id"] for r in primary if r["base_date"] == "2025-01-01"})
        net = len(hires) - exits
        assert [int(v) for v in re.findall(r"\d+", article.answer)] == [
            second_half,
            len(hires),
            exits,
            net,
            opening,
            opening + net,
        ]
        return

    if guide.scenario == "performance":
        ratings = [r["performance"] for r in primary if r["reviewed"] is True]
        assert set(ratings) == {"S", "A", "B", "C"}
        count, total = ratings.count("S") + ratings.count("A"), len(ratings)
    else:
        managers = [
            r["gender"]
            for r in primary
            if r["base_date"] == "2025-12-01"
            and r["resign_date"] == "2999-12-31"
            and r["job_grade"] in ("Lv3", "Lv4", "Lv5", "Lv6")
        ]
        label = "女性" if result.config.language == "Japanese" else "Female"
        assert f'"{label}"' in article.code
        count, total = managers.count(label), len(managers)
    assert {int(v) for v in re.findall(r"\d+", article.answer)[:2]} == {count, total}
    assert f"{count / total:.1%}" in article.answer
