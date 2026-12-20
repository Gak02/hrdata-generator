"""Compare generated SQL with independent results from synthetic rosters."""

import re

import pytest

from hr_generator.presets import preset_config
from hr_generator.results import download, generate_result
from web.answer_check import verify_answer
from web.comparison_data import comparison, threshold_words
from web.guides import SETTINGS


@pytest.fixture(scope="module", params=["Japanese", "English"])
def workbook(request, tmp_path_factory):
    result = generate_result(preset_config("workforce", request.param, **SETTINGS))
    directory = tmp_path_factory.mktemp(request.param)
    files = {}
    for kind in ("csv", "xlsx"):
        name, _, content = download(result, kind)
        path = directory / name
        path.write_bytes(content)
        files[kind] = path
    return result, files


@pytest.mark.parametrize(
    "measure,axes",
    [
        ("pay", "employment hiring department rating age tenure"),
        ("engagement", "employment hiring grade rating age tenure"),
        ("ratings", "employment hiring grade department age tenure"),
        ("management", "employment hiring department rating age tenure"),
        ("headcount", "hiring grade rating"),
    ],
)
def test_valid_comparisons_match_real_downloads(measure, axes, workbook):
    result, files = workbook
    aliases = {"n_a", "n_b"}
    if measure != "headcount":
        aliases.update({"value_a", "value_b"})
    thresholds = {"age": range(30, 51), "tenure": range(1, 11)}
    for axis in axes.split():
        for cutoff in thresholds.get(axis, (None,)):
            check = comparison(measure, axis, cutoff)
            expected = check.expected(result)
            assert expected.keys() == aliases
            assert min(expected["n_a"], expected["n_b"]) >= 10
            verify_answer(check.query, expected, {"csv": files["csv"]})
            for lang in ("ja", "en"):
                a, b = check.groups[lang]
                assert a and b and a != b and not re.search(r"[0-9{}]", a + b)
                instructions = check.filters[lang]
                assert "A" in instructions and "B" in instructions
                assert bool(re.search("[ぁ-んァ-ヶ一-龥]", instructions)) == (
                    lang == "ja"
                )
                if cutoff:
                    assert str(2026 - cutoff) in instructions
                    assert threshold_words(cutoff)[lang == "en"] in a


def test_excel_dates_flags_and_missing_values(workbook):
    result, files = workbook
    check = comparison("management", "age", 41)
    expected = check.expected(result)
    verify_answer(check.query, expected, {"xlsx": files["xlsx"]})
    rows = result.clean
    closing = rows[
        rows.base_date.eq("2025-12-01")
        & rows.resign_date.eq("2999-12-31")
        & rows.is_primary_position
    ]
    assert expected["n_a"] + expected["n_b"] == closing.job_grade.count() < len(closing)
    assert (
        expected["n_a"]
        == closing.loc[closing.birth_date.ge("1985-01-01"), "job_grade"].count()
    )


@pytest.mark.parametrize(
    "measure, axis, cutoff",
    [
        ("management", "grade", None),
        ("ratings", "rating", None),
        ("engagement", "department", None),
        ("pay", "grade", None),
        ("headcount", "employment", None),
        ("headcount", "age", 40),
        ("headcount", "tenure", 5),
        ("headcount", "department", None),
        ("pay", "age", None),
        ("pay", "age", 29),
        ("pay", "age", 51),
        ("engagement", "tenure", 0),
        ("engagement", "tenure", 11),
        ("engagement", "tenure", True),
        ("ratings", "tenure", 3.0),
        ("pay", "department", 1),
        ("pay", "age", "31"),
        ("pay", "age", "31 OR 1=1"),
        ("pay", "name", None),
        ("address", "employment", None),
        ("pay", "department; DELETE", None),
    ],
)
def test_reject_duplicates_invalid_cutoffs_and_untrusted_fields(measure, axis, cutoff):
    with pytest.raises(ValueError):
        comparison(measure, axis, cutoff)


def test_canonical_threshold_labels():
    assert threshold_words(1) == ("一", "one")
    assert threshold_words(10) == ("十", "ten")
    assert threshold_words(31) == ("三十一", "thirty-one")
    assert threshold_words(40) == ("四十", "forty")
    assert threshold_words(50) == ("五十", "fifty")
    with pytest.raises(ValueError):
        threshold_words(20)
