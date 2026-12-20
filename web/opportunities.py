"""Rank sanitized intents without storing Search Console data.

Supply one JSON array on stdin with intent, clicks, impressions and position
per query from the same reporting window. Assign the same generic English ID
to equivalent queries before calling this module. Never include the raw text.
"""

import json
import math
import re
import sys
from fractions import Fraction
from pathlib import Path

from web import analysis_guides, tool_guides

EDITORIAL = Path(__file__).parent / "editorial"
FIELDS = {"intent", "clicks", "impressions", "position"}


def select_intent(rows: list[dict]) -> str:
    """Prefer impression-weighted positions 4–30, then missed clicks, then ID."""
    if not isinstance(rows, list):
        raise TypeError("invalid_input")
    if not rows:
        return "no_data"
    covered = {g.slug for g in (*tool_guides.GUIDES, *analysis_guides.GUIDES)}
    covered.update(p.stem for p in EDITORIAL.glob("*.json"))
    covered.add("data")
    totals = {}
    for row in rows:
        if not isinstance(row, dict) or row.keys() != FIELDS:
            raise ValueError("invalid_input")
        intent, clicks = row["intent"], row["clicks"]
        views, position = row["impressions"], row["position"]
        if (
            not isinstance(intent, str)
            or len(intent) > 64
            or not re.fullmatch(r"[a-z]+(?:-[a-z]+)*", intent)
            or type(views) is not int
            or type(clicks) is not int
            or views < 1
            or not 0 <= clicks <= views
            or type(position) not in (int, float)
            or position < 1
            or (isinstance(position, float) and not math.isfinite(position))
        ):
            raise ValueError("invalid_input")
        if intent not in covered:
            count, missed, rank_sum = totals.get(intent, (0, 0, 0))
            totals[intent] = (
                count + views,
                missed + views - clicks,
                rank_sum + views * Fraction(str(position)),
            )
    candidates = [
        (not 4 <= rank_sum / count <= 30, -missed, intent)
        for intent, (count, missed, rank_sum) in totals.items()
        if count >= 5 and missed > 0
    ]
    return min(candidates)[2] if candidates else "no_candidate"


def unique_fields(pairs):
    row = dict(pairs)
    if len(row) != len(pairs):
        raise ValueError("invalid_input")
    return row


def main() -> int:
    try:
        choice = select_intent(json.load(sys.stdin, object_pairs_hook=unique_fields))
    except (ValueError, TypeError, RecursionError):
        print("invalid_input", file=sys.stderr)
        return 2
    print(choice)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
