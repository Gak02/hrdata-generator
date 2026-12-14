from dataclasses import replace

import pandas as pd
import pytest

from hr_generator.analytics import closing_snapshot, department_counts, monthly_metrics


def row(date, emp_id, department="Sales", grade="Lv1", *, hired="2020-01-01",
        resigned="2999-12-31", primary=True, salary=50000, score=70, gender="Female"):
    return {
        "base_date": date, "emp_id": emp_id, "org_lv2": department,
        "job_grade": grade, "hire_date": hired, "resign_date": resigned,
        "is_primary_position": primary, "salary": salary,
        "engagement_score": score, "gender": gender,
    }


DEC, JAN, FEB = "2023-12-01", "2024-01-01", "2024-02-01"


def test_headcount_reconciles_and_means_use_closing_employees(default_config):
    config = replace(default_config, num_months=3)
    df = pd.DataFrame([
        row(DEC, 1), row(DEC, 2, None, "Lv6", salary=120000, gender="Male"),
        row(DEC, 1, "HR", primary=False),
        row(DEC, 3, hired=JAN),  # a pre-hire row must not count
        row(JAN, 1, "HR", "Lv2", resigned="2024-01-31"),
        row(JAN, 2, None, "Lv6", salary=120000, gender="Male"),
        row(JAN, 3, hired=JAN, salary=60000, score=50),
        row(JAN, 4, hired=JAN, salary=None, score=None, gender="Other"),
        row(FEB, 2, None, "Lv6", resigned="2024-02-29"),
        row(FEB, 3, hired=JAN, gender="女性"), row(FEB, 4, hired=JAN),
    ]).sample(frac=1, random_state=7)
    original = df.copy()
    metrics = monthly_metrics(df, config)
    assert list(metrics.index) == [DEC, JAN, FEB]
    assert metrics.index.name == "base_date"
    assert list(metrics["opening"]) == [2, 2, 3]
    assert list(metrics["hires"]) == [0, 2, 0]
    assert list(metrics["exits"]) == [0, 1, 1]
    assert list(metrics["closing"]) == [2, 3, 2]
    assert list(metrics["transfers"]) == [0, 1, 0]
    assert list(metrics["promotions"]) == [0, 1, 0]
    assert metrics.loc[JAN, "engagement"] == 60
    assert metrics.loc[JAN, "salary"] == 90000
    assert metrics.loc[JAN, "female_share"] == pytest.approx(1 / 3)
    assert metrics.loc[FEB, "female_share"] == 1
    for date in metrics.index:
        snapshot = closing_snapshot(df, date)
        assert list(snapshot.columns) == list(df.columns)
        assert snapshot["emp_id"].is_unique
        assert len(snapshot) == metrics.loc[date, "closing"]
        counts = department_counts(df, date, "Japanese")
        assert counts.sum() == metrics.loc[date, "closing"]
    assert set(closing_snapshot(df, JAN)["emp_id"]) == {2, 3, 4}
    assert department_counts(df, JAN, "Japanese").to_dict() == {"役員（部門なし）": 1, "Sales": 2}
    assert department_counts(df, DEC, "English").to_dict() == {"Executives": 1, "Sales": 1}
    pd.testing.assert_frame_equal(df, original)


def test_null_departments_and_missing_grades_are_not_moves(default_config):
    df = pd.DataFrame([
        row(DEC, 1, "Sales", "Lv4"), row(DEC, 2, None, None), row(DEC, 3),
        row(JAN, 1, None, "Lv5"), row(JAN, 2, "HR", "Lv2"), row(JAN, 3, "HR", None),
    ])
    metrics = monthly_metrics(df, replace(default_config, num_months=2))
    assert metrics.loc[JAN, "transfers"] == 1
    assert metrics.loc[JAN, "promotions"] == 1


def test_configured_window_includes_empty_months(default_config):
    config = replace(default_config, start_month="2023-12", num_months=3)
    df = pd.DataFrame([row(JAN, 1, hired=JAN, resigned="2024-01-31")])
    metrics = monthly_metrics(df, config)
    assert list(metrics.index) == [DEC, JAN, FEB]
    assert (metrics["closing"] == 0).all()
    assert metrics["salary"].isna().all()
    assert department_counts(df, DEC, "English").empty
    assert department_counts(df, JAN, "English").empty
    empty = monthly_metrics(pd.DataFrame(), config)
    assert list(empty.index) == [DEC, JAN, FEB]
    assert empty["female_share"].isna().all()
    assert empty["closing"].sum() == 0
