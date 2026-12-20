"""Compose two-cohort checks only from approved synthetic roster fields."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from hr_generator.analytics import closing_snapshot
from hr_generator.results import Result

_HIGH = ("S", "A")
_MANAGERS = ("Lv3", "Lv4", "Lv5", "Lv6")
_VALUES = {
    "pay": ("salary", ()),
    "engagement": ("engagement_score", ()),
    "ratings": ("performance", _HIGH),
    "management": ("job_grade", _MANAGERS),
    "headcount": ("emp_id", ()),
}
_EXCLUDED = {
    ("management", "grade"),
    ("ratings", "rating"),
    ("engagement", "department"),
    ("pay", "grade"),
    ("headcount", "employment"),
    ("headcount", "age"),
    ("headcount", "tenure"),
    ("headcount", "department"),
}


@dataclass(frozen=True)
class _Categories:
    field: str
    a: tuple[str, ...]
    b: tuple[str, ...]
    ja: tuple[str, str]
    en: tuple[str, str]
    instructions: tuple[str, str]


_CATEGORIES = {
    "employment": _Categories(
        "emp_type",
        ("正社員", "Full-time"),
        ("契約社員", "Contract"),
        ("正社員", "契約社員"),
        ("full-time staff", "contract staff"),
        (
            "emp_type の正社員を A、契約社員を B として集計し、派遣社員はこの比較から外します。",
            "Use Full-time in emp_type for A and Contract for B. Exclude Temporary from this comparison.",
        ),
    ),
    "hiring": _Categories(
        "hire_type",
        ("新卒", "New graduate"),
        ("中途", "Experienced"),
        ("新卒入社者", "中途入社者"),
        ("graduate hires", "experienced hires"),
        (
            "hire_type の新卒を A、中途を B とします。入社年を問わず年末在籍者を対象とします。",
            "Use New graduate in hire_type for A and Experienced for B, regardless of hire year.",
        ),
    ),
    "grade": _Categories(
        "job_grade",
        ("Lv1", "Lv2"),
        _MANAGERS,
        ("等級一〜二", "等級三〜六"),
        ("grades one and two", "grades three to six"),
        (
            "job_grade の Lv1 と Lv2 を A、Lv3 から Lv6 を B にまとめます。空欄はどちらにも含めません。",
            "Group Lv1 and Lv2 in job_grade into A and Lv3 through Lv6 into B. Exclude blank grades.",
        ),
    ),
    "department": _Categories(
        "org_lv2",
        ("エンジニアリング", "Engineering"),
        ("営業・マーケティング", "Sales & Marketing"),
        ("エンジニアリング", "営業・マーケティング"),
        ("Engineering", "Sales & Marketing"),
        (
            "org_lv2 のエンジニアリングを A、営業・マーケティングを B とし、ほかの部門と空欄は除きます。",
            "Use Engineering in org_lv2 for A and Sales & Marketing for B. Exclude other departments and blanks.",
        ),
    ),
    "rating": _Categories(
        "performance",
        _HIGH,
        ("B", "C"),
        ("評価S・A群", "評価B・C群"),
        ("ratings S and A", "ratings B and C"),
        (
            "年末時点の performance が S または A の人をグループ A、B または C の人をグループ B にまとめます。空欄は除き、reviewed で絞り込みません。",
            "Use year-end performance values S and A for group A and B and C for group B. Exclude blanks and leave reviewed unfiltered.",
        ),
    ),
}


def threshold_words(number: int) -> tuple[str, str]:
    """Spell thresholds in labels so results have only verified numeric slots."""
    digits = "〇一二三四五六七八九"
    ones = [
        "zero",
        "one",
        "two",
        "three",
        "four",
        "five",
        "six",
        "seven",
        "eight",
        "nine",
        "ten",
    ]
    if type(number) is not int or not (1 <= number <= 10 or 30 <= number <= 50):
        raise ValueError("Unsupported threshold label")
    if number <= 10:
        return ("十" if number == 10 else digits[number]), ones[number]
    tens, unit = divmod(number, 10)
    ja = digits[tens] + "十"
    en = {3: "thirty", 4: "forty", 5: "fifty"}[tens]
    if unit:
        ja += digits[unit]
        en += "-" + ones[unit]
    return ja, en


def _in(field, values):
    # Both field and values are internal constants. Never accept free-form SQL.
    return field + " IN (" + ", ".join(f"'{v}'" for v in values) + ")"


@dataclass(frozen=True)
class Comparison:
    measure: str
    axis: str
    cutoff: int | None
    query: str
    groups: dict[str, tuple[str, str]]
    filters: dict[str, str]

    def expected(self, result: Result) -> dict:
        """Recompute from the generator rather than interpreting the SQL."""
        roster = closing_snapshot(result.clean, "2025-12-01")
        column, positive = _VALUES[self.measure]
        values = roster[column].dropna()
        if self.cutoff is None:
            group = _CATEGORIES[self.axis]
            labels = roster.loc[values.index, group.field]
            masks = (labels.isin(group.a), labels.isin(group.b))
        else:
            field = "birth_date" if self.axis == "age" else "hire_date"
            years = 2025 - roster.loc[values.index, field].str[:4].astype(int)
            masks = (years.lt(self.cutoff), years.ge(self.cutoff))

        metrics = {}
        for suffix, mask in zip(("a", "b"), masks):
            sample = values[mask]
            n = len(sample)
            if not n:
                raise ValueError("Cannot compare empty cohorts")
            metrics[f"n_{suffix}"] = n
            if self.measure != "headcount":
                total = (
                    Decimal(int(sample.isin(positive).sum()) * 100)
                    if positive
                    else sum(Decimal(str(value)) for value in sample)
                )
                metrics[f"value_{suffix}"] = float(
                    (total / n).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
                )
        return metrics


def _by_year(axis: str, cutoff: int | None):
    age = axis == "age"
    lower, upper = (30, 50) if age else (1, 10)
    if type(cutoff) is not int or not lower <= cutoff <= upper:
        raise ValueError("Unsupported comparison threshold")
    field = "birth_date" if age else "hire_date"
    # All birthdays and service anniversaries have occurred by December 31.
    year = 2026 - cutoff
    threshold = f"'{year}-01-01'"
    conditions = (f"{field} >= {threshold}", f"{field} < {threshold}")
    ja, en = threshold_words(cutoff)
    ja_label = f"{ja}歳" if age else f"勤続{ja}年"
    tenure = f"{en} year{'s' if cutoff > 1 else ''} of service"
    groups = {
        "ja": (ja_label + "未満", ja_label + "以上"),
        "en": (
            (f"under age {en}", f"age {en} or older")
            if age
            else (f"under {tenure}", f"at least {tenure}")
        ),
    }
    filters = {
        "ja": (
            f"{field} の先頭4文字を年の数値に変換します。{year}年以降なら A（{ja_label}未満）、"
            f"それより前なら B（{ja_label}以上）です。2025年末を基準にします。"
        ),
        "en": (
            f"Read the first four characters of {field} as a numeric year. "
            f"At the end of 2025, years from {year} onwards belong in A ({groups['en'][0]}). "
            f"Earlier years belong in B ({groups['en'][1]})."
        ),
    }
    return conditions, groups, filters


def comparison(measure: str, axis: str, cutoff: int | None = None) -> Comparison:
    """Build a bilingual comparison using a canonical metric, axis and cutoff."""
    if (
        not isinstance(measure, str)
        or not isinstance(axis, str)
        or measure not in _VALUES
        or (measure, axis) in _EXCLUDED
    ):
        raise ValueError("Unsupported comparison")
    if axis in ("age", "tenure"):
        conditions, groups, filters = _by_year(axis, cutoff)
    elif axis in _CATEGORIES and cutoff is None:
        category = _CATEGORIES[axis]
        conditions = (_in(category.field, category.a), _in(category.field, category.b))
        groups = {"ja": category.ja, "en": category.en}
        filters = {"ja": category.instructions[0], "en": category.instructions[1]}
    else:
        raise ValueError("Unsupported comparison axis")

    column, positive = _VALUES[measure]
    expression = (
        f"CASE WHEN {_in(column, positive)} THEN 100.0 ELSE 0.0 END"
        if positive
        else column
    )
    projections = []
    for suffix, condition in zip(("a", "b"), conditions):
        projections.append(f"COUNT(CASE WHEN {condition} THEN 1 END) AS n_{suffix}")
        if measure != "headcount":
            projections.append(
                f"ROUND(AVG(CASE WHEN {condition} THEN {expression} END), 1) AS value_{suffix}"
            )
    query = "SELECT " + ",\n       ".join(projections) + f"""
FROM Roster
WHERE base_date = '2025-12-01' AND is_primary_position = 'True'
  AND resign_date = '2999-12-31' AND {column} IS NOT NULL;"""
    return Comparison(measure, axis, cutoff, query, groups, filters)
