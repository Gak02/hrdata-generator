"""Prompts and validation for bilingual, locally generated educational copy."""

import re

from web.search_guides import PROSE, _edition

_FIELDS = ("title", "description", "intro", "steps", "question", "answer", "pitfall")
SCHEMA = {
    "type": "object",
    "properties": {
        field: (
            {
                "type": "array",
                "minItems": 3,
                "maxItems": 7,
                "items": {"type": "string"},
            }
            if field == "steps"
            else {"type": "string"}
        )
        for field in _FIELDS
    },
    "required": list(_FIELDS),
    "additionalProperties": False,
}

_UNSAFE = re.compile(
    r"https?:|www\.|(?:[a-z0-9-]+\.)+(?:com|org|net|jp|io|dev|co|ai)\b"
    r"|\d(?:[\s()-]*\d){9}|\b(?:tel|email|password|API key)\b|電話番号|メールアドレス"
    r"|(?:pip install|curl |wget |sudo |javascript:|\x60\x60\x60)"
    r"|\b(?:select\s+(?:\*|[a-z_]+\s*[(,]).+\bfrom|drop table|insert into|delete from)\b"
    r"|\b(?:guarantee[ds]?|proves?|industry standard)\b|業界平均|必ず成功|保証します",
    re.IGNORECASE,
)
_JAPANESE = re.compile("[ぁ-んァ-ヶ一-龥]")


def prompt(brief: dict, lang: str) -> str:
    """Give the local writer a single public exercise and no data rows or results."""
    if lang not in {"ja", "en"}:
        raise ValueError("Unsupported language")
    placeholders = " ".join("{" + key + "}" for key in brief["expected"][lang])
    reference = (
        f"{brief['tool']} / {brief['format'].upper()} / 2025\n"
        f"{brief['brief']}\n{brief['query']}\n"
    )
    if brief["tool"] == "SQL":
        ja_help, en_help = "SQLは別に掲載します。", "SQL is shown separately."
    else:
        ja_help, en_help = (
            "SQLに頼らず指定のツールだけで完結させてください。",
            "Use only the requested tool without SQL.",
        )
    if lang == "ja":
        return (
            reference
            + f"""上記の架空の人事データを使う実習を日本語のJSONで書いてください。
title は短い題名、description は学べること、intro は業務の背景。
steps は正しい列名と条件を使う具体的な操作手順を日本語の文で3～5個。
question は集計値を問う文。answer は単位と意味を添えた解答。
answer に限り次の記号を全てそのまま使い、数字は書きません。
{placeholders}
pitfall は集計を間違える原因と対策。{ja_help} 架空の集計結果や例の数値は書きません。
実名、企業名、外部リンク、コード、記号 < > @ は禁止。"""
        )
    return (
        reference
        + f"""Write one English JSON tutorial using the fictional HR data above.
Give a concise title, a description of the skill and an intro with a work decision.
In steps give 3 to 5 clear actions with exact column names and filters.
Ask for all metrics in question. In answer explain the results with units.
Use every placeholder below verbatim in answer ONLY. No digits in answer.
{placeholders}
In pitfall give one counting mistake and its fix. {en_help} Do not invent counts or example results.
No names, employers, links, code or symbols < > @."""
    )


def validate_copy(item: dict, brief: dict, lang: str) -> dict:
    """Reject unsafe prose without echoing any generated text in diagnostics."""
    if (
        lang not in {"ja", "en"}
        or not isinstance(item, dict)
        or set(item) != set(_FIELDS)
    ):
        raise ValueError("Expected one complete localized exercise")
    # Share the site's exact step, title, plain-text and placeholder rules.
    _edition(
        dict(item, expected=brief["expected"][lang], query=brief["query"]),
        brief["tool"],
        lang == "ja",
    )
    texts = [item[key] for key in PROSE - {"answer"}] + item["steps"]
    if any(re.search("[{}]", value) for value in texts):
        raise ValueError("Placeholders belong in the answer only")
    answer = re.sub(r"\{[a-z][a-z0-9_]*\}", "", item["answer"])
    if re.search(r"\d", answer):
        raise ValueError("Use metric placeholders instead of digits in the answer")
    # Reject unexpected numeric claims outside the task, steps and calendar.
    numbers = set(re.findall(r"\d+", brief["brief"] + " " + brief["query"]))
    numbers.update({"0", "1", "2", "3", "4", "5", "11", "12", "2025"})
    for text in [*texts, answer]:
        if set(re.findall(r"\d+", text)) - numbers:
            raise ValueError("Unexpected numerical claim")
        if _UNSAFE.search(text):
            raise ValueError("Unsafe content or unverified claim")
        if len(text.strip()) < 5 or bool(_JAPANESE.search(text)) != (lang == "ja"):
            raise ValueError("Write a localized sentence in each field")
    if len(set(texts)) != len(texts):
        raise ValueError("Repeated exercise content")
    return item


def validate_editions(editions: dict, brief: dict) -> dict:
    if not isinstance(editions, dict) or editions.keys() != {"ja", "en"}:
        raise ValueError("Both languages are required")
    return {lang: validate_copy(item, brief, lang) for lang, item in editions.items()}
