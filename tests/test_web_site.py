"""Verify static files work from a project subdirectory before publication."""

import csv
import json
from datetime import datetime
from html.parser import HTMLParser
from urllib.parse import urldefrag, urljoin, urlsplit
from xml.etree import ElementTree
from zipfile import ZipFile
from zoneinfo import ZoneInfo

import pytest
from dateutil.relativedelta import relativedelta

from web import analysis_guides, tool_guides
from web.build import build_pages
from web.search_guides import stories

ROOT = "https://example.org/hrdata-generator/"
JST = ZoneInfo("Asia/Tokyo")


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.links = []
        self.anchors = []
        self.structured = []
        self.in_schema = False
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if tag == "link":
            self.links.append(data)
        elif tag == "a":
            self.anchors.append(data)
        elif tag == "script":
            self.in_schema = data.get("type") == "application/ld+json"

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_schema = False

    def handle_data(self, data):
        if self.in_schema:
            schema = json.loads(data)
            self.structured.extend(schema.get("@graph", [schema]))


def check_public_pages(directory, base, *, week, as_of):
    guides = {
        f"guides/{guide.slug}/": guide
        for guide in (*tool_guides.GUIDES, *analysis_guides.GUIDES)
        if guide.week <= week
    }
    assert len(guides) == 10 + week
    for slug, story in stories().items():
        if story.published <= as_of:
            guides[f"guides/{slug}/"] = story.guide
    paths = {"", "guides/", *guides}
    expected = {base + prefix + path for prefix in ("", "en/") for path in paths}
    locations = ElementTree.parse(directory / "sitemap.xml").findall(".//{*}loc")
    assert sorted(loc.text for loc in locations) == sorted(expected)
    assert {
        base + path.relative_to(directory).as_posix().removesuffix("index.html")
        for path in directory.rglob("index.html")
    } == expected

    linked_files = set()
    for url in sorted(expected):
        relative = url.removeprefix(base)
        path = relative.removeprefix("en/")
        home = base + ("en/" if relative.startswith("en/") else "")
        html = (directory / relative / "index.html").read_text(encoding="utf-8")
        page = Page(html)
        assert [
            link["href"] for link in page.links if link.get("rel") == "canonical"
        ] == [url]
        assert sorted(
            (link["hreflang"], link["href"])
            for link in page.links
            if "hreflang" in link
        ) == [
            ("en", base + "en/" + path),
            ("ja", base + path),
            ("x-default", base + path),
        ]
        assert 'id="consent"' in html and 'id="privacy-settings"' in html
        assert "www.googletagmanager.com" not in html

        links = {urldefrag(urljoin(url, a["href"])).url for a in page.anchors}
        for link in links:
            if urlsplit(link).netloc == urlsplit(base).netloc and link.endswith("/"):
                assert link in expected, (url, link)
        if not path:
            assert home + "guides/" in links
        elif path == "guides/":
            assert {home + article for article in guides} <= links
        else:
            assert {home, home + "guides/"} <= links
            assert "app.js" not in html
            assert any(item.get("@type") == "Article" for item in page.structured)
            downloads = [a for a in page.anchors if "download" in a]
            assert {a["data-kind"] for a in downloads} == set(guides[path].formats)
            for a in downloads:
                file = urljoin(url, a["href"])
                assert file.startswith(home + "guides/data/")
                local = directory / file.removeprefix(base)
                assert local.stat().st_size > 0
                linked_files.add(local)
    assert set(directory.rglob("guides/data/*")) == linked_files


def test_bilingual_site_and_downloads(tmp_path):
    launch = datetime(2026, 12, 21, 10, tzinfo=JST)
    build_pages(tmp_path, ROOT, now=launch)
    check_public_pages(tmp_path, ROOT, week=0, as_of=launch.date())
    assert not (tmp_path / "robots.txt").exists()
    assert not list(tmp_path.glob("google*.html"))
    for lang, subdir, root in [("ja", "", "./"), ("en", "en/", "../")]:
        site = tmp_path / subdir
        html = (site / "index.html").read_text(encoding="utf-8")
        assert f'<html lang="{lang}">' in html
        assert f'src="{root}app.js"' in html
        assert (site / root / f"share-{lang}.png").is_file()
        assert "https://cdn." not in html
        assert "x.com/hrdata_gen" not in html
        analytics = (site / root / "analytics.js").read_text(encoding="utf-8")
        assert analytics.count('gtag("config", id') == 1
        assert 'gtag("event", "page_view"' not in analytics
        initial = json.loads(html.split('id="initial">')[1].split("</script>")[0])
        assert len(initial["presets"]) == 8
        sample = initial["sample"]
        assert len(sample["metrics"]) == 12
        assert sample["config"]["employee_count"] == 300
        for ext in ["csv", "xlsx", "json", "zip"]:
            (file,) = site.glob("*." + ext)
            assert f'href="{file.name}" download' in html
            if ext == "csv":
                with file.open(encoding="utf-8-sig", newline="") as stream:
                    assert sum(1 for _ in csv.DictReader(stream)) == sample["rows"]
            elif ext == "json":
                assert len(json.loads(file.read_bytes())) == sample["rows"]
            else:
                with ZipFile(file) as archive:
                    assert archive.testzip() is None


def test_rejects_invalid_public_url(tmp_path):
    with pytest.raises(ValueError, match="HTTPS"):
        build_pages(tmp_path, "http://example.org")


def test_verification_file_only_for_production(tmp_path):
    base = "https://gak02.github.io/hrdata-generator/"
    now = max(datetime(2027, 1, 18, 9, 17, tzinfo=JST), datetime.now(JST))
    build_pages(tmp_path, base, now=now)
    check_public_pages(tmp_path, base, week=4, as_of=now.date())
    for site in (tmp_path, tmp_path / "en"):
        for offset in (11, 12):
            start = now - relativedelta(months=offset)
            assert len(list(site.glob(f"hr_workforce_{start:%Y-%m}_*"))) == 4
    proofs = list(tmp_path.glob("google*.html"))
    assert {p.name for p in proofs} == {
        "google010e51362803f60d.html",
        "google587c58c4920ca3ca.html",
    }
    for proof in proofs:
        assert (
            proof.read_text(encoding="utf-8")
            == f"google-site-verification: {proof.name}"
        )
    assert not list((tmp_path / "en").glob("google*.html"))
