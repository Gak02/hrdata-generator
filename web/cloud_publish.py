"""Build one verified bilingual exercise on a credential-free worker."""

import base64
import json
import os
import sys
from datetime import datetime
from html import unescape
from pathlib import Path
from tempfile import TemporaryDirectory

from hr_generator.presets import preset_config
from hr_generator.results import generate_result
from web.build import build_pages
from web.cloud_model import generate_editions
from web.cloud_search import DEMO_SLUG, SITE
from web.cloud_topics import TOPICS
from web.cloud_writer import validate_editions
from web.comparisons import resolve
from web.guides import JST, SETTINGS
from web.prepare_story import prepare_selected
from web.search_guides import load_story


def compose(slug, today):
    topic = TOPICS.get(slug) or resolve(slug).topic
    meta = {"scenario": topic.scenario, "tool": topic.tool, "format": topic.format}
    expected = {}
    for locale, language in (("ja", "Japanese"), ("en", "English")):
        config = preset_config(topic.scenario, language, **SETTINGS)
        expected[locale] = topic.expected(generate_result(config))

    brief = dict(
        **meta, topic=slug, query=topic.query, brief=topic.brief, expected=expected
    )
    copy = validate_editions(generate_editions(brief), brief)
    story = dict(**meta, date=today.isoformat(), group=topic.group)
    for locale, edition in copy.items():
        story[locale] = dict(edition, query=topic.query, expected=expected[locale])
    return story


def preview(path, destination, now):
    # Rendering also checks the SQL against the exact exported tutorial files.
    build_pages(destination, SITE, now=now)
    story = load_story(path)
    sitemap = (destination / "sitemap.xml").read_text(encoding="utf-8")
    for prefix in ("", "en/"):
        hub = destination / prefix / "guides"
        page = (hub / path.stem / "index.html").read_text(encoding="utf-8")
        article = story.guide.write(None, not prefix)
        url = SITE + prefix + "guides/" + path.stem + "/"
        if not (
            f"<loc>{url}</loc>" in sitemap
            and f'rel="canonical" href="{url}"' in page
            and f'href="{path.stem}/"'
            in (hub / "index.html").read_text(encoding="utf-8")
            and article.answer in unescape(page)
            and f"#practice={path.stem}" in page
            and f'data-kind="{story.guide.formats[0]}"' in page
        ):
            raise ValueError("Preview validation failed")


def stage(slug, event, now):
    if event not in ("workflow_dispatch", "schedule"):
        raise ValueError("Unexpected topic or event")
    if event == "workflow_dispatch" and slug != DEMO_SLUG:
        raise ValueError("Only the fictional example can be rehearsed")
    today = now.astimezone(JST).date()
    story = compose(slug, today)
    with TemporaryDirectory() as tmp:
        draft = Path(tmp) / f"{slug}.json"
        draft.write_text(
            json.dumps(story, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        article = prepare_selected(draft, slug, today)
        preview(article, Path(tmp) / "preview", now)
        if event == "schedule":
            return base64.b64encode(article.read_bytes()).decode("ascii")
    # The throwaway workspace contains the trial article for tests only.
    return None


def main():
    try:
        encoded = stage(
            os.environ["TOPIC"], os.environ["GITHUB_EVENT_NAME"], datetime.now(JST)
        )
        if encoded:
            with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as out:
                print(f"article={encoded}", file=out)
    except Exception as exc:  # noqa: BLE001 - sanitize all unpublished diagnostics
        # No model responses or exceptions containing unpublished text in public logs.
        reason = (
            str(exc)
            if isinstance(exc, RuntimeError)
            and str(exc).startswith(("Local model ", "Local writing failed ("))
            else type(exc).__name__
        )
        print(f"Writer stopped safely ({reason})", file=sys.stderr)
        return 1
    print("Validated bilingual draft and both synthetic downloads.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
