"""Japanese release calendar, including the year boundary and Coming of Age Day."""

from datetime import datetime, timedelta

import pytest

from web.guides import JST, released


def slugs(now):
    return {guide.slug for _, guide in released(now)}


def test_staged_releases():
    initial = slugs(datetime(2026, 12, 21, tzinfo=JST))
    assert len(initial) == 10
    previous = initial
    for year, month, day, slug in [
        (2026, 12, 28, "sql-recruitment-funnel"),
        (2027, 1, 4, "performance-ratings"),
        (2027, 1, 11, "sql-lag-salary"),  # National holiday
        (2027, 1, 18, "hiring-plan"),
    ]:
        publish = datetime(year, month, day, 9, 17, tzinfo=JST)
        assert publish.weekday() == 0
        assert slugs(publish - timedelta(days=1)) == previous  # Sunday
        assert slugs(publish - timedelta(seconds=1)) == previous
        previous = previous | {slug}
        assert slugs(publish) == previous
    assert slugs(datetime(2028, 1, 18, tzinfo=JST)) == previous


def test_rejects_ambiguous_time():
    with pytest.raises(ValueError, match="timezone"):
        slugs(datetime(2026, 12, 28, tzinfo=JST).replace(tzinfo=None))
