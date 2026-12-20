"""Mock Pages and forbid all outgoing HTTP during release tests."""

from types import SimpleNamespace

import pytest

from web import check_release as release

TOPIC = "distinct-employees"
FILE = "hr_workforce_2025-01_clean.csv"


def pages(published):
    site = {}
    for home, language in (("", "ja"), ("en/", "en")):
        hub = home + "guides/"
        paths = [home, hub]
        if published:
            paths.append(hub + TOPIC + "/")
            site[hub + "data/" + FILE] = b"emp_id"
        for path in paths:
            site[path] = (
                f'<html lang="{language}"><link rel="canonical" href="{release.BASE}{path}">'
            ).encode()
        if published:
            site[hub] += f'<a href="{TOPIC}/">'.encode()
            site[paths[-1]] += f'<a download href="../data/{FILE}">'.encode()
    urls = "".join(
        f"<loc>{release.BASE}{p}</loc>" for p in site if not p.endswith(FILE)
    )
    site["sitemap.xml"] = f"<urlset>{urls}</urlset>".encode()
    for proof in release.PROOFS:
        site[proof] = f"google-site-verification: {proof}".encode()
    return site


@pytest.fixture
def setup(monkeypatch):
    requested, delays = [], []
    site = pages(True)

    class Connection:
        def __init__(self, host, timeout):
            assert host == "gak02.github.io" and timeout > 0

        def request(self, method, path, headers):
            assert method == "GET" and path.startswith("/hrdata-generator/")
            self.path = path.removeprefix("/hrdata-generator/")
            requested.append(self.path)

        def getresponse(self):
            data = site.get(self.path, 404)
            return SimpleNamespace(
                status=data if isinstance(data, int) else 200, read=lambda: data
            )

        def close(self):
            pass

    monkeypatch.setattr(release, "HTTPSConnection", Connection)
    monkeypatch.setattr(release.time, "sleep", delays.append)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "schedule")
    monkeypatch.setenv("TOPIC", TOPIC)
    return site, requested, delays


def test_bilingual_publication(setup, capsys):
    site, requests, delays = setup
    release.main()
    assert set(requests) == set(site)
    assert not delays
    assert capsys.readouterr().out == "Production check passed\n"


def test_rehearsal_never_requests_the_draft(setup, monkeypatch):
    site, requests, _ = setup
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    site.update(pages(False))
    release.main()
    assert set(requests) == set(pages(False))
    site["en/guides/"] += f'<a href="{TOPIC}/">'.encode()
    with pytest.raises(SystemExit, match="Production check failed"):
        release.main()
    assert not any(TOPIC in path for path in requests)


@pytest.mark.parametrize(
    "path,value",
    [
        ("sitemap.xml", b"<urlset/>"),
        ("en/guides/data/" + FILE, 302),
        ("guides/" + TOPIC + "/", 404),
        (release.PROOFS[0], b"bad proof"),
        (release.PROOFS[1], b""),
    ],
)
def test_bounded_failures(setup, path, value):
    site, _, delays = setup
    site[path] = value
    with pytest.raises(SystemExit, match="Production check failed"):
        release.main()
    assert delays == [10, 20, 40]


def test_an_untrusted_download_is_never_requested(setup):
    site, requests, _ = setup
    path = "guides/" + TOPIC + "/"
    site[path] = site[path].replace(b"../data/", b"https://example.org/")
    with pytest.raises(SystemExit):
        release.main()
    assert not any(FILE in path for path in requests)


def test_rejects_bad_topic_before_http(setup, monkeypatch):
    monkeypatch.setenv("TOPIC", "../path")
    with pytest.raises(SystemExit, match="Unexpected release settings"):
        release.main()
    assert not setup[1]
