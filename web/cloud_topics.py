"""Map search demand to reviewed, reproducible exercises without relaying queries."""

import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass

from hr_generator.analytics import closing_snapshot
from hr_generator.exports import build_tables
from hr_generator.results import Result


@dataclass(frozen=True)
class Topic:
    scenario: str
    tool: str
    group: str
    format: str
    brief: str
    query: str
    expected: Callable[[Result], dict]


def _closing(result):
    return closing_snapshot(result.clean, "2025-12-01")


def _tenure(result):
    hired = _closing(result).hire_date
    return {
        "under_one": int(hired.ge("2025-01-01").sum()),
        "one_to_four": int(hired.between("2021-01-01", "2024-12-31").sum()),
        "five_plus": int(hired.lt("2021-01-01").sum()),
    }


def _age(result):
    born = _closing(result).birth_date
    return {
        "under_forty": int(born.ge("1986-01-01").sum()),
        "forty_plus": int(born.lt("1986-01-01").sum()),
    }


def _contracts(result):
    ends = _closing(result).contract_end_date.dropna()
    return {"dated": len(ends), "due": int(ends.str.startswith("2026-").sum())}


def _employment(result):
    counts = _closing(result).emp_type.value_counts()
    return {
        "regular": int(counts.get("正社員", counts.get("Full-time"))),
        "contract": int(counts.get("契約社員", counts.get("Contract"))),
        "temporary": int(counts.get("派遣社員", counts.get("Temporary"))),
    }


def _graduates(result):
    people = result.clean.drop_duplicates("emp_id")
    hires = people[people.hire_date.ge("2025-01-01")]
    grads = int(hires.hire_type.isin(["New graduate", "新卒"]).sum())
    return {"graduates": grads, "experienced": len(hires) - grads}


def _pay(result):
    pay = _closing(result).salary
    return {
        "covered": int(pay.count()),
        "missing": int(pay.isna().sum()),
        "annual": int(pay.sum()),
    }


def _bonus(result):
    # Independently apply the review policy to the flat data.
    frame = result.clean
    rows = frame[frame.is_primary_position & frame.reviewed & frame.salary.notna()]
    rates = rows.performance.map({"S": 0.12, "A": 0.08, "B": 0.05, "C": 0})
    decimals = 0 if result.config.currency == "JPY" else 2
    amounts = (rows.salary * rates).round(decimals)
    total = round(float(amounts.sum()), decimals)
    return {
        "recipients": int(amounts.gt(0).sum()),
        "total": total if decimals else int(total),
    }


def _reasons(result):
    reasons = result.clean.resignation_reason.dropna()
    voluntary = reasons.str.startswith(("Voluntary - ", "自己都合 - "))
    return {
        "exits": len(reasons),
        "voluntary": int(voluntary.sum()),
        "career": int(
            reasons.isin(
                ["Voluntary - Career Change", "自己都合 - キャリアチェンジ"]
            ).sum()
        ),
    }


def _sources(result):
    applications = build_tables(result.clean, result.config)["Recruitment"]
    hired = applications[applications.hire_date.ge("2025-01-01")]
    counts = hired.source.value_counts()
    return {
        "hires": len(hired),
        "referrals": int(counts["referral"]),
        "agencies": int(counts["agency"]),
    }


def _distinct(result):
    primary = result.clean[result.clean.is_primary_position]
    return {"employee_months": len(primary), "people": int(primary.emp_id.nunique())}


def _turnover(result):
    exits = int(result.metrics.exits.sum())
    opening = int(result.metrics.opening.iloc[0])
    return {
        "opening": opening,
        "exits": exits,
        "percent": round(100 * exits / opening, 1),
    }


def _promotions(result):
    rows = result.clean[
        result.clean.is_primary_position & result.clean.job_grade.notna()
    ]
    grades = rows.pivot(index="emp_id", columns="base_date", values="job_grade")
    comparable = grades[["2025-11-01", "2025-12-01"]].dropna()
    return {
        "comparable": len(comparable),
        "promotions": int(result.metrics.promotions.iloc[-1]),
    }


