"""Read one Search Console report in memory and emit only an approved topic ID."""

import json
import math
import os
import sys
from datetime import datetime, timedelta
from http.client import HTTPSConnection
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo

from web import opportunities
from web.cloud_topics import TOPICS, match_intent
from web.comparisons import discover, family, resolve
from web.opportunities import select_intent, unique_fields
from web.search_guides import JST, stories

SITE = "https://gak02.github.io/hrdata-generator/"
PATH = f"/webmasters/v3/sites/{quote(SITE, safe='')}/searchAnalytics/query"
PACIFIC = ZoneInfo("America/Los_Angeles")
LIMIT = 25_000
DEMO_SLUG = "pay-by-tenure-three-sql"
DEMO = {
    "keys": ["SQL 勤続3年未満 平均年収 比較"],
    "clicks": 0,
    "impressions": 8,
    "position": 6,
}


class SearchError(Exception):
    """A fixed diagnostic safe for public Actions logs."""


def report_request(now: datetime) -> dict:
    if now.utcoffset() is None:
        raise ValueError("Expected a timezone-aware reporting time")
    # Search Console uses Pacific dates, including both endpoints. Keep the
    # same calendar window across weekends, Japanese holidays and DST changes.
    end = now.astimezone(PACIFIC).date() - timedelta(days=3)
    return {
        "startDate": (end - timedelta(days=27)).isoformat(),
        "endDate": end.isoformat(),
        "type": "web",
        "dimensions": ["query"],
        "aggregationType": "byProperty",
        "dataState": "final",
        "rowLimit": LIMIT,
    }


def fetch(token: str, now: datetime) -> list:
    if not token:
        raise SearchError("Missing short-lived Search Console credential.")
    # Fixed host with no redirects. Discard error bodies, including echoed input.
    connection = HTTPSConnection("www.googleapis.com", timeout=30)
    try:
        connection.request(
            "POST",
            PATH,
            body=json.dumps(report_request(now)).encode(),
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
        )
        response = connection.getresponse()
        if response.status != 200:
            if response.status in (400, 401, 403, 404, 429, 500, 502, 503, 504):
                raise SearchError(f"Search Console returned HTTP {response.status}.")
            raise SearchError("Unexpected Search Console HTTP response.")
        payload = json.loads(response.read(), object_pairs_hook=unique_fields)
    finally:
        connection.close()
    if (
        not isinstance(payload, dict)
        or payload.get("responseAggregationType") != "byProperty"
        or "error" in payload
    ):
        raise ValueError("Invalid report")
    rows = payload.get("rows", [])
    if not isinstance(rows, list) or len(rows) > LIMIT:
        raise ValueError("Invalid report")
    return rows


def _count(value) -> int:
    # API counters are doubles even when the underlying measure is an integer.
    if type(value) is int or (type(value) is float and value.is_integer()):
        return int(value)
    raise ValueError("Invalid count")


def rank(rows: list) -> str:
    seen = set()
    covered = {family(p.stem) for p in opportunities.EDITORIAL.glob("*.json")}
    # API ordering is by clicks. Keep the original editorial review window
    # of up to 1,000 queries by impressions within this single response.
    candidates = []
    for row in sorted(rows, key=lambda r: _count(r["impressions"]), reverse=True)[
        :1000
    ]:
        keys = row["keys"]
        if (
            not isinstance(keys, list)
            or len(keys) != 1
            or not isinstance(keys[0], str)
            or not keys[0]
            or keys[0] in seen
        ):
            raise ValueError("Invalid query dimension")
        seen.add(keys[0])
        count = _count(row["impressions"])
        clicks = _count(row["clicks"])
        position = row["position"]
        if (
            count < 1
            or not 0 <= clicks <= count
            or type(position) not in (int, float)
            or not math.isfinite(position)
            or position < 1
        ):
            raise ValueError("Invalid metrics")
        intent = match_intent(keys[0]) or discover(keys[0])
        if intent and family(intent) not in covered:
            candidates.append(
                {
                    "intent": intent,
                    "clicks": clicks,
                    "impressions": count,
                    "position": position,
                }
            )
    if rows and not candidates:
        return "no_candidate"
    return select_intent(candidates)


def choose(event: str, token: str, now: datetime, *, demo=False) -> tuple[str, str]:
    if event not in ("workflow_dispatch", "schedule"):
        raise SearchError("Unsupported event.")
    if demo:
        if event != "workflow_dispatch" or token:
            raise SearchError(
                "A manual rehearsal requires a separate credential-free step."
            )
        winner = rank([DEMO])
    else:
        winner = rank(fetch(token, now))
        if event == "workflow_dispatch":
            report = (
                "No finalized query data."
                if winner == "no_data"
                else "Query data available."
            )
            return "", f"Search Console read succeeded. {report}"
    week = now.astimezone(JST).isocalendar()[:2]
    if any(story.published.isocalendar()[:2] == week for story in stories().values()):
        return "", "This week already has a search guide."
    if demo:
        if winner != DEMO_SLUG:
            return "", "The synthetic rehearsal topic is unavailable."
        return winner, "Synthetic rehearsal only."
    if winner == "no_data":
        return "", "Search Console read succeeded. No finalized query data."
    if winner == "no_candidate":
        return "", "No eligible unpublished exercise."
    if winner not in TOPICS:
        resolve(winner)
    return winner, "Eligible exercise selected."


def main(args=()) -> int:
    try:
        if args and tuple(args) != ("--demo",):
            raise SearchError("Unsupported command option.")
        slug, message = choose(
            os.environ["GITHUB_EVENT_NAME"],
            os.environ.pop("SEARCH_TOKEN", ""),
            datetime.now(JST),
            demo=bool(args),
        )
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as output:
            print(f"slug={slug}", file=output)
        status = 0
    except SearchError as exc:
        message, status = str(exc), 1
    except Exception:  # noqa: BLE001 - never leak private exception text to public CI.
        message, status = "Report unavailable or invalid. Publication stopped.", 1
    print(message)
    if path := os.getenv("GITHUB_STEP_SUMMARY"):
        with Path(path).open("a", encoding="utf-8") as summary:
            print(message, file=summary)
    return status


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
