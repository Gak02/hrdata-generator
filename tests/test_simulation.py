"""Clean dataset invariants. Fixed months and seeds make regressions reproducible."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date

import pandas as pd
import pytest
from dateutil.relativedelta import relativedelta

from hr_generator import generator
from hr_generator.generator import generate_dataset


@pytest.mark.parametrize("age", [18, 25, 65])
def test_single_age_and_valid_hire_dates(default_config, age):
    config = replace(
        default_config, language="Japanese", start_month="2024-03",
        num_months=24, age_range=(age, age), annual_hires=24,
    )
    data = generate_dataset(config)
    assert data.hire_date.le(data.base_date).all()
    assert data.resign_date.ge(data.base_date).all()
    assert data.loc[data.base_date.eq("2024-03-01"), "emp_id"].nunique() == config.employee_count
    for employee in data.drop_duplicates("emp_id").itertuples():
        birth = date.fromisoformat(employee.birth_date)
        joined = date.fromisoformat(employee.hire_date)
        first_seen = date.fromisoformat(employee.base_date)
        assert joined >= birth + relativedelta(years=18)
        assert relativedelta(first_seen, birth).years == age


def test_no_unbounded_retries(default_config, monkeypatch):
    attempts = []

    def reject(*args, **kwargs):
        attempts.append(1)
        return False, "rejected"

    monkeypatch.setattr(generator, "validate_employee", reject)
    with pytest.raises(ValueError, match="rejected"):
        generate_dataset(default_config)
    assert len(attempts) == 10


def test_annual_review_for_all_eligible_hire_months(default_config):
    config = replace(
        default_config, start_month="2020-01", num_months=24, resignation_rate=0,
        promotion_rate=0, salary_range=(40_000, 100_000), currency="USD",
    )
    data = generate_dataset(config)
    eligible = data.emp_type.ne("Temporary")
    assert data.reviewed.equals(eligible & data.base_date.str[5:7].eq("12"))
    assert data.loc[data.reviewed, "hire_date"].str[5:7].nunique() > 1
    assert data.loc[eligible, "salary"].between(*config.salary_range).all()
    assert data.loc[eligible, "salary"].mod(1000).ne(0).any()
    assert data.currency.eq("USD").all()


def test_contract_terms_renew_with_no_phantom_exits(default_config):
    config = replace(default_config, start_month="2020-01", num_months=60, resignation_rate=0)
    data = generate_dataset(config)
    assert len(data) == config.employee_count * config.num_months
    contracts = data.loc[data.emp_type.eq("Contract")]
    assert not contracts.empty
    assert contracts.contract_end_date.ge(contracts.base_date).all()
    assert contracts.groupby("emp_id").contract_end_date.nunique().min() > 1
    assert data.resign_date.eq("2999-12-31").all()


@pytest.mark.parametrize("pattern", ["uniform", "april", "seasonal", "growth"])
def test_new_hires_follow_plan_and_shares(default_config, pattern):
    config = replace(
        default_config, start_month="2023-01", num_months=18, annual_hires=120,
        resignation_rate=0, graduate_share=1, female_share=1, hiring_pattern=pattern,
    )
    data = generate_dataset(config)
    hires = data.loc[data.hire_date.eq(data.base_date)]
    assert len(hires) == 180
    assert hires.emp_id.is_unique
    assert hires.hire_type.eq("New graduate").all()
    assert data.gender.eq("Female").all()
    assert data.emp_id.nunique() == config.employee_count + 180
    first_year = hires.loc[hires.base_date.lt("2024-01-01")].groupby("base_date").size()
    assert first_year.sum() == 120
    if pattern == "april":
        assert first_year.idxmax() == "2023-04-01"
    if pattern == "growth":
        assert first_year.is_monotonic_increasing
    if pattern == "uniform":
        assert first_year.max() - first_year.min() <= 1


def test_reorg_transfers_and_organizational_depth(default_config):
    config = replace(
        default_config, start_month="2025-01", num_months=12, scenario="reorg",
        org_depth=6, promotion_rate=0, resignation_rate=0,
    )
    data = generate_dataset(config)
    depts = data.pivot(index="emp_id", columns="base_date", values="org_lv2").fillna("")
    assert depts.iloc[:, :6].nunique(axis=1).eq(1).all()
    assert depts.iloc[:, 6:].nunique(axis=1).eq(1).all()
    assert depts.nunique(axis=1).gt(1).any()
    assert data.org_lv6.notna().any()
    assert data.loc[data.org_lv4.isna(), ["org_lv5", "org_lv6"]].isna().all().all()
    shallow = generate_dataset(replace(config, org_depth=2, num_months=1))
    assert shallow[["org_lv3", "org_lv4"]].isna().all().all()
    assert "org_lv5" not in shallow


def test_independent_concurrent_roles_and_session_seeds(default_config):
    config = replace(
        default_config, num_months=12, start_month="2020-01", annual_hires=36,
        promotion_rate=0, include_concurrent_positions=True, concurrent_position_rate=0.5,
    )
    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = pool.map(generate_dataset, [config, config])
    pd.testing.assert_frame_equal(first, second)
    primary = first[first.is_primary_position].reset_index(drop=True)
    no_secondary = generate_dataset(replace(config, include_concurrent_positions=False))
    pd.testing.assert_frame_equal(primary, no_secondary)
    secondary = first[~first.is_primary_position]
    assert not secondary.empty
    assert secondary.groupby("emp_id").org_lv2.nunique().eq(1).all()
