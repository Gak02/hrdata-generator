"""Exercise public page checks and the one-shot reservation without sending."""

import base64
import json
from datetime import date, datetime
from types import SimpleNamespace
from unittest.mock import Mock
from zoneinfo import ZoneInfo

import pytest

from web import social
from web.cloud_topics import TOPICS
from web.guides import GROUPS

# Feb 11 is a Japanese holiday. The weekly run keeps its calendar slot.
THURSDAY = datetime(2027, 2, 11, 12, 17, tzinfo=social.JST)
STORY = "engagement-by-age-thirty-two-sql"


@pytest.fixture
def site(monkeypatch):
    data = {}
    slugs = ["excel-headcount", "sql-join", "unapproved"]
    links = "".join(f'<a href="{s}/">demo</a>' for s in slugs)
    locations = "".join(f"<loc>{social.HUB}{s}/</loc>" for s in [STORY, *slugs])
    data["sitemap.xml"] = f"<urlset>{locations}</urlset>"
    for trail in ("", "sql-join/", "excel-headcount/", STORY + "/"):
        body = (
            '<a href="../data/hr_demo.csv" download>CSV</a>'
            '<a href="../data/hr_demo.xlsx" download>Excel</a>'
            if trail
            else links
        )
        data["guides/" + trail] = (
            f'<html lang="ja"><link rel="canonical" href="{social.HUB}{trail}">'
            f"{body}</html>"
        )
    data["guides/data/hr_demo.csv"] = data["guides/data/hr_demo.xlsx"] = "example"
    monkeypatch.setattr(social.pages, "_get", lambda path: data[path].encode())
    monkeypatch.setattr(social.social_buffer, "publish", Mock())
    monkeypatch.setattr(social.social_buffer, "check_channel", Mock())
    return data


def test_curated_prompts_and_weight_budget():
    assert set(social.ORIGINALS) == {g.slug for group in GROUPS.values() for g in group}
    for slug in [*social.ORIGINALS, *TOPICS, STORY]:
        text = social.message(slug)
        assert text.count("https://") == 1 and "架空" in text
        assert text.endswith(f"/guides/{slug}/" + social.TRACKING)
        assert len(text.split("https://")[0]) * 2 + 23 <= 280
    for slug in ["", "../", "example", "ratings-by-rating-sql", STORY + "\n@name"]:
        with pytest.raises(ValueError):
            social.message(slug)


def test_release_priority_and_history(site):
    today = THURSDAY.date()
    assert social.choose({}, today) == "sql-join"
    site["guides/"] += f'<a href="{STORY}/">Untrusted @handle https://invalid</a>'
    assert social.choose({}, today) == STORY
    assert "Untrusted" not in social.message(STORY)
    previous = {"2027-02-04": STORY}
    assert social.choose(previous, today) == "sql-join"
    previous["2027-01-28"] = "sql-join"
    assert social.choose(previous, today) == "excel-headcount"
    previous["2027-01-21"] = "excel-headcount"
    assert social.choose(previous, today) is None
    assert social.choose({"2027-02-11": STORY}, today) is None


def test_files_and_canonical_checks(site):
    key = "guides/sql-join/"
    original = site[key]
    for change in [
        original.replace('lang="ja"', 'lang="en"'),
        original.replace("canonical", "other"),
        original.replace("../data/", "https://another.invalid/"),
        original.replace("download", "missing"),
    ]:
        site[key] = change
        with pytest.raises(ValueError):
            social.choose({}, THURSDAY.date())
    site[key] = original
    del site["guides/data/hr_demo.xlsx"]
    with pytest.raises(KeyError):
        social.choose({}, THURSDAY.date())


@pytest.fixture
def setup(site, monkeypatch, tmp_path):
    out = tmp_path / "out"
    for key, value in {
        "GITHUB_OUTPUT": str(out),
        "GITHUB_EVENT_NAME": "schedule",
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_REPOSITORY": social.REPO,
        "GITHUB_RUN_ATTEMPT": "1",
        "HR_X_HANDLE": "sample",
        "HR_X_CHANNEL": "a" * 24,
        "HR_X_ENABLED": "true",
        "BUFFER_API_KEY": "fixture-only",
        "SLUG": "sql-join",
    }.items():
        monkeypatch.setenv(key, value)
    state = {}

    def mock_gh(args, check, capture_output):
        assert args[:2] == ["gh", "api"] and check and capture_output
        if "--method" in args:
            assert social.HISTORY in args and f"branch={social.BRANCH}" in args
            assert "sha=" + "f" * 40 in args and "PUT" in args
            state.update(
                json.loads(base64.b64decode(args[-1].removeprefix("content=")))
            )
            return
        assert args[-1].endswith("?ref=codex/social-state")
        return SimpleNamespace(
            stdout=json.dumps(
                {
                    "sha": "f" * 40,
                    "content": base64.b64encode(json.dumps(state).encode()).decode(),
                }
            )
        )

    monkeypatch.setattr(social.subprocess, "run", mock_gh)
    return out, state


def test_calendar(setup):
    assert social.live_window(THURSDAY)
    assert social.live_window(THURSDAY.astimezone(ZoneInfo("America/New_York")))
    assert not social.live_window(THURSDAY.replace(minute=16))
    for day in (12, 13, 14, 15):
        assert not social.live_window(THURSDAY.replace(day=day))


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("GITHUB_EVENT_NAME", "workflow_dispatch"),
        ("GITHUB_RUN_ATTEMPT", "2"),
        ("GITHUB_REF", "refs/heads/other"),
        ("GITHUB_REPOSITORY", "other/fork"),
    ],
)
def test_no_write_outside_schedule(setup, monkeypatch, key, value):
    out, state = setup
    monkeypatch.setenv(key, value)
    social.run("plan", THURSDAY)
    social.run("check", THURSDAY)
    assert out.read_text() == "slug=sql-join\n"
    for mode in ("reserve", "send"):
        with pytest.raises(ValueError):
            social.run(mode, THURSDAY)
    assert state == {}
    social.social_buffer.publish.assert_not_called()


def test_preview_before_configuration(setup, monkeypatch):
    out, _ = setup
    monkeypatch.delenv("HR_X_ENABLED")
    monkeypatch.delenv("BUFFER_API_KEY")
    social.run("check", THURSDAY)
    assert not out.exists()
    social.social_buffer.check_channel.assert_not_called()
    with pytest.raises(ValueError):
        social.run("send", THURSDAY)
    social.social_buffer.publish.assert_not_called()


def test_schedule_and_ambiguous_delivery(setup):
    out, state = setup
    for mode in ("plan", "check", "reserve"):
        social.run(mode, THURSDAY)
    assert out.read_text().splitlines() == [
        "slug=sql-join",
        "ready=yes",
        "reserved=sql-join",
    ]
    assert state == {"2027-02-11": "sql-join"}
    social.social_buffer.publish.side_effect = TimeoutError
    with pytest.raises(TimeoutError):
        social.run("send", THURSDAY)
    assert social.social_buffer.publish.call_count == 1
    with pytest.raises(ValueError):
        social.run("reserve", THURSDAY)
    assert not social.choose(state, date(2027, 2, 14))
    assert social.choose(state, date(2027, 2, 18)) == "excel-headcount"


def test_malformed_history_fails_closed(setup):
    _, state = setup
    state["2027-02-14"] = "unsupported"
    with pytest.raises(ValueError):
        social.run("plan", THURSDAY)
