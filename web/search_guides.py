"""Read one bilingual, data-only document per approved search opportunity."""

import json
import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from hr_generator.presets import PRESETS
from web import analysis_guides, opportunities, tool_guides
from web.guide_types import Article, Guide

RESERVED = {"data", *(g.slug for g in (*tool_guides.GUIDES, *analysis_guides.GUIDES))}
HEADERS = {"date", "group", "tool", "scenario", "format", "ja", "en"}
PROSE = {"title", "description", "intro", "question", "answer", "pitfall"}
TOOLS = {"SQL", "Excel", "Python", "Tableau", "Power BI", "Google Sheets"}
JST = ZoneInfo("Asia/Tokyo")


def _plain(value):
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > 900
        or re.search(r"[<>@]|://|[\x00-\x1f]", value)
    ):
        raise ValueError("Expected plain educational text")


def _edition(item, tool, ja):
    if not isinstance(item, dict) or item.keys() != PROSE | {
        "steps",
        "query",
        "expected",
    }:
        raise ValueError("Invalid edition fields")
    steps = item["steps"]
    if not isinstance(steps, list) or not 3 <= len(steps) <= 7:
        raise ValueError("Provide three to seven distinct steps")
    for text in [*steps, *(item[key] for key in PROSE)]:
        _plain(text)
    if len(set(steps)) != len(steps) or len(item["title"]) > 105:
        raise ValueError("Repeated steps or excessive title length")
    if bool(re.search("[ぁ-んァ-ヶ一-龥]", item["title"])) != ja:
        raise ValueError("Title language mismatch")
    if not isinstance(item["query"], str) or not item["query"].strip():
        raise ValueError("A verification query is required")

    # Do not evaluate author-supplied expressions or unrestricted format strings.
    numbers = item["expected"]
    answer = item["answer"]
    keys = set(re.findall(r"\{([a-z][a-z0-9_]*)\}", answer))
    if not keys or not isinstance(numbers, dict) or keys != numbers.keys():
        raise ValueError("Every answer metric needs a matching placeholder")
    for key in keys:
        value = numbers[key]
        if type(value) not in (float, int):
            raise ValueError("Answer metrics must be numbers")
        answer = answer.replace("{" + key + "}", f"{value:,}")
    if "{" in answer or "}" in answer:
        raise ValueError("Unexpected answer expression")
    return Article(
        tool=tool,
        steps=tuple(steps),
        answer=answer,
        code=item["query"] if tool == "SQL" else "",
        code_label="SQL" if tool == "SQL" else "",
        **{key: item[key] for key in PROSE - {"answer"}},
    )


@dataclass(frozen=True)
class Story:
    published: date
    group: str
    guide: Guide
    checks: dict

    def check(self, language: str, files: dict[str, Path]):
        from web.answer_check import verify_answer

        query, expected = self.checks[language]
        verify_answer(query, expected, files)


def load_story(path: Path) -> Story:
    slug = path.stem
    if (
        path.is_symlink()
        or path.suffix != ".json"
        or slug in RESERVED
        or len(slug) > 64
        or not re.fullmatch(r"[a-z]+(?:-[a-z]+)*", slug)
    ):
        raise ValueError("Invalid or reserved article path")
    item = json.loads(
        path.read_text(encoding="utf-8"), object_pairs_hook=opportunities.unique_fields
    )
    if not isinstance(item, dict) or item.keys() != HEADERS:
        raise ValueError("Unexpected article fields")
    published = date.fromisoformat(item["date"])
    if published.isoformat() != item["date"] or published > datetime.now(JST).date():
        raise ValueError("Invalid or future publication date")
    group, tool, fmt = item["group"], item["tool"], item["format"]
    if (
        group not in {"analysis", "tools"}
        or item["scenario"] not in PRESETS
        or fmt not in {"csv", "xlsx", "zip"}
        or tool not in TOOLS
    ):
        raise ValueError("Invalid exercise configuration")
    if tool == "SQL" and fmt == "xlsx":
        raise ValueError("SQL exercises require CSV or ZIP tables")
    ja = _edition(item["ja"], tool, True)
    en = _edition(item["en"], tool, False)
    if any(getattr(ja, key) == getattr(en, key) for key in PROSE | {"steps"}):
        raise ValueError("Both editions need original localized copy")
    guide = Guide(
        slug, item["scenario"], (fmt,), lambda _, japanese: ja if japanese else en
    )
    checks = {
        language: (item[locale]["query"], item[locale]["expected"])
        for locale, language in [("ja", "Japanese"), ("en", "English")]
    }
    return Story(published, group, guide, checks)


def stories() -> dict[str, Story]:
    items = {}
    weeks = set()
    for path in sorted(opportunities.EDITORIAL.glob("*.json")):
        story = load_story(path)
        week = story.published.isocalendar()[:2]
        if week in weeks:
            raise ValueError("Only one search exercise per ISO week in Japan")
        weeks.add(week)
        items[path.stem] = story
    return items
