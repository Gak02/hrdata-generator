"""Offline Search Console, privacy and calendar checks using synthetic responses."""

import json
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from web import cloud_search as search
from web import opportunities

NOW = datetime(2026, 12, 23, 10, tzinfo=search.JST)
EMPTY = {"responseAggregationType": "byProperty"}


def row(query="離職率 計算 SQL", impressions=7.0, clicks=0.0):
    return {
        "keys": [query],
        "impressions": impressions,
        "clicks": clicks,
        "position": 7.25,
    }


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setattr(opportunities, "EDITORIAL", tmp_path / "editorial")
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "output"))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary"))
    monkeypatch.setenv("SEARCH_TOKEN", "fixture-only")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "schedule")
    response = Mock(status=200)
    response.read.return_value = json.dumps(EMPTY).encode()
    factory = Mock()
    factory.return_value.getresponse.return_value = response
    monkeypatch.setattr(search, "HTTPSConnection", factory)
    return SimpleNamespace(
        connect=factory,
        connection=factory.return_value,
        response=response,
        output=tmp_path / "output",
        summary=tmp_path / "summary",
    )


@pytest.mark.parametrize(
    ("now", "start", "end"),
    [
        (NOW, "2026-11-22", "2026-12-19"),
        (datetime(2027, 1, 10, 10, tzinfo=search.JST), "2026-12-10", "2027-01-06"),
        # Children's Day, a Wednesday in Japan.
        (datetime(2027, 5, 5, 10, tzinfo=search.JST), "2027-04-04", "2027-05-01"),
        # Same JST hour, but a different Pacific calendar day around DST.
        (datetime(2027, 3, 17, 16, 30, tzinfo=search.JST), "2027-02-15", "2027-03-14"),
        (datetime(2027, 11, 10, 16, 30, tzinfo=search.JST), "2027-10-10", "2027-11-06"),
    ],
)
def test_request_is_one_property_and_28_pacific_days(api, now, start, end):
    assert search.fetch("fixture-only", now) == []
    api.connect.assert_called_once_with("www.googleapis.com", timeout=30)
    method, path = api.connection.request.call_args.args
    assert method == "POST"
    assert path == (
        "/webmasters/v3/sites/https%3A%2F%2Fgak02.github.io%2Fhrdata-generator%2F"
        "/searchAnalytics/query"
    )
    sent = api.connection.request.call_args.kwargs
    assert sent["headers"]["Authorization"] == "Bearer fixture-only"
    assert json.loads(sent["body"]) == {
        "startDate": start,
        "endDate": end,
        "dimensions": ["query"],
        "aggregationType": "byProperty",
        "rowLimit": 25000,
        "dataState": "final",
        "type": "web",
    }
    api.connection.close.assert_called_once()


@pytest.mark.parametrize(
    ("rows", "slug"),
    [
        ([], ""),
        ([row("unsupported name")], ""),
        ([row("annual turnover rate sql", 4)], ""),
        ([row(clicks=7)], ""),
        ([row(impressions=2), row("annual turnover rate sql", 3)], "annual-turnover"),
        ([row(), row("従業員の年齢構成 Excel", 113)], "age-profile"),
    ],
)
def test_schedule_outputs_only_selected_id(api, capsys, rows, slug):
    api.response.read.return_value = json.dumps(EMPTY | {"rows": rows}).encode()
    assert search.main() == 0
    assert api.output.read_text() == f"slug={slug}\n"
    out, err = capsys.readouterr()
    assert out == api.summary.read_text() and not err
    for item in rows:
        assert item["keys"][0] not in out
    assert not any(ch.isdigit() for ch in out)
    assert "fixture-only" not in out


def test_impressions_limit_precedes_matching(api):
    irrelevant = [row(str(n), 9) for n in range(1000)]
    assert search.rank([row()] + irrelevant) == "no_candidate"
    assert search.rank(irrelevant + [row(impressions=11)]) == "annual-turnover"


