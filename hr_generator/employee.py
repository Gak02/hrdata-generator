"""Employee creation, cohort eligibility and organisational assignments."""
import random
from datetime import date, timedelta

from dateutil.relativedelta import relativedelta

from hr_generator.config import (
    PERFORMANCE_THRESHOLDS,
    SALARY_ADJUSTMENT_RATES,
    JOB_GRADE_SALARY_BANDS,
    AGE_POSITION_WEIGHT_MODIFIERS,
    MARRIAGE_RATE_BY_AGE,
    DEPARTMENT_WEIGHTS,
    HIRE_MONTH_WEIGHTS,
    FORCED_PERFORMANCE_DISTRIBUTION,
)


def get_department_key(org_lv2):
    """Map org_lv2 name to department key for org_lv3 lookup."""
    if "Engineering" in org_lv2 or "エンジニアリング" in org_lv2:
        return "Engineering"
    elif "HR" in org_lv2 or "人事" in org_lv2:
        return "HR"
    elif "Finance" in org_lv2 or "財務" in org_lv2:
        return "Finance"
    return "Sales"


def get_performance_level(engagement_score):
    """Map engagement score to performance level (S/A/B/C)."""
    for level, threshold in PERFORMANCE_THRESHOLDS.items():
        if engagement_score >= threshold:
            return level
    return "C"


def assign_forced_performance(employees):
    """Assign performance ratings following a forced distribution (C4).

    Only applies to employees with non-null engagement_score.
    Employees are ranked by engagement_score and then assigned ratings
    according to FORCED_PERFORMANCE_DISTRIBUTION.
    """
    # Separate employees with and without scores
    scoreable = [e for e in employees if e.get("engagement_score") is not None]
    if not scoreable:
        return

    # Sort by engagement_score descending
    scoreable.sort(key=lambda e: e["engagement_score"], reverse=True)
    n = len(scoreable)

    # Calculate cutoff indices
    s_end = round(n * FORCED_PERFORMANCE_DISTRIBUTION["S"])
    a_end = s_end + round(n * FORCED_PERFORMANCE_DISTRIBUTION["A"])
    b_end = a_end + round(n * FORCED_PERFORMANCE_DISTRIBUTION["B"])

    for i, emp in enumerate(scoreable):
        if i < s_end:
            emp["performance"] = "S"
        elif i < a_end:
            emp["performance"] = "A"
        elif i < b_end:
            emp["performance"] = "B"
        else:
            emp["performance"] = "C"


def get_age_adjusted_position_weights(age, lang_data):
    """Return position weights adjusted for employee age (A1).

    Younger employees get higher weight for junior roles;
    older employees get higher weight for senior roles.
    """
    base_weights = lang_data["positions"]["weights"]
    modifiers = [1.0] * len(base_weights)

    for (age_min, age_max), mods in AGE_POSITION_WEIGHT_MODIFIERS.items():
        if age_min <= age <= age_max:
            modifiers = mods
            break

    adjusted = [
        max(base_weights[i] * modifiers[i], 0.01)
        for i in range(len(base_weights))
    ]
    return adjusted


def adjust_organization_by_position(employee, position_data, position):
    """Keep the hierarchy contiguous, including optional fifth and sixth levels."""
    hierarchy = position_data["hierarchy"]
    if position in hierarchy["executive"]:
        depth = 1
    elif position in hierarchy["director"]:
        depth = 2
    elif position in hierarchy["manager"]:
        depth = 3
    else:
        return employee
    for level in range(depth + 1, 7):
        key = f"org_lv{level}"
        if key in employee:
            employee[key] = None
    return employee


