"""Build the bilingual static site using only synthetic data and allowlisted files."""

import argparse
import json
import shutil
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from hr_generator.presets import PATTERNS, PRESETS, QUALITY, SALARIES, preset_config
from web.bridge import MAX_ESTIMATED_ROWS, export_file, generate

HERE = Path(__file__).resolve().parent
DIST = HERE.parent / "dist"
REPO = "https://github.com/Gak02/hrdata-generator"


def build_pages(destination: Path, base_url: str = ""):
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
    today = datetime.now(ZoneInfo("Asia/Tokyo")).date()

    for idx, (lang, language, subdir) in enumerate(
        (("ja", "Japanese", ""), ("en", "English", "en/"))
    ):
        target = destination / subdir
        target.mkdir(exist_ok=True)
        presets = {
            key: {
                "config": asdict(preset_config(key, language, today=today)),
                "title": p.title[idx],
                "description": p.description[idx],
                "metric": p.metric,
            }
            for key, p in PRESETS.items()
        }
        initial = {"config": presets["workforce"]["config"], "mode": "clean", "rate": 5}
        result = json.loads(generate(json.dumps(initial)))
        files = {}
        for kind in ("csv", "xlsx", "zip", "json"):
            name, _, content = export_file(kind)
            (target / name).write_bytes(content)
            files[kind] = name
        data = {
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
            lang=lang,
            t=lambda ja, en, index=idx: (ja, en)[index],
            base=base_url,
            url=base_url + subdir,
            root="../" if subdir else "./",
            repo=REPO,
        )
        (target / "index.html").write_text(html, encoding="utf-8")
    if base_url == "https://gak02.github.io/hrdata-generator/":
        # Public proof for this URL prefix only. Keep it across Pages deployments.
        proof = "google010e51362803f60d.html"
        (destination / proof).write_text(
            f"google-site-verification: {proof}", encoding="utf-8"
        )
    if base_url:
        urls = "".join(
            f"<url><loc>{escape(base_url + path)}</loc></url>" for path in ("", "en/")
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
