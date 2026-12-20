"""Prompts and validation for bilingual, locally generated educational copy."""

import re

from web.search_guides import PROSE, _edition

_FIELDS = ("title", "description", "intro", "steps", "question", "answer", "pitfall")
_WRITTEN = ("title", "description", "intro", "question", "pitfall")
SCHEMA = {
    "type": "object",
    "properties": {field: {"type": "string"} for field in _WRITTEN},
    "required": list(_WRITTEN),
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
    reference = (
        f"{brief['tool']} / {brief['format'].upper()} / 2025\n{brief['brief']}\n"
    )
    if lang == "ja":
        return reference + """架空の人事データで学ぶ実習を日本語のJSONで書いてください。
title はツールと集計の目的が分かる短い題名です。
description は読者が習得する技能を説明する一文です。
intro は担当者がどんな判断にこの集計を使うかを説明します。
question は集計対象を明確にして、求める数値を全て問う文です。
pitfall は二重計上や対象の取り違えなどの具体的な失敗例と防ぎ方です。
手順と解答は別に掲載します。実名、数値の例、コード、リンクは含めません。"""
    return (
        reference
        + """Write a concise English JSON tutorial about this fictional HR dataset.
Use a short title naming the tool and the task. In description, state the skill the reader will learn.
In intro, explain a work decision that calls for this analysis.
In question, ask for all the requested metrics in plain language.
In pitfall, explain one specific counting mistake and how to avoid it.
Steps and answers are supplied separately. Omit names, example results, code, variables and links."""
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
