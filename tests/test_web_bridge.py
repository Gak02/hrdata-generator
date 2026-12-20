"""Exercise the same JSON interface used by the site builder and web worker."""

import json
from dataclasses import asdict
from io import BytesIO

import pandas as pd
import pytest

from hr_generator.analytics import closing_snapshot, department_counts
from hr_generator.presets import preset_config
from web import bridge


def _payload(language="Japanese", mode="clean", **settings):
    config = preset_config(language=language, start_month="2025-03", **settings)
    return json.dumps({"config": asdict(config), "mode": mode, "rate": 10})


@pytest.mark.parametrize("language", ["Japanese", "English"])
def test_preview_matches_dirty_file_and_breakdown_uses_clean_roster(language):
    payload = _payload(
        language,
        "mixed",
        employee_count=80,
        num_months=3,
        include_concurrent_positions=True,
    )
    view = json.loads(bridge.generate(payload))
    assert view["config"] == json.loads(payload)["config"]
    assert view["mode"] == "mixed" and view["rate"] == 10
    assert len(view["questions"]) == 3
    assert len(view["metrics"]) == len(view["breakdown"]) == 3

    rows = json.loads(bridge.export_file("json")[2])
    clean = pd.read_csv(BytesIO(bridge.export_file("clean")[2]))
    audit = pd.read_csv(BytesIO(bridge.export_file("audit")[2]))
    assert view["rows"] == len(rows) > len(clean)
    assert view["issues"] == len(audit) > 0
    preview = view["preview"]
    assert preview["columns"][:6] == [
        "base_date",
        "emp_id",
        "is_primary_position",
        "name",
        "org_lv2",
        "position",
    ]
    assert preview["data"] == [
        [row[key] for key in preview["columns"]] for row in rows[:100]
    ]

    for metric, counts in zip(view["metrics"], view["breakdown"]):
        date = metric["base_date"]
        active = closing_snapshot(clean, date)
        assert metric["closing"] == len(active)
        assert (
            counts["departments"] == department_counts(clean, date, language).to_dict()
        )
        assert counts["gender"] == active.gender.value_counts().to_dict()
        assert counts["pay"]
        for summary in counts["pay"]:
            salaries = active.loc[active.position.eq(summary["position"]), "salary"]
            assert [summary[key] for key in ("min", "q1", "median", "q3", "max")] == (
                salaries.quantile([0, 0.25, 0.5, 0.75, 1]).tolist()
            )


def test_failed_regeneration_preserves_previous_download(monkeypatch):
    monkeypatch.setattr(bridge, "_last_result", None)
    with pytest.raises(ValueError, match="no_result"):
        bridge.export_file("csv")
    view = json.loads(bridge.generate(_payload(employee_count=50, num_months=1)))
    assert len(view["preview"]["data"]) == view["rows"] == 50
    previous = bridge.export_file("csv")
    with pytest.raises(ValueError, match="too_large"):
        bridge.generate(_payload(employee_count=10_000, num_months=15, annual_hires=1))
    with pytest.raises(ValueError, match="salary"):
        bridge.generate(_payload(salary_range=(100, 10)))
    assert bridge.export_file("csv") == previous