_END = """FROM Roster
WHERE base_date = '2025-12-01' AND is_primary_position = 'True'
  AND resign_date = '2999-12-31';"""

_EXCEL = (
    "Use the 2025 XLSX as an Excel table. Dates are ISO text. Filter base_date to "
    "2025-12-01, is_primary_position to TRUE and resign_date to 2999-12-31 to "
    "exclude December departures. Use a PivotTable from the entire source table "
    "with those filters inside the PivotTable and Count of emp_id as Values. "
)

TOPICS = {
    "tenure-bands": Topic(
        "workforce",
        "Excel",
        "analysis",
        "xlsx",
        _EXCEL
        + "How many year-end employees are in each tenure band for onboarding planning? "
        "Add a helper column to the source using the first four characters of hire_date as a numeric "
        "year. Use that column as Rows, grouping 2025 as under_one, 2021 through 2024 as one_to_four "
        "and earlier years as five_plus. The reference date is Dec 31, 2025. Do not use today's date.",
        """SELECT SUM(CASE WHEN hire_date >= '2025-01-01' THEN 1 ELSE 0 END) AS under_one,
       SUM(CASE WHEN hire_date BETWEEN '2021-01-01' AND '2024-12-31' THEN 1 ELSE 0 END) AS one_to_four,
       SUM(CASE WHEN hire_date < '2021-01-01' THEN 1 ELSE 0 END) AS five_plus
"""
        + _END,
        _tenure,
    ),
    "age-profile": Topic(
        "workforce",
        "Excel",
        "analysis",
        "xlsx",
        _EXCEL
        + "Count employees under 40 and aged 40 or over at Dec 31, 2025 for a workforce "
        "age profile. In a source helper column subtract the numeric birth year (first four "
        "characters of birth_date) from 2025. Group ages in Rows into 0–39 and 40–79. All birthdays "
        "have occurred by year-end. On a different reference date check month and day too.",
        """SELECT SUM(CASE WHEN birth_date >= '1986-01-01' THEN 1 ELSE 0 END) AS under_forty,
       SUM(CASE WHEN birth_date < '1986-01-01' THEN 1 ELSE 0 END) AS forty_plus
"""
        + _END,
        _age,
    ),
    "contract-renewals": Topic(
        "growth",
        "Excel",
        "analysis",
        "xlsx",
        _EXCEL
        + "Plan the contract review workload. Count year-end employees with a recorded "
        "contract_end_date (dated), and those within that group whose term ends during 2026 (due). "
        "Use the first four characters of nonblank contract_end_date as a source helper column, "
        "place that year in Rows, exclude blanks and compare the grand total with the 2026 row. "
        "A planned end date can change at renewal. It does not confirm departure.",
        """SELECT COUNT(contract_end_date) AS dated,
       SUM(CASE WHEN contract_end_date BETWEEN '2026-01-01' AND '2026-12-31' THEN 1 ELSE 0 END) AS due
""" + _END,
        _contracts,
    ),
    "employment-mix": Topic(
        "workforce",
        "Excel",
        "tools",
        "xlsx",
        _EXCEL
        + "Build an employment mix table for staffing. Place emp_type in Rows. Count "
        "regular (正社員 or Full-time), contract (契約社員 or Contract) and temporary (派遣社員 "
        "or Temporary) employees. Use the labels for the file language. Counting salaries would "
        "omit temporary workers. The categories reflect this simulation.",
        """SELECT SUM(CASE WHEN emp_type IN ('正社員', 'Full-time') THEN 1 ELSE 0 END) AS regular,
       SUM(CASE WHEN emp_type IN ('契約社員', 'Contract') THEN 1 ELSE 0 END) AS contract,
       SUM(CASE WHEN emp_type IN ('派遣社員', 'Temporary') THEN 1 ELSE 0 END) AS temporary
"""
        + _END,
        _employment,
    ),
    "graduate-hiring": Topic(
        "growth",
        "Excel",
        "tools",
        "xlsx",
        "Compare 2025 new graduate (新卒 or New graduate) and experienced (中途 or Experienced) "
        "hires for training plans. Use the XLSX in Excel. Add a helper column testing equality "
        "of hire_date and base_date, both ISO text. Start dates are the first of the month here. "
        "Build a PivotTable filtered to TRUE on that flag and is_primary_position. Use hire_type "
        "as Rows and Count of emp_id as Values. Include people who later left. A hire year filter "
        "alone repeats employees on later monthly rosters.",
        """SELECT SUM(CASE WHEN hire_type IN ('新卒', 'New graduate') THEN 1 ELSE 0 END) AS graduates,
       SUM(CASE WHEN hire_type IN ('中途', 'Experienced') THEN 1 ELSE 0 END) AS experienced
FROM Roster
WHERE is_primary_position = 'True' AND hire_date = base_date;""",
        _graduates,
    ),
    "salary-budget": Topic(
        "pay",
        "SQL",
        "analysis",
        "csv",
        "Measure the total known annual salary budget at year-end. Load the CSV as Roster, dates "
        "and flags as text, salary numeric, blanks NULL. Choose December primary positions still "
        "employed after month end. Count recorded and missing salaries, then sum known annual rates "
        "(JPY in Japanese, USD in English). Blanks represent excluded temporary pay, not zero cost. "
        "Adding all months overstates annual rates. This is not actual payroll paid.",
        """SELECT COUNT(salary) AS covered, COUNT(*) - COUNT(salary) AS missing,
       SUM(salary) AS annual
""" + _END,
        _pay,
    ),
    "bonus-budget": Topic(
        "performance",
        "SQL",
        "analysis",
        "zip",
        "Budget simulated bonuses. Load Compensation.csv from the ZIP as Compensation, "
        "bonus_amount numeric and blanks NULL. Count distinct employees receiving a positive "
        "bonus and sum those payments over 2025 in JPY for Japanese or USD for English. Bonus "
        "is recorded only at reviews, with zero and missing values elsewhere. Avoid adding the "
        "repeated annual salary field. The bonus schedule is a fictional assumption.",
        """SELECT COUNT(DISTINCT emp_id) AS recipients, SUM(bonus_amount) AS total
FROM Compensation
WHERE bonus_amount > 0;""",
        _bonus,
    ),
    "exit-reasons": Topic(
        "attrition",
        "SQL",
        "analysis",
        "zip",
        "Count all 2025 exits, voluntary exits and career changes within voluntary exits. "
        "Import Resignation.csv from the ZIP as Resignation, one record per leaver. Identify "
        "the three voluntary labels in resignation_reason and the specific career-change label. "
        "Both file languages appear in the SQL so it works for either download. The groups are "
        "nested. Never add these three counts or infer actual causes from synthetic categories.",
        """SELECT COUNT(*) AS exits,
       SUM(CASE WHEN resignation_reason IN (
           'Voluntary - Career Change', 'Voluntary - Personal Reasons', 'Voluntary - Relocation',
           '自己都合 - キャリアチェンジ', '自己都合 - 個人的理由', '自己都合 - 転居'
       ) THEN 1 ELSE 0 END) AS voluntary,
       SUM(CASE WHEN resignation_reason IN ('Voluntary - Career Change', '自己都合 - キャリアチェンジ')
                THEN 1 ELSE 0 END) AS career
FROM Resignation;""",
        _reasons,
    ),
    "hiring-channels": Topic(
        "growth",
        "SQL",
        "analysis",
        "zip",
        "Compare referral and agency hires out of all 2025 hires. Import Recruitment.csv "
        "from the ZIP as Recruitment with ISO text dates. Count hired applications by source "
        "using hire_date, not application_date. Exclude pre-period hires. Other channels also "
        "contribute to total hires. Volumes alone cannot measure channel efficiency or cost.",
        """SELECT COUNT(*) AS hires,
       SUM(CASE WHEN source = 'referral' THEN 1 ELSE 0 END) AS referrals,
       SUM(CASE WHEN source = 'agency' THEN 1 ELSE 0 END) AS agencies
FROM Recruitment
WHERE outcome = 'hired' AND hire_date BETWEEN '2025-01-01' AND '2025-12-31';""",
        _sources,
    ),
    "distinct-employees": Topic(
        "workforce",
        "SQL",
        "tools",
        "csv",
        "For a year-wide training invitation list count unique employees who appeared at least "
        "once, then compare this count with employee-months. Import the CSV as Roster with emp_id "
        "and is_primary_position as text. Use COUNT and COUNT DISTINCT for the 2025 primary records. "
        "Someone present all year contributes twelve months and one unique person. This includes "
        "anyone who left and must not be read as December headcount.",
        """SELECT COUNT(*) AS employee_months, COUNT(DISTINCT emp_id) AS people
FROM Roster
WHERE is_primary_position = 'True';""",
        _distinct,
    ),
    "annual-turnover": Topic(
        "attrition",
        "SQL",
        "analysis",
        "csv",
        "Calculate 2025 turnover using all departures divided by January opening headcount, "
        "expressed as a percent to one decimal. Load the CSV as Roster with ISO dates and flags "
        "as text. There are no hires in the opening month. Use primary positions and count distinct "
        "leavers including hires who left within the year. The active marker is 2999-12-31. "
        "Specify this denominator explicitly. It differs from average headcount and from the "
        "share of the January cohort lost.",
        """WITH counts AS (
    SELECT COUNT(DISTINCT CASE WHEN base_date = '2025-01-01' THEN emp_id END) AS opening,
           COUNT(DISTINCT CASE WHEN resign_date <> '2999-12-31' THEN emp_id END) AS exits
    FROM Roster
    WHERE is_primary_position = 'True'
)
SELECT opening, exits, ROUND(100.0 * exits / opening, 1) AS percent
FROM counts;""",
        _turnover,
    ),
    "grade-promotions": Topic(
        "performance",
        "SQL",
        "analysis",
        "zip",
        "Count promotions by matching November and December primary assignments. Load "
        "Monthly_Snapshot.csv from the ZIP as Monthly_Snapshot, flags and dates as text. "
        "Self-join by emp_id and require job_grade in both months. Count matched people and those "
        "moving up. Text ordering is valid only for the single-digit grades Lv1 to Lv6 here. "
        "Compare start-of-month records including December leavers. A raise alone is not a promotion.",
        """SELECT COUNT(*) AS comparable,
       SUM(CASE WHEN d.job_grade > n.job_grade THEN 1 ELSE 0 END) AS promotions
FROM Monthly_Snapshot AS n
JOIN Monthly_Snapshot AS d ON d.emp_id = n.emp_id
WHERE n.base_date = '2025-11-01' AND d.base_date = '2025-12-01'
  AND n.is_primary_position = 'True' AND d.is_primary_position = 'True'
  AND n.job_grade IS NOT NULL AND d.job_grade IS NOT NULL;""",
        _promotions,
    ),
}


