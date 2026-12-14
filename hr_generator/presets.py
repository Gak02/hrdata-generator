"""Starting points for the eight exercises. Rates are assumptions, not benchmarks."""
from dataclasses import dataclass, replace
from datetime import datetime
from zoneinfo import ZoneInfo

from dateutil.relativedelta import relativedelta

from hr_generator.models import GeneratorConfig


@dataclass(frozen=True)
class Preset:
    title: tuple
    description: tuple
    months: int = 12
    hires: int = 48
    exits: int = 10
    promotions: int = 5
    raise_pct: int = 5
    women: int = 38
    graduates: int = 30
    pattern: str = "seasonal"
    metric: str = "closing"


PRESETS = {
    "workforce": Preset(
        ("人員の増減", "Workforce planning"),
        ("4月に採用を集中させ、毎月の入退社と在籍人数を追います。",
         "Follow hires, exits and headcount through an April intake."), pattern="april"),
    "attrition": Preset(
        ("離職と勤続年数", "Employee turnover"),
        ("離職が多い会社で、勤続年数や部門と退職の関係を調べます。",
         "Compare departures by tenure and department in a high-turnover company."),
        months=24, hires=56, exits=18, metric="exits"),
    "pay": Preset(
        ("等級別の給与", "Compensation"),
        ("2回の年次改定を挟んで、等級別の年収分布を比較します。",
         "Explore pay by grade across two annual reviews."), months=24, raise_pct=7, metric="salary"),
    "engagement": Preset(
        ("エンゲージメント", "Engagement"),
        ("開発部門のスコアを低めに設定し、部門別の推移と退職を調べます。",
         "Investigate lower engagement in Engineering and compare exits over time."),
        months=18, exits=13, metric="engagement"),
    "performance": Preset(
        ("人事評価と昇格", "Performance"),
        ("昇格が多い設定で、評価と年収の変化を追います。",
         "Trace ratings, promotions and pay across annual review cycles."),
        months=36, promotions=15, raise_pct=6, metric="promotions"),
    "diversity": Preset(
        ("多様性と管理職", "Diversity & inclusion"),
        ("女性の構成比を約50%に設定し、等級や部門による違いを見ます。",
         "Start near gender parity and compare representation by grade and department."),
        women=50, graduates=45, metric="female_share"),
    "growth": Preset(
        ("急成長スタートアップ", "Rapid growth"),
        ("採用を後半に増やし、組織の拡大を追います。",
         "Increase hiring over time to model an expanding company."),
        months=24, hires=180, exits=7, promotions=12, graduates=15, pattern="growth"),
    "reorg": Preset(
        ("組織再編", "Reorganisation"),
        ("期間の中間に部門異動を集中させ、再編前後の人員構成を比較します。",
         "Compare staffing before and after a mid-period reorganisation."),
        months=18, hires=24, exits=6, pattern="uniform", metric="transfers"),
}

# Interpreted as local units. These presets do not perform FX conversions.
SALARIES = {
    "JPY": (4_000_000, 10_000_000, 100_000),
    "USD": (45_000, 150_000, 1_000),
    "GBP": (30_000, 100_000, 1_000),
    "EUR": (35_000, 120_000, 1_000),
}

QUALITY = {
    "clean": ("クリーン", "Clean"),
    "missing": ("欠損値", "Missing values"),
    "duplicates": ("重複レコード", "Duplicate rows"),
    "inconsistent": ("表記揺れ", "Inconsistent formatting"),
    "outliers": ("外れ値", "Outliers"),
    "mixed": ("複合（最大4種類）", "Mixed issues"),
}

PATTERNS = {
    "april": ("4月に集中", "April intake"),
    "seasonal": ("季節に応じて変動", "Seasonal"),
    "uniform": ("均等", "Even"),
    "growth": ("後半に増加", "Accelerating"),
}


def preset_config(scenario="workforce", language="Japanese", today=None, **overrides):
    p = PRESETS[scenario]
    today = today or datetime.now(ZoneInfo("Asia/Tokyo")).date()
    start = (today.replace(day=1) - relativedelta(months=p.months-1)).strftime("%Y-%m")
    currency = "JPY" if language == "Japanese" else "USD"
    config = GeneratorConfig(
        language=language, employee_count=300, num_months=p.months,
        age_range=(25, 55), salary_range=SALARIES[currency][:2],
        scenario=scenario, random_seed=42, start_month=start, currency=currency,
        annual_hires=p.hires, hiring_pattern=p.pattern, resignation_rate=p.exits/100,
        promotion_rate=p.promotions/100, salary_growth=p.raise_pct/100,
        female_share=p.women/100, graduate_share=p.graduates/100,
    )
    return replace(config, **overrides)
