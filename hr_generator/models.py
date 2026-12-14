"""Data models for HR Data Generator."""
from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass
class GeneratorConfig:
    language: str
    employee_count: int
    num_months: int
    age_range: Tuple[int, int]
    salary_range: Tuple[int, int]
    resignation_rate: float = 0.10  # annual
    include_concurrent_positions: bool = False  # 兼務レコードを含むか
    concurrent_position_rate: float = 0.05  # 兼務者の割合 (5%)
    random_seed: Optional[int] = None
    # The first month is the opening roster. None ends the series this month.
    start_month: Optional[str] = None
    annual_hires: int = 0
    hiring_pattern: str = "seasonal"
    promotion_rate: float = 0.05
    salary_growth: float = 0.05
    female_share: float = 0.28
    graduate_share: float = 0.30
    org_depth: int = 4
    scenario: str = "workforce"
    currency: str = "JPY"