def assign_department(employee, department, config, lang_data, rng):
    """Assign a valid path and a job in it after hiring, transfer or secondment."""
    org = lang_data["organizations"]
    key = get_department_key(department)
    depth = config.org_depth
    employee["org_lv2"] = department
    employee["org_lv3"] = rng.choice(org["org_lv3"][key]) if depth >= 3 else None
    employee["org_lv4"] = rng.choice(org["org_lv4"]) if depth >= 4 else None
    japanese = config.language == "Japanese"
    if depth >= 5:
        unit = "ユニット" if japanese else "Unit"
        employee["org_lv5"] = f"{unit} {rng.choice('ABC')}"
    if depth >= 6:
        group = "グループ" if japanese else "Group"
        employee["org_lv6"] = f"{group} {rng.randint(1, 3)}"

    adjust_organization_by_position(employee, lang_data["positions"], employee["position"])
    if employee["emp_type"] == lang_data["emp_types"]["choices"][2]:
        employee["job_category"] = None
    elif employee["org_lv2"] is None:
        employee["job_category"] = "経営" if japanese else "Management"
    else:
        employee["job_category"] = rng.choice(lang_data["job_categories"][key])


def round_salary(amount, currency):
    return int(round(amount, -3 if currency == "JPY" else 0))


def calculate_salary(base_range, job_grade, age_factor=0.5, *, currency="JPY", rng=random):
    """Draw within the grade band, blending seniority with individual variation."""
    low, high = base_range
    band_low, band_high = JOB_GRADE_SALARY_BANDS[job_grade]
    rate = band_low + (band_high - band_low) * (age_factor * 0.6 + rng.random() * 0.4)
    return min(high, max(low, round_salary(low + (high - low) * rate, currency)))


def adjust_salary_by_performance(current_salary, performance, growth=0.05, currency="JPY"):
    """Use the requested growth rate for B and the existing relative grade offsets."""
    multiplier = 1 + growth + (SALARY_ADJUSTMENT_RATES[performance] - SALARY_ADJUSTMENT_RATES["B"])
    return round_salary(current_salary * multiplier, currency)


def _age_on(birth, as_of):
    return as_of.year - birth.year - ((as_of.month, as_of.day) < (birth.month, birth.day))


