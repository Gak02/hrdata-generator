"""Build the bilingual static site using only synthetic data and allowlisted files."""

import argparse
import json
import shutil
from dataclasses import asdict
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit
from xml.sax.saxutils import escape

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from hr_generator.presets import PATTERNS, PRESETS, QUALITY, SALARIES, preset_config
from web.bridge import MAX_ESTIMATED_ROWS, export_file, generate
from web.guides import JST, SETTINGS, create_lessons, render_guides

HERE = Path(__file__).resolve().parent
DIST = HERE.parent / "dist"
REPO = "https://github.com/Gak02/hrdata-generator"
LAUNCH_MONTH = date(2026, 12, 1)


def build_demo(target, config):
    payload = {"config": config, "mode": "clean", "rate": 5}
    result = json.loads(generate(json.dumps(payload)))
    files = {}
    for kind in ("csv", "xlsx", "zip", "json"):
        name, _, content = export_file(kind)
        (target / name).write_bytes(content)
        files[kind] = name
    return result, files


def build_pages(destination: Path, base_url: str = "", *, now: datetime | None = None):
    if base_url:
        parsed = urlsplit(base_url)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.query
            or parsed.fragment
            or parsed.username
            or any(c.isspace() for c in base_url)
        ):
            raise ValueError("Expected a public HTTPS site URL")
        base_url = base_url.rstrip("/") + "/"
    destination.mkdir(parents=True, exist_ok=True)
    for filename in (
        "app.js",
        "analytics.js",
        "charts.js",
        "guides.js",
        "guides.css",
        "style.css",
        "team.svg",
        "share-ja.png",
        "share-en.png",
        "logo.svg",
        "worker.js",
    ):
        shutil.copyfile(HERE / filename, destination / filename)

    environment = Environment(
        loader=FileSystemLoader(HERE),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    environment.policies["json.dumps_kwargs"] = {
        "sort_keys": False,
        "ensure_ascii": False,
    }
    template = environment.get_template("index.html")
    now = now or datetime.now(JST)
    today = now.astimezone(JST).date()
    paths = ["", "en/"]

    for idx, (lang, language, subdir) in enumerate(
        (("ja", "Japanese", ""), ("en", "English", "en/"))
    ):
        target = destination / subdir
        target.mkdir(exist_ok=True)
        context = {
            "lang": lang,
            "t": lambda ja, en, index=idx: (ja, en)[index],
            "base": base_url,
            "repo": REPO,
        }
        lessons = create_lessons(target, language, now)
        paths.extend(render_guides(environment, target, lessons, **context))
        presets = {
            key: {
                "config": asdict(preset_config(key, language, today=today)),
                "title": p.title[idx],
                "description": p.description[idx],
                "metric": p.metric,
            }
            for key, p in PRESETS.items()
        }
        # Keep last month's sample links alive for cached pages across releases.
        previous = today.replace(day=1) - timedelta(days=1)
        if previous >= LAUNCH_MONTH:
            build_demo(
                target, asdict(preset_config("workforce", language, today=previous))
            )
        result, files = build_demo(target, presets["workforce"]["config"])
        data = {
            "practice": {
                "settings": SETTINGS,
                "guides": {
                    item.guide.slug: [item.guide.scenario, item.guide.mode]
                    for item in lessons
                },
            },
            "presets": presets,
            "salaries": SALARIES,
            "quality": {k: v[idx] for k, v in QUALITY.items()},
            "patterns": {k: v[idx] for k, v in PATTERNS.items()},
            "sample": result,
            "limit": MAX_ESTIMATED_ROWS,
        }
        html = template.render(
            data=data,
            files=files,
            **context,
            featured=lessons[:3],
            path="",
            url=base_url + subdir,
            root="../" if subdir else "./",
        )
        (target / "index.html").write_text(html, encoding="utf-8")
    if base_url == "https://gak02.github.io/hrdata-generator/":
        # Public proof for this URL prefix only. Keep it across Pages deployments.
        for proof in ("google010e51362803f60d.html", "google587c58c4920ca3ca.html"):
            (destination / proof).write_text(
                f"google-site-verification: {proof}", encoding="utf-8"
            )
    if base_url:
        urls = "".join(
            f"<url><loc>{escape(base_url + path)}</loc></url>" for path in paths
        )
        (destination / "sitemap.xml").write_text(
            f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n',
            encoding="utf-8",
        )
        if urlsplit(base_url).path == "/":
            (destination / "robots.txt").write_text(
                f"User-agent: *\nAllow: /\nSitemap: {base_url}sitemap.xml\n",
                encoding="utf-8",
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--url", default="", help="Public HTTPS URL for canonical and sitemap links"
    )
    parser.add_argument(
        "--ui-only",
        action="store_true",
        help="Refresh the UI of an existing local build",
    )
    args = parser.parse_args()
    build_pages(DIST, args.url)
    if not args.ui_only:
        from web.runtime import prepare_runtime

        prepare_runtime(DIST)


if __name__ == "__main__":
    main()