# Consume the entire query with a closed vocabulary. Unknown names, brands,
# instructions or extra words invalidate a match, even alongside a valid phrase.
_PHRASES = {
    "tenure-bands": ("勤続年数", "勤続期間", "在籍年数", "tenure", "length of service"),
    "age-profile": (
        "年齢構成",
        "年齢分布",
        "年代別",
        "年齢別",
        "age distribution",
        "age profile",
        "age bands",
        "age groups",
    ),
    "contract-renewals": (
        "契約更新",
        "契約満了",
        "契約期限",
        "契約終了日",
        "contract renewal",
        "contract renewals",
        "contract expiry",
        "contract expiration",
    ),
    "employment-mix": (
        "雇用形態",
        "雇用区分",
        "employment mix",
        "employment type",
        "employment types",
        "contract types",
    ),
    "graduate-hiring": (
        "新卒採用",
        "新卒中途",
        "新卒と中途",
        "graduate hiring",
        "graduate hires",
        "graduate recruitment",
    ),
    "salary-budget": (
        "給与総額",
        "給与合計",
        "年収合計",
        "年俸総額",
        "salary budget",
        "salary total",
        "total salary",
        "total annual salary",
    ),
    "bonus-budget": ("賞与", "ボーナス", "bonus", "bonuses"),
    "exit-reasons": (
        "退職理由",
        "離職理由",
        "exit reasons",
        "resignation reasons",
        "reasons for leaving",
        "reasons for attrition",
    ),
    "hiring-channels": (
        "採用経路",
        "採用チャネル",
        "採用ルート",
        "応募経路",
        "source of hire",
        "hiring source",
        "hiring sources",
        "hiring channels",
        "recruitment sources",
        "recruitment channels",
    ),
    "distinct-employees": (
        "実人数",
        "重複なし",
        "重複除外",
        "重複を除く",
        "ユニーク数",
        "count distinct",
        "distinct",
        "unique",
    ),
    "annual-turnover": ("離職率", "退職率", "turnover rate", "attrition rate"),
    "grade-promotions": (
        "昇格",
        "等級変更",
        "promotion",
        "promotions",
        "grade changes",
    ),
}


