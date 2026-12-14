"""Relational exports should survive a real join and a CSV round-trip."""
import json
from dataclasses import replace
from io import BytesIO
from zipfile import ZipFile

import pandas as pd
import pytest

from hr_generator.exports import build_tables, build_zip
from hr_generator.generator import generate_dataset


NAMES = {
    "Employee_Master", "Monthly_Snapshot", "Organization", "Compensation",
    "Performance", "Engagement", "Recruitment", "Resignation",
}


@pytest.mark.parametrize("depth", [2, 4, 6])
def test_snapshot_joins_without_double_counting(multi_month_config, depth):
    config = replace(multi_month_config, org_depth=depth, annual_hires=12,
                     include_concurrent_positions=True, concurrent_position_rate=0.7)
    frame = generate_dataset(config)
    original = frame.copy()
    tables = build_tables(frame, config)
    pd.testing.assert_frame_equal(frame, original)
    assert set(tables) == NAMES
    master = tables["Employee_Master"]
    assert master.emp_id.is_unique
    assert set(master.emp_id) == set(frame.emp_id)
    snapshot = tables["Monthly_Snapshot"]
    assert not snapshot.duplicated(["emp_id", "base_date", "is_primary_position"]).any()
    assert len(snapshot) == len(frame) > len(tables["Compensation"])
    orgs = tables["Organization"]
    assert orgs.org_id.is_unique
    assert set(snapshot.org_id) == set(orgs.org_id)
    assert len(orgs.columns) == 1 + depth
    paths = [f"org_lv{i}" for i in range(1, depth + 1)]
    joined = snapshot.merge(orgs, on="org_id", how="left", validate="many_to_one")
    pd.testing.assert_frame_equal(joined[paths], frame[paths].reset_index(drop=True))

    primary = joined[joined.is_primary_position]
    keys = ["emp_id", "base_date"]
    for table in ("Compensation", "Performance", "Engagement"):
        primary = primary.merge(tables[table], on=keys, validate="one_to_one")
    observed = frame[frame.is_primary_position].reset_index(drop=True)
    cols = keys + ["salary", "currency", "performance", "reviewed", "engagement_score"]
    pd.testing.assert_frame_equal(primary[cols], observed[cols])
    assert primary.bonus_amount.isna().equals(primary.salary.isna())
    assert primary.loc[~primary.reviewed, "bonus_amount"].dropna().eq(0).all()
    rates = primary.performance.map({"S": .12, "A": .08, "B": .05, "C": 0.})
    expected = (primary.salary * rates).round(0)
    assert primary.loc[primary.reviewed, "bonus_amount"].equals(expected[primary.reviewed])
    exits = tables["Resignation"]
    assert exits.emp_id.is_unique
    assert set(exits.emp_id) == set(frame.loc[frame.resign_date != "2999-12-31", "emp_id"])


def test_recruitment_funnel_dates_and_foreign_keys(default_config):
    tables = build_tables(generate_dataset(default_config), default_config)
    applicants = tables["Recruitment"]
    hired = applicants[applicants.outcome == "hired"]
    assert applicants.applicant_id.is_unique
    assert hired.requisition_id.is_unique
    assert set(applicants.requisition_id) == set(hired.requisition_id)
    assert set(applicants.org_id) <= set(tables["Organization"].org_id)
    assert applicants.emp_id.isna().any()
    assert applicants.loc[applicants.outcome != "hired", ["emp_id", "hire_date"]].isna().all().all()
    assert hired.set_index("emp_id").hire_date.to_dict() == (
        tables["Employee_Master"].set_index("emp_id").hire_date.to_dict()
    )
    stages = ["application_date", "interview_date", "offer_date", "decision_date", "hire_date"]
    for row in applicants[stages].itertuples(index=False, name=None):
        dates = [d for d in row if d is not None]
        assert dates == sorted(dates)


def test_zip_reproducible_and_excel_readable(default_config):
    config = replace(default_config, language="Japanese", resignation_rate=0)
    frame = generate_dataset(config)
    data = build_zip(frame, config)
    assert build_zip(frame, config) == data
    with ZipFile(BytesIO(data)) as z:
        assert set(z.namelist()) == {f"{name}.csv" for name in NAMES} | {
            "DATA_DICTIONARY.md", "config.json",
        }
        settings = json.loads(z.read("config.json"))
        assert settings["start_month"] == frame.base_date.min()[:7]
        assert settings["random_seed"] == config.random_seed
        assert "主所属" in z.read("DATA_DICTIONARY.md").decode()
        for name in NAMES:
            assert z.read(f"{name}.csv").startswith(b"\xef\xbb\xbf")
        employees = pd.read_csv(z.open("Employee_Master.csv"))
        assert list(employees.name) == list(frame.name)
        assert pd.read_csv(z.open("Resignation.csv")).empty
