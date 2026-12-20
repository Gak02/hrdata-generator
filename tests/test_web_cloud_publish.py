"""Exercise the boundary between private rehearsals and scheduled releases."""

import base64
import json
from datetime import datetime
from pathlib import Path

import pytest

from web import cloud_publish as publish
from web import opportunities
from web.cloud_model import ANSWERS
from web.cloud_topics import TOPICS
from web.guides import JST

SLUG = "distinct-employees"
NOW = datetime(2026, 12, 16, 10, tzinfo=JST)


@pytest.fixture
def sandbox(monkeypatch, tmp_path):
    folder = tmp_path / "editorial"
    monkeypatch.setattr(opportunities, "EDITORIAL", folder)
    source = Path(__file__).parent / "fixtures" / "unique-employees.json"
    data = json.loads(source.read_text(encoding="utf-8"))

    def copy(brief):
        assert brief["topic"] == SLUG
        assert set(brief) == {
            "topic",
            "scenario",
            "format",
            "tool",
            "query",
            "brief",
            "expected",
        }
        result = {}
        for lang, answer in zip(("ja", "en"), ANSWERS[SLUG]):
            result[lang] = {
                k: v for k, v in data[lang].items() if k not in {"expected", "query"}
            }
            result[lang]["answer"] = answer
        return result

    monkeypatch.setattr(publish, "generate_editions", copy)
    return folder / (SLUG + ".json")


@pytest.mark.parametrize("event", ["workflow_dispatch", "schedule"])
def test_approved_transfer_only(event, sandbox, monkeypatch):
    from web import guides

    monkeypatch.setattr(guides, "GROUPS", {})
    result = publish.stage(SLUG, event, NOW)
    if event == "workflow_dispatch":
        assert result is None
    else:
        assert base64.b64decode(result, validate=True) == sandbox.read_bytes()
    story = json.loads(sandbox.read_bytes())
    assert story["date"] == "2026-12-16"
    assert story["ja"]["query"] == TOPICS[SLUG].query
    assert (
        story["ja"]["expected"]["employee_months"]
        != story["en"]["expected"]["employee_months"]
    )
    with pytest.raises(ValueError, match="already"):
        publish.stage(SLUG, event, NOW)


@pytest.mark.parametrize(
    "topic,event",
    [
        ("../test", "schedule"),
        ("tenure-bands", "workflow_dispatch"),
        (SLUG, "push"),
        ("", "schedule"),
    ],
)
def test_fail_before_writing(topic, event, sandbox):
    with pytest.raises(ValueError):
        publish.stage(topic, event, NOW)
    assert not sandbox.exists()


def test_model_error_has_no_output(monkeypatch, sandbox, capsys):
    def fail(brief):
        raise ValueError("unpublished text")

    monkeypatch.setattr(publish, "generate_editions", fail)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.setenv("TOPIC", SLUG)
    assert publish.main() == 1
    out = capsys.readouterr()
    assert not out.out and "unpublished text" not in out.err
    assert not sandbox.exists()