def _prior_hire_date(as_of, birth, position_index, contract_years, graduate, language, rng):
    """Draw a first-of-month date before the opening roster and after age 18."""
    max_months = (as_of.year - birth.year - 18) * 12 + as_of.month - birth.month
    max_months -= int(birth.day > 1)
    if max_months < 1:
        raise ValueError("No eligible hire month before the opening roster")

    # Opening contracts must be valid through at least the current month.
    if contract_years:
        lower, upper = 1, contract_years * 12 - 1
    elif graduate:
        lower, upper = 1, 48
    else:
        lower = max(1, position_index * 24)
        upper = 120 + position_index * 24
    upper = min(max_months, upper)
    lower = min(lower, upper)
    block = rng.randrange((upper - lower) // 12 + 1)
    first = lower + block * 12
    offsets = range(first, min(first + 11, upper) + 1)
    weights = HIRE_MONTH_WEIGHTS[language]
    months = [(as_of.month - offset - 1) % 12 + 1 for offset in offsets]
    if graduate and language == "Japanese" and 4 in months:
        offset = offsets[months.index(4)]
    else:
        offset = rng.choices(offsets, weights=[weights[m] for m in months])[0]
    return as_of - relativedelta(months=offset)


def create_employee(config, lang_data, fake, employee_id, *, as_of=None, new_hire=False, rng=random):
    """Create an opening-roster employee or a new starter at the given month."""
    as_of = as_of or date.today().replace(day=1)
    language = config.language
    low, high = config.age_range
    graduate = new_hire and rng.random() < config.graduate_share
    # Full-year windows work even for a single selected age. Leave at least one
    # prior month as an adult for opening-roster employees aged exactly 18.
    upper_age = max(low, min(25, high)) if graduate else high
    oldest = as_of - relativedelta(years=upper_age + 1)
    youngest = as_of - relativedelta(years=low)
    if not new_hire and low == 18:
        youngest -= relativedelta(months=1)
    birth = oldest + timedelta(days=rng.randint(1, (youngest - oldest).days))
    age = _age_on(birth, as_of)

    types = lang_data["emp_types"]
    permanent, contract, temporary = types["choices"]
    emp_type = permanent if graduate else rng.choices(types["choices"], weights=types["weights"])[0]
    if not new_hire and age < 26 and emp_type == permanent:
        graduate = rng.random() < (0.70 if language == "Japanese" else 0.35)

    positions = lang_data["positions"]["choices"]
    position = positions[0]
    if emp_type == permanent and not graduate:
        position = rng.choices(positions, weights=get_age_adjusted_position_weights(age, lang_data))[0]
    position_index = positions.index(position)
    contract_years = rng.randint(1, 3) if emp_type == contract else 0
    hire = as_of if new_hire else _prior_hire_date(
        as_of, birth, position_index, contract_years, graduate, language, rng
    )
    contract_end = None
    if emp_type == contract:
        contract_end = (hire + relativedelta(years=contract_years, days=-1)).isoformat()

    female = config.female_share
    other = min(0.02, 1 - female)
    gender = rng.choices(lang_data["genders"]["choices"], weights=[1 - female - other, female, other])[0]
    marriage_rate = next(
        rate for (start, end), rate in MARRIAGE_RATE_BY_AGE.items() if start <= age <= end
    )
    labels = ("新卒", "中途") if language == "Japanese" else ("New graduate", "Experienced")
    employee = {
        "emp_id": f"EMP{employee_id:06d}",
        "name": fake.name(),
        "birth_date": birth.isoformat(),
        "gender": gender,
        "org_lv1": rng.choice(lang_data["organizations"]["org_lv1"]),
        "emp_type": emp_type,
        "position": position,
        "hire_date": hire.isoformat(),
        "hire_type": labels[0 if graduate else 1],
        "resign_date": "2999-12-31",
        "resignation_reason": None,
        "contract_end_date": contract_end,
        "is_married": rng.random() < marriage_rate,
        "currency": config.currency,
        "salary": None,
        "job_grade": None,
        "engagement_score": None,
        "performance": None,
        "reviewed": False,
        "address": None,
    }
    departments = DEPARTMENT_WEIGHTS[language]
    department = rng.choices(list(departments), weights=list(departments.values()))[0]
    assign_department(employee, department, config, lang_data, rng)

    if emp_type != temporary:
        grade = f"Lv{position_index + 1}"
        age_factor = (age - low) / (high - low) if high > low else 0.5
        salary = calculate_salary(config.salary_range, grade, age_factor, currency=config.currency, rng=rng)
        if emp_type == contract:
            # Discount only the portion above the floor, avoiding a single
            # identical minimum salary for all fixed-term employees.
            floor = config.salary_range[0]
            salary = max(floor, round_salary(floor + (salary - floor) * 0.8, config.currency))
        employee["salary"] = min(salary, config.salary_range[1])
        employee["job_grade"] = grade
        mean = 70
        if (config.scenario in ("engagement", "attrition")
                and employee["org_lv2"] is not None and get_department_key(department) == "Engineering"):
            mean = 50
        score = max(0, min(100, round(rng.gauss(mean, 15))))
        employee["engagement_score"] = score
        employee["performance"] = get_performance_level(score)
        employee["address"] = rng.choice(lang_data["cities"]["major" if rng.random() < 0.8 else "other"])
    return employee


def validate_employee(employee, age_range, salary_range, lang_data, *, as_of=None):
    """Validate dates against the cohort month, never against today's age for historical data."""
    as_of = as_of or date.today().replace(day=1)
    hire_date = date.fromisoformat(employee["hire_date"])
    birth = date.fromisoformat(employee["birth_date"])
    if hire_date > as_of:
        return False, "Hire date is in the future"
    if _age_on(birth, hire_date) < 18:
        return False, "Under age 18 on hire date"
    if employee["resign_date"] < employee["hire_date"]:
        return False, "Resign date before hire date"
    if employee.get("contract_end_date") and employee["contract_end_date"] < as_of.isoformat():
        return False, "Expired contract"
    age = _age_on(birth, as_of)
    if not age_range[0] <= age <= age_range[1]:
        return False, f"Age out of range: {age}"
    salary = employee["salary"]
    if salary is not None and not salary_range[0] <= salary <= salary_range[1]:
        return False, f"Salary out of range: {salary}"
    score = employee["engagement_score"]
    if score is not None and not 0 <= score <= 100:
        return False, f"Engagement score out of range: {score}"
    path = employee.copy()
    adjust_organization_by_position(path, lang_data["positions"], employee["position"])
    if path != employee:
        return False, "Invalid hierarchy"
    return True, "OK"
