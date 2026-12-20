"""Offline rehearsal using fictional demand and synthetic employee records."""

import json
from datetime import date, datetime
from pathlib import Path

import pytest

from web import guides, opportunities
from web.build import build_pages
from web.guides import JST
from web.prepare_story import prepare
from web.search_guides import load_story, stories

SAMPLE = Path(__file__).parent / "fixtures" / "unique-employees.json"
DAY = date(2026, 12, 16)
SIGNALS = [
    {"intent": "sql-join", "impressions": 90, "clicks": 0, "position": 9},
    {"intent": "hiring-plan", "impressions": 80, "clicks": 0, "position": 7},
    {"intent": "unique-employees", "impressions": 8, "clicks": 1, "position": 6},
]


@pytest.fixture(autouse=True)
def isolate(monkeypatch, tmp_path):
    monkeypatch.setattr(opportunities, "EDITORIAL", tmp_path / "articles")


def edit(path, **fields):
    article = json.loads(SAMPLE.read_text(encoding="utf-8"))
    article.update(fields)
    path.write_text(json.dumps(article), encoding="utf-8")
    return path


def test_full_dry_run(tmp_path, monkeypatch):
    assert opportunities.select_intent(SIGNALS) == SAMPLE.stem
    added = prepare(SAMPLE, SIGNALS, DAY)
    assert added.read_bytes() == SAMPLE.read_bytes()
    assert opportunities.select_intent(SIGNALS) == "no_candidate"
    with pytest.raises(ValueError, match="eligible"):
        prepare(SAMPLE, SIGNALS, DAY)

    # Only render the isolated fixture here. The site tests cover the full catalog.
    monkeypatch.setattr(guides, "GROUPS", {})
    site = tmp_path / "output"
    base = "https://example.org/hrdata-generator/"
    build_pages(site, base, now=datetime(2026, 12, 16, 10, tzinfo=JST))
    sitemap = (site / "sitemap.xml").read_text(encoding="utf-8")
    for lang, months in [("", "2,190"), ("en/", "2,149")]:
        path = lang + "guides/unique-employees/"
        assert base + path in sitemap
        html = (site / path / "index.html").read_text(encoding="utf-8")
        assert months in html and "208" in html and "{people}" not in html
        assert "COUNT(DISTINCT emp_id)" in html
        assert "#practice=unique-employees" in html
        assert 'datetime="2026-12-16"' in html
        assert "unique-employees/" in (site / lang / "guides/index.html").read_text(
            encoding="utf-8"
        )
        assert "unique-employees/" in (site / lang / "index.html").read_text(
            encoding="utf-8"
        )
        assert '"impressions"' not in html and '"clicks"' not in html
    assert not list(site.rglob(SAMPLE.name))


@pytest.mark.parametrize("rows", [[], SIGNALS[:2], [dict(SIGNALS[2], impressions=2)]])
def test_insufficient_demand_skips_writing(rows):
    with pytest.raises(ValueError):
        prepare(SAMPLE, rows, DAY)
    assert not opportunities.EDITORIAL.exists()


def test_invalid_english_answer_blocks_both(tmp_path):
    draft = json.loads(SAMPLE.read_text(encoding="utf-8"))
    draft["en"]["expected"]["people"] = 999
    path = edit(tmp_path / SAMPLE.name, **draft)
    with pytest.raises(ValueError, match="does not match"):
        prepare(path, SIGNALS, DAY)
    assert not opportunities.EDITORIAL.exists()


def test_protect_names_fields_and_languages(tmp_path):
    for slug in ["data", "cohort-retention", "hiring-plan", "bad_slug"]:
        with pytest.raises(ValueError):
            load_story(edit(tmp_path / f"{slug}.json"))
    draft = json.loads(SAMPLE.read_text(encoding="utf-8"))
    for override in [
        {"impressions": 10},
        {"en": draft["ja"]},
        {"ja": dict(draft["ja"], answer="{unknown}")},
        {"en": dict(draft["en"], title="https://example.org/")},
        {"format": "json"},
    ]:
        with pytest.raises(ValueError):
            load_story(edit(tmp_path / SAMPLE.name, **override))


def test_one_per_week_across_weekend_and_holiday():
    folder = opportunities.EDITORIAL
    folder.mkdir()
    edit(folder / "first.json", date="2026-11-23")  # Labor Thanksgiving Day
    edit(folder / "next.json", date="2026-11-30")
    assert len(stories()) == 2
    edit(folder / "second.json", date="2026-11-29")  # Same week on Sunday
    with pytest.raises(ValueError, match="ISO week"):
        stories()
