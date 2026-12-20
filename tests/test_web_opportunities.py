"""Selection and privacy checks using only fictional search metrics."""

import json
from io import StringIO

import pytest

from web import opportunities
from web.opportunities import select_intent


@pytest.fixture(autouse=True)
def editorial(tmp_path, monkeypatch):
    monkeypatch.setattr(opportunities, "EDITORIAL", tmp_path)
    (tmp_path / "staff-mix.json").write_text("{}", encoding="utf-8")


def row(intent="pay-bands", impressions=5, clicks=0, position=6):
    return {
        "intent": intent,
        "impressions": impressions,
        "clicks": clicks,
        "position": position,
    }


def test_no_data_and_no_candidate():
    assert select_intent([]) == "no_data"
    assert select_intent([row(impressions=4), row("cost", clicks=5)]) == "no_candidate"


def test_excludes_published_queued_and_reserved():
    covered = ["excel-headcount", "hiring-plan", "sql-lag-salary", "staff-mix", "data"]
    assert select_intent([row(i) for i in covered]) == "no_candidate"


def test_aggregates_before_filter_and_weights_by_impressions():
    rows = [
        row("salary-changes", 4, 0, 25),
        row("salary-changes", 1, 0, 50),
        row("pay-bands", 100, 0, 30.1),
        row("age-bands", 20, 0, 3.9),
        row("staff-cost", 10, 6, 4),
    ]
    assert select_intent(rows) == "salary-changes"  # Weighted position 30.
    assert select_intent(rows[2:]) == "staff-cost"


def test_tie_break_does_not_depend_on_row_order():
    rows = [row("salary-changes", 7, 2), row("age-bands")]
    assert select_intent(rows) == select_intent(rows[::-1]) == "age-bands"


@pytest.mark.parametrize(
    "invalid",
    [
        None,
        {},
        [row(), None],
        [row() | {"query": "private"}],
        [row("unsafe-id/private")],
        [row("a" * 65)],
        [row("abc-123")],
        [row(clicks=True)],
        [row(clicks=-1)],
        [row(clicks=6)],
        [row(impressions=0)],
        [row(impressions=5.5)],
        [row(position=True)],
        [row(position=0.9)],
        [row(position=float("nan"))],
        [row(position=float("inf"))],
    ],
)
def test_rejects_invalid_report(invalid):
    with pytest.raises((ValueError, TypeError), match="invalid_input"):
        select_intent(invalid)


@pytest.mark.parametrize(
    "payload",
    [
        "private",
        '[{"intent":"private","intent":"staff-cost","clicks":0,"impressions":8,"position":4}]',
        json.dumps([row(), row() | {"query": "private"}]),
    ],
)
def test_cli_rejects_whole_batch_without_echoing_input(payload, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", StringIO(payload))
    assert opportunities.main() == 2
    assert capsys.readouterr() == ("", "invalid_input\n")


def test_cli_returns_only_the_winner(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", StringIO(json.dumps([row(), row("other", 20)])))
    assert opportunities.main() == 0
    assert capsys.readouterr() == ("other\n", "")
