"""Verify static files work from a project subdirectory before publication."""

import csv
import json
from xml.etree import ElementTree
from zipfile import ZipFile

import pytest

from web.build import build_pages

ROOT = "https://example.org/hrdata-generator/"


def test_bilingual_site_and_downloads(tmp_path):
    build_pages(tmp_path, ROOT)
    locations = ElementTree.parse(tmp_path / "sitemap.xml").findall(".//{*}loc")
    assert [loc.text for loc in locations] == [ROOT, ROOT + "en/"]
    assert not (tmp_path / "robots.txt").exists()
    assert not list(tmp_path.glob("google*.html"))
    for lang, subdir, root in [("ja", "", "./"), ("en", "en/", "../")]:
        site = tmp_path / subdir
        html = (site / "index.html").read_text(encoding="utf-8")
        assert f'<html lang="{lang}">' in html
        assert f'rel="canonical" href="{ROOT}{subdir}"' in html
        assert f'src="{root}app.js"' in html
        assert (site / root / f"share-{lang}.png").is_file()
        assert "https://cdn." not in html
        assert "x.com/hrdata_gen" not in html
        assert 'id="consent"' in html and 'id="privacy-settings"' in html
        analytics = (site / root / "analytics.js").read_text(encoding="utf-8")
        assert analytics.count('gtag("config", id') == 1
        assert 'gtag("event", "page_view"' not in analytics
        assert "www.googletagmanager.com" not in html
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
    build_pages(tmp_path, "https://gak02.github.io/hrdata-generator/")
    (proof,) = tmp_path.glob("google*.html")
    assert (
        proof.read_text(encoding="utf-8") == f"google-site-verification: {proof.name}"
    )
    assert not list((tmp_path / "en").glob("google*.html"))
