"""Cleaning challenges and analytic solutions must be verifiable from the rows."""
from dataclasses import replace

import pandas as pd
import pytest

from hr_generator.practice import exercises, inject_quality


@pytest.fixture
def snapshots():
    # Employee 1 transfers. Employee 2 leaves at month end, 3 joins, and 1
    # holds a concurrent position that must not affect headcount or rankings.
    columns = [
        "emp_id", "base_date", "org_lv2", "job_grade", "salary", "gender",
        "engagement_score", "performance", "is_primary_position",
    ]
    rows = [
        ("E1", "2025-01-01", "HR", "Lv2", 55000, "Female", 81, "A", True),
        ("E2", "2025-01-01", "IT", "Lv3", 65000, "Male", 70, "B", True),
        ("E1", "2025-02-01", "IT", "Lv3", 71000, "Female", 90, "S", True),
        ("E1", "2025-02-01", "HR", "Lv3", 99000, "Female", 98, "S", False),
        ("E2", "2025-02-01", "IT", "Lv3", 65000, "Male", 70, "B", True),
        ("E3", "2025-02-01", "HR", None, None, "Male", 80, None, True),
    ]
    df = pd.DataFrame(rows, columns=columns)
    df["name"] = "Employee " + df["emp_id"]
    df["emp_type"] = "Full-time"
    df["hire_date"] = ["2020-01-01", "2022-03-01", "2020-01-01",
                       "2020-01-01", "2022-03-01", "2025-02-01"]
    df["resign_date"] = "2999-12-31"
    df.loc[4, "resign_date"] = "2025-02-28"
    df.index = range(12, 18)  # Row numbers refer to positions, not pandas labels.
    return df


@pytest.mark.parametrize("mode", ["missing", "duplicates", "inconsistent", "outliers", "mixed"])
def test_audit_pinpoints_changes_and_restores_clean_rows(snapshots, mode):
    clean = snapshots.copy()
    dirty, audit = inject_quality(snapshots, mode, 2/3, 23)
    replay, replay_log = inject_quality(snapshots, mode, 2/3, 23)
    pd.testing.assert_frame_equal(snapshots, clean)
    pd.testing.assert_frame_equal(dirty, replay)
    pd.testing.assert_frame_equal(audit, replay_log)
    assert len(audit) == 4 and audit.source_row_number.is_unique
    expected = {"missing", "duplicates", "inconsistent", "outliers"} if mode == "mixed" else {mode}
    assert set(audit.issue) == expected
    repaired = dirty.reset_index(drop=True)
    for item in audit.itertuples():
        pos = item.row_number - 1
        old = clean.iloc[item.source_row_number - 1]
        assert old.emp_id == item.emp_id == repaired.loc[pos, "emp_id"]
        assert old.base_date == item.base_date == repaired.loc[pos, "base_date"]
        assert old.is_primary_position == item.is_primary_position == repaired.loc[pos, "is_primary_position"]
        if item.issue == "duplicates":
            pd.testing.assert_series_equal(repaired.loc[pos], old, check_names=False)
            repaired.drop(pos, inplace=True)
        else:
            assert item.original_value == old[item.column]
            value = repaired.loc[pos, item.column]
            if item.issue == "missing":
                assert pd.isna(value)
            elif item.issue == "outliers":
                assert value == item.injected_value == item.original_value * 10
            else:
                assert value == item.injected_value != item.original_value
                assert value.strip() == item.original_value
            repaired.loc[pos, item.column] = item.original_value
    pd.testing.assert_frame_equal(repaired, clean.reset_index(drop=True))


def test_noop_and_sparse_data(snapshots):
    for mode, rate in (("clean", 1), ("mixed", 0)):
        dirty, audit = inject_quality(snapshots, mode, rate, 1)
        pd.testing.assert_frame_equal(dirty, snapshots)
        assert audit.empty
    no_pay = snapshots.assign(salary=None)
    dirty, audit = inject_quality(no_pay, "outliers", 1, 1)
    assert audit.empty and dirty.salary.isna().all()
    assert inject_quality(snapshots.head(0), "mixed", 1, 1)[1].empty
    with pytest.raises(ValueError):
        inject_quality(snapshots, "mixed", 1.01, 1)
    with pytest.raises(ValueError):
        inject_quality(snapshots, "invalid", 0.1, 1)


@pytest.mark.parametrize("scenario,solution", [
    ("workforce", "IT (+1)"),
    ("attrition", "1 / 1 = 100.0%"),
    ("pay", "Lv3 (68,000.00 GBP)"),
    ("performance", "1 / 2 = 50.0%"),
    ("engagement", "HR, IT (80.0 points)"),
    ("diversity", "1 / 2 = 50.0%"),
    ("growth", "1 / 3 = 33.3%"),
    ("reorg", "1 / 2 = 50.0%"),
])
def test_solutions_use_primary_positions_and_real_values(snapshots, default_config, scenario, solution):
    cfg = replace(default_config, scenario=scenario, currency="GBP", num_months=2)
    pairs = exercises(snapshots.sample(frac=1, random_state=5), cfg)
    assert pairs[0][1] == solution
    assert pairs[1][1].startswith("3 employees")
    assert pairs[2][1] == "Opening (2) + hires (1) − departures (1) = closing (2)."


def test_single_month_nulls_and_language(snapshots, default_config):
    cfg = replace(default_config, scenario="diversity", language="Japanese")
    monthly = snapshots.head(2).assign(job_grade=None, org_lv2=None)
    assert "対象者" in exercises(monthly, cfg)[0][1]
    assert "対象" in exercises(monthly, replace(cfg, scenario="workforce"))[0][1]
    assert "対象者" in exercises(monthly, replace(cfg, scenario="attrition"))[0][1]
    assert "営業" in exercises(monthly.assign(org_lv2="営業"), replace(cfg, scenario="growth"))[0][1]
    assert exercises(monthly.head(0), cfg) == []
