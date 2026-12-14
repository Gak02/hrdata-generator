"""Generate monthly HR snapshots with independent, seedable random streams."""
import random
from datetime import date

import pandas as pd
from dateutil.relativedelta import relativedelta
from faker import Faker

from hr_generator.config import HIRE_MONTH_WEIGHTS, LANGUAGE_DATA
from hr_generator.employee import (
    assign_department,
    assign_forced_performance,
    create_employee,
    validate_employee,
)
from hr_generator.monthly import generate_monthly_snapshot


def _validate_config(config):
    if not (1 <= config.employee_count <= 10_000 and 1 <= config.num_months <= 60):
        raise ValueError("Expected 1–10,000 employees and 1–60 months")
    if config.language not in LANGUAGE_DATA:
        raise ValueError("Expected Japanese or English")
    if config.currency not in ("JPY", "USD", "GBP", "EUR"):
        raise ValueError("Unknown salary currency")
    if config.annual_hires < 0 or not 2 <= config.org_depth <= 6:
        raise ValueError("Expected non-negative annual hires and 2–6 organisation levels")
    if not 18 <= config.age_range[0] <= config.age_range[1] <= 99:
        raise ValueError("Age range must be between 18 and 99")
    if not 0 <= config.salary_range[0] <= config.salary_range[1]:
        raise ValueError("Invalid salary range")
    for key in ("resignation_rate", "promotion_rate", "concurrent_position_rate",
                "female_share", "graduate_share"):
        if not 0 <= getattr(config, key) <= 1:
            raise ValueError(f"{key} must be between 0 and 1")
    if config.hiring_pattern not in ("seasonal", "april", "uniform", "growth"):
        raise ValueError("Unknown hiring pattern")


def _hiring_plan(config, start):
    """Allocate the annual budget by largest remainder, avoiding random count drift."""
    plan = [0] * config.num_months
    months = config.num_months
    if not config.annual_hires or months < 2:
        return plan
    for first in range(0, months, 12):
        stop = min(first + 12, months)
        n = round(config.annual_hires * (stop - first) / 12)
        # The first snapshot represents existing staff only.
        offsets = list(range(max(first, 1), stop))
        weights = []
        for offset in offsets:
            month = (start.month + offset - 1) % 12 + 1
            if config.hiring_pattern == "growth":
                weight = offset - first + 1
            elif config.hiring_pattern == "april":
                weight = 10 if month == 4 else 1
            elif config.hiring_pattern == "seasonal":
                weight = HIRE_MONTH_WEIGHTS[config.language][month]
            else:
                weight = 1
            weights.append(weight)
        total = sum(weights)
        quotas = [divmod(n * weight, total) for weight in weights]
        for offset, (amount, _) in zip(offsets, quotas):
            plan[offset] = amount
        remaining = n - sum(plan[first:stop])
        priority = sorted(range(len(quotas)), key=lambda i: -quotas[i][1])
        for index in priority[:remaining]:
            plan[offsets[index]] += 1
    return plan


def _cohort(config, lang_data, fake, rng, as_of, count, first_id, new_hire):
    employees = []
    for employee_id in range(first_id, first_id + count):
        for _ in range(10):
            employee = create_employee(
                config, lang_data, fake, employee_id, as_of=as_of, new_hire=new_hire, rng=rng
            )
            valid, reason = validate_employee(
                employee, config.age_range, config.salary_range, lang_data, as_of=as_of
            )
            if valid:
                employees.append(employee)
                break
        else:
            raise ValueError(f"Could not generate a valid employee after 10 attempts: {reason}")
    assign_forced_performance(employees)
    return employees


def _add_concurrent_positions(rows, config, lang_data, assignments, rng):
    """Keep each secondment stable until its primary department or role changes."""
    departments = lang_data["organizations"]["org_lv2"]
    temporary = lang_data["emp_types"]["choices"][2]
    result = []
    for row in rows:
        result.append(row)
        department = row["org_lv2"]
        if row["emp_type"] == temporary or department is None:
            continue
        key = row["emp_id"], department, row["position"]
        if key not in assignments:
            extra = None
            if rng.random() < config.concurrent_position_rate:
                other = rng.choice([d for d in departments if d != department])
                extra = {"emp_type": row["emp_type"], "position": row["position"]}
                assign_department(extra, other, config, lang_data, rng)
            assignments[key] = extra
        if assignments[key]:
            result.append({**row, **assignments[key], "is_primary_position": False})
    return result


def generate_dataset(config):
    """Return independent monthly records ordered by month, employee, primary role."""
    _validate_config(config)
    start = (date.fromisoformat(config.start_month + "-01") if config.start_month else
             date.today().replace(day=1) - relativedelta(months=config.num_months - 1))
    lang_data = LANGUAGE_DATA[config.language]
    rng = random.Random(config.random_seed)
    secondary_rng = random.Random(f"secondary:{config.random_seed}")
    fake = Faker(lang_data["faker_locale"])
    fake.seed_instance(config.random_seed)

    # Use local RNGs so simultaneous Streamlit sessions cannot reseed each other.
    roster = _cohort(config, lang_data, fake, rng, start, config.employee_count, 1, False)
    next_id = len(roster) + 1
    assignments = {}
    frames = []
    for offset, hires in enumerate(_hiring_plan(config, start)):
        as_of = start + relativedelta(months=offset)
        if hires:
            roster.extend(_cohort(config, lang_data, fake, rng, as_of, hires, next_id, True))
            next_id += hires
        rows = generate_monthly_snapshot(
            roster, offset, as_of.isoformat(), config, lang_data, rng=rng
        )
        if config.include_concurrent_positions:
            rows = _add_concurrent_positions(rows, config, lang_data, assignments, secondary_rng)
        if rows:
            # Avoid holding a full history of Python dictionaries as well as the frame.
            frames.append(pd.DataFrame.from_records(rows))
        roster = [employee for employee in roster if employee["resign_date"] == "2999-12-31"]
    return pd.concat(frames, ignore_index=True)