def test_dispatch_reads_and_emits_no_real_slug(api, monkeypatch):
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    api.response.read.return_value = json.dumps(EMPTY | {"rows": [row()]}).encode()
    assert search.main() == 0
    api.response.read.assert_called_once()
    assert api.output.read_text() == "slug=\n"
    assert "read succeeded" in api.summary.read_text()
    assert "annual-turnover" not in api.summary.read_text()


def test_manual_demo_is_offline_and_synthetic(api, monkeypatch):
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.delenv("SEARCH_TOKEN")
    assert search.main(["--demo"]) == 0
    api.connect.assert_not_called()
    assert api.output.read_text() == "slug=pay-by-tenure-three-sql\n"
    assert "Synthetic rehearsal only" in api.summary.read_text()


@pytest.mark.parametrize("event", ["workflow_dispatch", "schedule"])
def test_no_demo_with_credentials_or_on_schedule(api, monkeypatch, event):
    monkeypatch.setenv("GITHUB_EVENT_NAME", event)
    if event == "schedule":
        monkeypatch.delenv("SEARCH_TOKEN")
    assert search.main(["--demo"]) == 1
    api.connect.assert_not_called()
    assert not api.output.exists()


@pytest.mark.parametrize("event", ["workflow_dispatch", "schedule"])
def test_weekly_guard_and_covered_topics(api, monkeypatch, event):
    api.response.read.return_value = json.dumps(
        EMPTY | {"rows": [search.DEMO]}
    ).encode()
    last = SimpleNamespace(published=NOW.date())
    monkeypatch.setattr(search, "stories", lambda: {"other": last})

    def slug():
        if event == "workflow_dispatch":
            return search.choose(event, "", NOW, demo=True)[0]
        return search.choose(event, "fixture-only", NOW)[0]

    assert slug() == ""
    last.published = NOW.date().replace(day=16)
    assert slug() == "pay-by-tenure-three-sql"
    opportunities.EDITORIAL.mkdir()
    (opportunities.EDITORIAL / "pay-by-tenure-three-sql.json").touch()
    assert slug() == ""


@pytest.mark.parametrize("status", [302, 401, 403, 429, 500])
def test_no_redirects_or_error_echo_even_during_rehearsal(
    api, capsys, monkeypatch, status
):
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    api.response.status = status
    api.response.read.return_value = b"private-response"
    assert search.main() == 1
    assert not api.output.exists()
    api.connect.assert_called_once()
    api.response.read.assert_not_called()
    api.connection.close.assert_called_once()
    out, err = capsys.readouterr()
    assert out == api.summary.read_text() and not err
    assert "private-response" not in out
    assert "fixture-only" not in out
    if status != 302:
        assert f"HTTP {status}" in out


@pytest.mark.parametrize(
    "bad",
    [
        {},
        {"responseAggregationType": "byPage"},
        EMPTY | {"error": "private-response"},
        EMPTY | {"rows": None},
        EMPTY | {"rows": [row(), row()]},
        EMPTY | {"rows": [row(), row("private-response", 1.5)]},
        EMPTY | {"rows": [row() | {"keys": ["private-response", "second"]}]},
        EMPTY | {"rows": [row(clicks=True)]},
        EMPTY | {"rows": [row(impressions=float("inf"))]},
        EMPTY | {"rows": [row() | {"position": float("nan")}]},
    ],
)
def test_malformed_reports_are_not_empty_successes(api, capsys, bad):
    api.response.read.return_value = json.dumps(bad).encode()
    assert search.main() == 1 and not api.output.exists()
    assert capsys.readouterr() == (
        "Report unavailable or invalid. Publication stopped.\n",
        "",
    )


def test_untrusted_exception_text_never_reaches_output(api, capsys):
    api.connection.getresponse.side_effect = OSError("private-response")
    assert search.main() == 1
    assert not api.output.exists()
    api.connection.close.assert_called_once()
    assert capsys.readouterr() == (
        "Report unavailable or invalid. Publication stopped.\n",
        "",
    )


def test_unsupported_event_never_contacts_google(api, monkeypatch):
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    assert search.main() == 1
    assert not api.output.exists()
    api.connect.assert_not_called()
