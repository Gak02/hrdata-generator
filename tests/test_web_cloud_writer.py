"""Check writing instructions and fail-closed review with no live model."""

import json
from pathlib import Path

import pytest

from web.cloud_writer import SCHEMA, prompt, validate_copy, validate_editions


@pytest.fixture
def sample():
    path = Path(__file__).parent / "fixtures" / "unique-employees.json"
    source = json.loads(path.read_text(encoding="utf-8"))
    brief = {
        "topic": "unique-employees",
        "scenario": "workforce",
        "format": "csv",
        "brief": "Count employees and employee-months.",
        "tool": "SQL",
        "query": source["ja"]["query"],
        "expected": {lang: source[lang]["expected"] for lang in ("ja", "en")},
    }
    editions = {lang: source[lang] for lang in ("ja", "en")}
    for edition in editions.values():
        edition.pop("expected")
        edition.pop("query")
    editions["ja"][
        "answer"
    ] = "延べ{months}人月で、重複を除いた実人数は{people}人です。"
    return brief, editions


@pytest.mark.parametrize("lang", ["ja", "en"])
def test_prompt_uses_only_exercise_material(sample, lang):
    brief, editions = sample
    instructions = prompt(dict(brief, search="private report"), lang)
    assert "{people}" not in instructions and "{months}" not in instructions
    assert brief["query"] not in instructions
    assert "private report" not in instructions
    assert str(brief["expected"][lang]["months"]) not in instructions
    assert (
        set(SCHEMA["required"])
        == editions[lang].keys() - {"steps", "answer"}
        == SCHEMA["properties"].keys()
    )
    assert validate_copy(editions[lang], brief, lang) == editions[lang]
    assert validate_editions(editions, brief) == editions


def test_other_tools_need_standalone_steps(sample):
    brief, _ = sample
    assert "Excel" in prompt(dict(brief, tool="Excel"), "en")
    with pytest.raises(ValueError):
        prompt(brief, "invalid")


@pytest.mark.parametrize(
    "change",
    [
        {"title": "個人名簿で見る在籍人数"},
        {"intro": "Check https://example.org now"},
        {"intro": "Visit data.example.com for the file"},
        {"pitfall": "Send feedback to person@example.org"},
        {"pitfall": "Call 000-0000-0000"},
        {"question": "<b>What is the result?</b>"},
        {"question": "What is {people}?"},
        {"question": "Can this guarantee success?"},
        {"intro": "There are 756 employees in this file."},
        {"steps": ["Open the CSV."] * 3},
        {"steps": ["Open the CSV.", "Read the data.", "Run pip install example"]},
        {"steps": ["Open the CSV.", "Read the data.", "SELECT COUNT(*) FROM Roster"]},
        {"answer": "{months} months."},
        {"answer": "{people} people and {months} months. Total of 100."},
        {"answer": "{people} plus {months} and {unchecked}."},
        {"query": "not allowed"},
    ],
)
def test_rejects_invalid_or_unsafe_copy(sample, change):
    brief, editions = sample
    editions["en"].update(change)
    with pytest.raises(ValueError) as error:
        validate_editions(editions, brief)
    assert str(next(iter(change.values()))) not in str(error.value)


def test_requires_both_editions(sample):
    brief, editions = sample
    with pytest.raises(ValueError):
        validate_editions({"ja": editions["ja"]}, brief)
