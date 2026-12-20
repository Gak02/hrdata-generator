"""Build only released exercises, their synthetic files and both language editions."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from hr_generator.presets import preset_config
from hr_generator.results import download, generate_result
from web import analysis_guides, tool_guides
from web.guide_types import Article, Guide

JST = ZoneInfo("Asia/Tokyo")
FIRST_RELEASE = datetime(2026, 12, 28, 9, 17, tzinfo=JST)
SETTINGS = {"employee_count": 160, "start_month": "2025-01", "num_months": 12}
GROUPS = {"tools": tool_guides.GUIDES, "analysis": analysis_guides.GUIDES}


@dataclass(frozen=True)
class Lesson:
    guide: Guide
    article: Article
    group: str
    files: dict[str, str]


def released(now: datetime):
    """Calendar Mondays in Japan, including national holidays. Week zero is live."""
    if now.tzinfo is None:
        raise ValueError("Expected a timezone-aware release time")
    for group, guides in GROUPS.items():
        for guide in guides:
            if not guide.week or now >= FIRST_RELEASE + timedelta(weeks=guide.week - 1):
                yield group, guide


def create_lessons(target: Path, language: str, now: datetime) -> list[Lesson]:
    # Each file and worked answer comes from the very same snapshot. Guides
    # sharing an exercise dataset reuse the snapshot and its downloads.
    data = target / "guides" / "data"
    data.mkdir(parents=True, exist_ok=True)
    results = {}
    downloads = {}
    lessons = []
    for group, guide in released(now):
        key = guide.scenario, guide.mode
        if key not in results:
            config = preset_config(guide.scenario, language, **SETTINGS)
            results[key] = generate_result(config, guide.mode, 5)
        result = results[key]
        article = guide.write(result, language == "Japanese")
        files = {}
        for kind in guide.formats:
            if (key, kind) not in downloads:
                name, _, content = download(result, kind)
                # The unmodified reference for cleaning is also the Excel CSV.
                if not content or (
                    name in downloads.values() and (data / name).read_bytes() != content
                ):
                    raise ValueError(f"Empty or conflicting file: {name}")
                (data / name).write_bytes(content)
                downloads[key, kind] = name
            files[kind] = downloads[key, kind]
        lessons.append(Lesson(guide, article, group, files))
    return sorted(lessons, key=lambda item: -item.guide.week)


def render_guides(environment, target, lessons, **context):
    template = environment.get_template("guides.html")
    subdir = "en/" if context["lang"] == "en" else ""
    for lesson in [None, *lessons]:
        path = "guides/" + (lesson.guide.slug + "/" if lesson else "")
        directory = target / path
        directory.mkdir(exist_ok=True)
        related = []
        if lesson:
            others = [item for item in lessons if item is not lesson]
            related = sorted(
                others,
                key=lambda item: (
                    item.article.tool != lesson.article.tool,
                    item.guide.scenario != lesson.guide.scenario,
                    item.group != lesson.group,
                ),
            )[:2]
        html = template.render(
            **context,
            lessons=lessons,
            lesson=lesson,
            related=related,
            path=path,
            root="../" * (subdir + path).count("/"),
            url=context["base"] + subdir + path,
        )
        (directory / "index.html").write_text(html, encoding="utf-8")
        yield subdir + path
