"""Confirm the Pages deployment without JavaScript, redirects or analytics."""

import os
import re
import time
from html.parser import HTMLParser
from http.client import HTTPException, HTTPSConnection
from urllib.parse import urljoin
from xml.etree import ElementTree

HOST = "gak02.github.io"
ROOT = "/hrdata-generator/"
BASE = f"https://{HOST}{ROOT}"
PROOFS = ("google010e51362803f60d.html", "google587c58c4920ca3ca.html")


def _get(path):
    connection = HTTPSConnection(HOST, timeout=10)
    try:
        connection.request("GET", ROOT + path, headers={"Cache-Control": "no-cache"})
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError
        content = response.read()
        if not content:
            raise ValueError
        return content
    finally:
        connection.close()


class Page(HTMLParser):
    def __init__(self, path, language):
        super().__init__()
        self.links = set()
        self.downloads = []
        self.url = BASE + path
        self.canonical = self.language = None
        self.feed(_get(path).decode())
        self.close()
        if self.canonical != self.url or self.language != language:
            raise ValueError

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if tag == "html":
            self.language = data.get("lang")
        if tag == "link" and data.get("rel") == "canonical":
            self.canonical = data.get("href")
        if tag == "a":
            href = data.get("href") or ""
            self.links.add(urljoin(self.url, href))
            if "download" in data:
                self.downloads.append(href)


def check(topic, published):
    sitemap = ElementTree.fromstring(_get("sitemap.xml"))
    urls = {node.text for node in sitemap.findall(".//{*}loc")}
    for proof in PROOFS:
        if _get(proof).strip() != f"google-site-verification: {proof}".encode():
            raise ValueError
    for home, language in (("", "ja"), ("en/", "en")):
        hub = home + "guides/"
        path = hub + topic + "/"
        Page(home, language)
        links = Page(hub, language).links
        if not {BASE + home, BASE + hub} <= urls:
            raise ValueError
        if (BASE + path in urls) != published or (BASE + path in links) != published:
            raise ValueError
        # Never request a URL for the private rehearsal.
        if published:
            (link,) = Page(path, language).downloads
            match = re.fullmatch(
                r"\.\./data/(hr_[a-zA-Z0-9_-]+\.(?:csv|xlsx|zip))", link
            )
            if not match:
                raise ValueError
            _get(hub + "data/" + match[1])


def main():
    event = os.getenv("GITHUB_EVENT_NAME")
    topic = os.getenv("TOPIC", "")
    if event not in ("workflow_dispatch", "schedule") or not re.fullmatch(
        r"[a-z]+(?:-[a-z]+)*", topic
    ):
        raise SystemExit("Unexpected release settings")
    for delay in (0, 10, 20, 40):
        if delay:
            time.sleep(delay)
        try:
            check(topic, event == "schedule")
        except (OSError, HTTPException, ValueError, ElementTree.ParseError):
            continue
        print("Production check passed")
        return
    raise SystemExit("Production check failed")


if __name__ == "__main__":
    main()
