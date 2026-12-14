"""Month-start snapshots, month-end exits and annual reviews."""
import random
from datetime import date

from dateutil.relativedelta import relativedelta

from hr_generator.config import JOB_GRADE_SALARY_BANDS, RESIGNATION_REASONS
from hr_generator.employee import (
    _age_on,
    adjust_organization_by_position,
    adjust_salary_by_performance,
    assign_department,
    get_performance_level,
    round_salary,
)


def _get_resignation_reason(employee, config, as_of, expired, rng):
    reasons = RESIGNATION_REASONS[config.language]
    if expired:
        return reasons[3]
    if _age_on(date.fromisoformat(employee["birth_date"]), as_of) >= 58 and rng.random() < 0.5:
        return reasons[4]
    return rng.choice(reasons[:3])


def _calculate_resignation_probability(base_employee, base_date_dt, config):
    """Convert an annual baseline to monthly odds, adjusted by tenure and engagement."""
    if not config.resignation_rate:
        return 0.0
    hire = date.fromisoformat(base_employee["hire_date"])
    months = (base_date_dt.year - hire.year) * 12 + base_date_dt.month - hire.month
    tenure = 1.75 if months <= 36 else 1.30 if months <= 60 else 0.90
    engagement = base_employee.get("engagement_score")
    if engagement is None:
        factor = 1.0
    elif engagement < 40:
        factor = 3.0
    elif engagement < 55:
        factor = 2.0
    elif engagement < 70:
        factor = 1.2
    else:
        factor = 0.7
    monthly = 1 - (1 - config.resignation_rate) ** (1 / 12)
    # Moderate the aggregate impact of multipliers and cap individual outliers.
    return min(1.0, max(0.03, monthly * 3), monthly * tenure * factor * 0.75)


def _annual_review(employee, lang_data, config, rng):
    """Apply the common year-end review regardless of the employee's hire month."""
    positions = lang_data["positions"]
    levels = positions["choices"]
    index = levels.index(employee["position"])
    salary = employee["salary"]
    low, high = config.salary_range
    permanent = employee["emp_type"] == lang_data["emp_types"]["choices"][0]
    if permanent and index < len(levels) - 1 and rng.random() < config.promotion_rate:
        employee["position"] = levels[index + 1]
        employee["job_grade"] = f"Lv{index + 2}"
        adjust_organization_by_position(employee, positions, employee["position"])
        if employee["org_lv2"] is None:
            employee["job_category"] = "経営" if config.language == "Japanese" else "Management"
        floor = JOB_GRADE_SALARY_BANDS[employee["job_grade"]][0]
        salary = max(salary, round_salary(low + (high - low) * floor, config.currency))

    employee["performance"] = get_performance_level(employee["engagement_score"])
    adjusted = adjust_salary_by_performance(
        salary, employee["performance"], config.salary_growth, config.currency
    )
    employee["salary"] = min(high, max(low, adjusted))


def generate_monthly_snapshot(base_employees, month_offset, base_date_str, config, lang_data, *, rng=random):
    """Advance the live roster; return independent copies for the historical record."""
    as_of = date.fromisoformat(base_date_str)
    month_end = (as_of + relativedelta(months=1, days=-1)).isoformat()
    temporary = lang_data["emp_types"]["choices"][2]
    reorg = config.scenario == "reorg" and month_offset == config.num_months // 2 and month_offset > 0
    review = (month_offset + 1) % 12 == 0
    rows = []

    for employee in base_employees:
        if not employee["hire_date"] <= base_date_str <= employee["resign_date"]:
            continue

        # The contract end is inclusive. A continuing employee starts a new term
        # on the first of the following month, never on the expired contract.
        end = employee["contract_end_date"]
        if end and end < base_date_str:
            employee["contract_end_date"] = (as_of + relativedelta(years=1, days=-1)).isoformat()

        if reorg and employee["org_lv2"] and employee["hire_date"] < base_date_str and rng.random() < 0.25:
            options = [d for d in lang_data["organizations"]["org_lv2"] if d != employee["org_lv2"]]
            assign_department(employee, rng.choice(options), config, lang_data, rng)

        eligible = employee["emp_type"] != temporary
        if eligible and rng.random() < 0.30:
            score = round(employee["engagement_score"] * rng.uniform(0.90, 1.10))
            employee["engagement_score"] = max(0, min(100, score))

        employee["reviewed"] = review and eligible
        if employee["reviewed"]:
            _annual_review(employee, lang_data, config, rng)

        if eligible and employee["resign_date"] == "2999-12-31":
            probability = _calculate_resignation_probability(employee, as_of, config)
            expired = employee["contract_end_date"] == month_end
            if expired:
                probability = max(probability, config.resignation_rate)
            if rng.random() < probability:
                employee["resign_date"] = month_end
                employee["resignation_reason"] = _get_resignation_reason(
                    employee, config, as_of, expired, rng
                )

        row = employee.copy()
        row["base_date"] = base_date_str
        row["is_primary_position"] = True
        rows.append(row)
    return rows
