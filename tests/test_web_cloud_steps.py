"""Check reviewed instructions against the site schema and actual workbook layout."""

import re
from collections import Counter
from contextlib import closing
from io import BytesIO

import pytest
from openpyxl import load_workbook

from hr_generator.presets import preset_config
from hr_generator.results import download, generate_result
from web.cloud_steps import STEPS
from web.cloud_topics import TOPICS
from web.guides import SETTINGS
from web.search_guides import _edition


def test_reviewed_steps_only_cover_excel():
    assert STEPS.keys() == {
        key for key, topic in TOPICS.items() if topic.tool == "Excel"
    }
    assert all(editions.keys() == {"ja", "en"} for editions in STEPS.values())


@pytest.mark.parametrize("slug", STEPS)
@pytest.mark.parametrize("lang", ["ja", "en"])
def test_mock_story_accepts_reviewed_steps(slug, lang):
    steps = STEPS[slug][lang]
    assert isinstance(steps, list) and 3 <= len(steps) <= 6
    for step in steps:
        assert bool(re.search("[ぁ-んァ-ヶ一-龥]", step)) == (lang == "ja")
        assert not re.search(r"[{}]|SQL", step)
    item = {
        "title": "集計の練習" if lang == "ja" else "Counting practice",
        "description": "Description",
        "intro": "Introduction",
        "steps": steps,
        "question": "Question",
        "answer": "{people}",
        "pitfall": "Pitfall",
        "query": TOPICS[slug].query,
        "expected": {"people": 1},
    }
    assert _edition(item, "Excel", lang == "ja").steps == tuple(steps)


@pytest.mark.parametrize("lang,language", [("ja", "Japanese"), ("en", "English")])
@pytest.mark.parametrize("scenario", ["workforce", "growth"])
def test_excel_column_references_filters_and_pivot_groups(lang, language, scenario):
    result = generate_result(preset_config(scenario, language, **SETTINGS))
    with BytesIO(download(result, "xlsx")[2]) as data, closing(
        load_workbook(data, read_only=True)
    ) as book:
        rows = book.active.values
        header = next(rows)
        assert len(header) == 26  # AA is available for the calculated column.
        assert [header[i] for i in (0, 2, 5, 7, 8, 9, 11, 24, 25)] == [
            "emp_id",
            "birth_date",
            "emp_type",
            "hire_date",
            "hire_type",
            "resign_date",
            "contract_end_date",
            "base_date",
            "is_primary_position",
        ]
        primary = [r for r in rows if r[25] is True]
    closing_rows = [
        r for r in primary if r[24] == "2025-12-01" and r[9] == "2999-12-31"
    ]
    if scenario == "workforce":
        years = Counter(2025 - int(r[7][:4]) for r in closing_rows)
        ages = Counter((2025 - int(r[2][:4])) // 40 for r in closing_rows)
        employment = Counter(r[5] for r in closing_rows)
        assert ages.keys() == {0, 1}
        assert min(years) == 0
        assert "current_date" not in " ".join(STEPS["tenure-bands"][lang])
        assert "=2025-VALUE(LEFT(H2,4))" in STEPS["tenure-bands"][lang][0]
        assert "=2025-VALUE(LEFT(C2,4))" in STEPS["age-profile"][lang][0]
        under_five = sum(years[y] for y in range(5))
        assert TOPICS["tenure-bands"].expected(result) == {
            "under_one": years[0],
            "one_to_four": under_five - years[0],
            "five_plus": len(closing_rows) - under_five,
        }
        assert TOPICS["age-profile"].expected(result) == {
            "under_forty": ages[0],
            "forty_plus": ages[1],
        }
        labels = (
            ("正社員", "契約社員", "派遣社員")
            if lang == "ja"
            else ("Full-time", "Contract", "Temporary")
        )
        assert all(label in STEPS["employment-mix"][lang][-1] for label in labels)
        assert [employment[label] for label in labels] == list(
            TOPICS["employment-mix"].expected(result).values()
        )
    else:
        missing = "未入力" if lang == "ja" else "Missing"
        assert (
            f'=IF(L2="","{missing}",LEFT(L2,4))' in STEPS["contract-renewals"][lang][0]
        )
        ends = Counter(r[11][:4] for r in closing_rows if r[11])
        assert TOPICS["contract-renewals"].expected(result) == {
            "dated": sum(ends.values()),
            "due": ends["2026"],
        }
        assert "=H2=Y2" in STEPS["graduate-hiring"][lang][0]
        hires = Counter(r[8] for r in primary if r[7] == r[24])
        labels = ("新卒", "中途") if lang == "ja" else ("New graduate", "Experienced")
        assert all(label in STEPS["graduate-hiring"][lang][-1] for label in labels)
        assert [hires[label] for label in labels] == list(
            TOPICS["graduate-hiring"].expected(result).values()
        )
