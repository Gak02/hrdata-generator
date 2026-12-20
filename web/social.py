"""Select one released Japanese exercise. Never use search queries or page prose."""

import base64
import json
import os
import re
import subprocess
import sys
from datetime import date, datetime, timedelta
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

from web import check_release as pages
from web import social_buffer
from web.social_copy import ORIGINALS, copy_for

JST = ZoneInfo("Asia/Tokyo")
REPO = "Gak02/hrdata-generator"
BRANCH = "codex/social-state"
HISTORY = f"repos/{REPO}/contents/attempts.json"
HUB = pages.BASE + "guides/"
TRACKING = "?utm_source=x&utm_medium=social&utm_campaign=hr_practice"
LAUNCH = tuple(ORIGINALS)[:10]


def message(slug):
    body = copy_for(slug)
    if (
        not body
        or not re.fullmatch(r"[a-z]+(?:-[a-z]+)*", slug)
        or "架空" not in body
        or "？" not in body
        or re.search(r"[@＠]|https?[:：]|[\r<>]", body)
        or body.count("#") != 1
        or len(body) * 2 + 2 + 23 > 280
    ):
        raise ValueError("Unapproved prompt or X length budget exceeded")
    return f"{body}\n{HUB}{slug}/{TRACKING}"


def released():
    """The site's sitemap emits guides in descending release order."""
    sitemap = ElementTree.fromstring(pages._get("sitemap.xml"))
    links = pages.Page("guides/", "ja").links
    candidates = []
    for node in sitemap.findall(".//{*}loc"):
        url = node.text or ""
        if url not in links or not url.startswith(HUB):
            continue
        match = re.fullmatch(r"([a-z]+(?:-[a-z]+)*)/", url[len(HUB) :])
        if match and copy_for(match[1]):
            candidates.append(match[1])
    if not candidates:
        raise ValueError("No verified guides in both the sitemap and Japanese index")
    return [s for s in candidates if s not in LAUNCH] + [
        s for s in LAUNCH if s in candidates
    ]


def verify_lesson(slug):
    page = pages.Page(f"guides/{slug}/", "ja")
    if not page.downloads:
        raise ValueError("Missing practice files")
    for link in page.downloads:
        match = re.fullmatch(r"\.\./data/(hr_[a-zA-Z0-9_-]+\.(?:csv|xlsx|zip))", link)
        if not match:
            raise ValueError("Unexpected practice file")
        pages._get("guides/data/" + match[1])


def history():
    # A missing, corrupt or stale ledger must never look like the first week.
    result = subprocess.run(
        ["gh", "api", f"{HISTORY}?ref={BRANCH}"], check=True, capture_output=True
    )
    info = json.loads(result.stdout)
    entries = json.loads(base64.b64decode(info["content"]))
    if not isinstance(entries, dict) or not re.fullmatch("[0-9a-f]{40}", info["sha"]):
        raise ValueError("Invalid ledger")
    for day, slug in entries.items():
        if date.fromisoformat(day).weekday() != 3 or not copy_for(slug):
            raise ValueError("Invalid reservation")
    return info["sha"], entries


def choose(entries, today):
    if any(today - date.fromisoformat(day) < timedelta(days=7) for day in entries):
        return None
    slug = next((s for s in released() if s not in entries.values()), None)
    if slug:
        verify_lesson(slug)
        message(slug)
    return slug


def reserve(slug, today):
    sha, entries = history()
    if choose(entries, today) != slug:
        raise ValueError("Candidate or ledger changed")
    entries[today.isoformat()] = slug
    encoded = base64.b64encode(json.dumps(entries, indent=2).encode()).decode()
    # Contents API compares the previous blob SHA. Never retry a conflict.
    subprocess.run(
        [
            "gh",
            "api",
            "--method",
            "PUT",
            HISTORY,
            "-f",
            f"branch={BRANCH}",
            "-f",
            f"sha={sha}",
            "-f",
            f"message=chore: reserve {slug} for {today}",
            "-f",
            f"content={encoded}",
        ],
        check=True,
        capture_output=True,
    )


def live_window(now):
    if now.tzinfo is None:
        raise ValueError("A timezone-aware time is required")
    local = now.astimezone(JST)
    return (
        os.getenv("GITHUB_REPOSITORY") == REPO
        and os.getenv("GITHUB_REF") == "refs/heads/main"
        and os.getenv("GITHUB_EVENT_NAME") == "schedule"
        and os.getenv("GITHUB_RUN_ATTEMPT") == "1"
        and local.weekday() == 3
        and (local.hour, local.minute) >= (12, 17)
    )


def output(name, value):
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as stream:
        print(f"{name}={value}", file=stream)


def run(mode, now):
    today = now.astimezone(JST).date()
    handle = os.getenv("HR_X_HANDLE", "")
    channel = os.getenv("HR_X_CHANNEL", "")
    enabled = os.getenv("HR_X_ENABLED") == "true"
    if mode == "plan":
        slug = choose(history()[1], today)
        if slug:
            print(message(slug))
            output("slug", slug)
        else:
            print("No unshared lesson due. No post.")
        return
    if mode == "check":
        if not enabled and not (handle and channel and os.getenv("BUFFER_API_KEY")):
            print("Preview only. No Buffer connection checked. Posting disabled.")
            return
        social_buffer.check_channel(handle, channel)
        print("Buffer read-only check passed.")
        if enabled and live_window(now):
            output("ready", "yes")
        else:
            print("Preview only. No post.")
        return

    slug = os.environ["SLUG"]
    text = message(slug)
    if not live_window(now):
        raise ValueError("Outside the weekly publishing window")
    if mode == "reserve":
        reserve(slug, today)
        output("reserved", slug)
    elif mode == "send" and enabled:
        if slug not in released():
            raise ValueError("Lesson no longer public")
        verify_lesson(slug)
        social_buffer.publish(handle, channel, text)
        print("Buffer confirmed delivery to X.")
    else:
        raise ValueError("Unexpected or disabled operation")


if __name__ == "__main__":
    run(sys.argv[1], datetime.now(JST))