def _words(value: str) -> set[str]:
    return set(value.split())


_HR = _words(
    "社員 従業員 社員数 従業員数 人事 人員 職員 社員名簿 社員番号 "
    "employee employees hr staff workforce headcount personnel"
)
_EXERCISE = _words(
    "練習 例題 演習 集計 分析 計算 数え方 求め方 算出 カウント エクセル ピボット ピボットテーブル "
    "sql excel csv xlsx query queries calculate calculation analysis count pivot practice exercise exercises "
    "ダミーデータ サンプルデータ データセット dataset datasets"
) | {"sample data", "dummy data", "synthetic data"}
_CONNECTORS = _words(
    "データ サンプル ダミー 表 例 方法 使い方 の を で と 別 ごと に 年間 人数 件数 数 構成 比較 分布 "
    "区分 分類 階級 予算 総額 合計 支給額 見込み 管理 採用人数 "
    "new annual yearly id ids data sample dummy synthetic analytics table distribution bands groups band group by total budget amount "
    "payments costs planning and in with for how to of a an the example examples"
)
_INTENT = {term: slug for slug, terms in _PHRASES.items() for term in terms}
# Longest terms first so "count distinct" wins over "count". Latin terms
# must be complete words, even when adjacent to Japanese or full-width text.
_TOKEN = re.compile(
    "|".join(
        rf"(?<![a-z]){re.escape(term)}(?![a-z])" if term.isascii() else re.escape(term)
        for term in sorted(
            _HR | _EXERCISE | _CONNECTORS | _INTENT.keys(), key=len, reverse=True
        )
    )
)


