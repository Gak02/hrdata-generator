"""Practice guides pair an editorial brief with a reproducible worked example."""

from collections.abc import Callable
from dataclasses import dataclass

from hr_generator.results import Result


@dataclass(frozen=True)
class Article:
    tool: str
    title: str
    description: str
    intro: str
    steps: tuple[str, ...]
    question: str
    answer: str
    pitfall: str
    code: str = ""
    code_label: str = ""


@dataclass(frozen=True)
class Guide:
    slug: str
    scenario: str
    formats: tuple[str, ...]
    write: Callable[[Result, bool], Article]
    mode: str = "clean"
    week: int = 0