def match_intent(query: str) -> str | None:
    """Return only a catalog ID for a single relevant, supported exercise."""
    if not isinstance(query, str) or not 1 <= len(query) <= 120:
        return None
    text = unicodedata.normalize("NFKC", query).casefold()
    if not re.fullmatch(r"[a-zぁ-んァ-ヶ一-龥ー ]+", text):
        return None
    text = re.sub(r"(?<=[ぁ-んァ-ヶ一-龥ー]) +(?=[ぁ-んァ-ヶ一-龥ー])", "", text)
    text = " ".join(text.split())
    words = _TOKEN.findall(text)
    if "".join(words).replace(" ", "") != text.replace(" ", ""):
        return None
    terms = set(words)
    choices = {_INTENT[word] for word in terms & _INTENT.keys()}
    if len(choices) != 1 or not terms & _EXERCISE:
        return None
    slug = choices.pop()
    # These keywords alone can also refer to unrelated sectors or tasks.
    if (
        slug
        in {
            "age-profile",
            "contract-renewals",
            "distinct-employees",
            "grade-promotions",
            "bonus-budget",
        }
        and not terms & _HR
    ):
        return None
    topic = TOPICS[slug]
    if (
        terms & {"エクセル", "ピボット", "ピボットテーブル", "pivot", "excel", "xlsx"}
        and topic.tool != "Excel"
    ):
        return None
    if ("sql" in terms and topic.tool != "SQL") or (
        "csv" in terms and topic.format == "xlsx"
    ):
        return None
    return slug
