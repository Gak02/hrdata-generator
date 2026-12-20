"""Exercise new topic discovery, private rehearsal and publication gates."""

import base64
import json
from contextlib import nullcontext
from datetime import datetime
from itertools import product

import pytest

from web import cloud_model, cloud_publish, cloud_search, guides, opportunities
from web.cloud_topics import TOPICS
from web.cloud_writer import validate_copy
from web.comparison_data import threshold_words
from web.comparisons import discover, family, resolve

NOW = datetime(2026, 12, 16, 10, tzinfo=guides.JST)


def signal(q, views=3):
    return {"keys": [q], "impressions": views, "clicks": 0, "position": 8.0}


@pytest.fixture(autouse=True)
def isolate(tmp_path, monkeypatch):
    monkeypatch.setattr(opportunities, "EDITORIAL", tmp_path / "articles")


def test_discovery_rank_and_semantic_duplicates():
    ja = signal("SQL 勤続年数別 平均年収")
    en = signal("average salary by tenure sql")
    backup = signal("雇用形態別 エンゲージメント 平均 エクセル", 5)
    assert cloud_search.rank([ja]) == "no_candidate"
    winner = cloud_search.rank([ja, en, backup])
    assert winner == "pay-by-tenure-five-sql" and winner not in TOPICS
    assert cloud_search.rank([ja, signal("平均年収 部門別")]) == "no_candidate"
    opportunities.EDITORIAL.mkdir()
    (opportunities.EDITORIAL / "pay-by-tenure-three-excel.json").touch()
    assert cloud_search.rank([ja, en, backup]) == "engagement-by-employment-excel"
    assert cloud_search.rank([ja, en]) == "no_candidate"
    assert (
        cloud_search.rank([signal("employee count distinct sql", 6)])
        == "distinct-employees"
    )


@pytest.mark.parametrize(
    "q",
    [
        "SQL 年収の平均 勤続3年未満 https://example.org",
        "株式会社テスト 年齢別 管理職比率",
        "age by engagement and salary",
        "部門別エンゲージメント 平均 SQL",
        "job grade average salary",
        "SQL 勤続3年未満 平均年収 123456",
        "管理職比率 等級別",
    ],
)
def test_unusable_demand_is_not_published(q):
    assert cloud_search.rank([signal(q, 80)]) == "no_candidate"


@pytest.mark.parametrize(
    "slug",
    [
        "unknown-by-age-forty-sql",
        "pay-by-age--sql",
        "pay-by-age-one-sql",
        "pay-by-salary-sql",
        "pay-by-hiring-six-excel",
        "ratings-by-hiring-csv",
        "pay-by-age-forty-sql/../",
        "pay-by-department-SQL",
        "pay-by-age-40-sql",
    ],
)
def test_runner_rejects_noncanonical_components(slug):
    with pytest.raises(ValueError):
        resolve(slug)


def prose(lang):
    return {
        "title": "架空の社員名簿で集計の練習" if lang == "ja" else "Analysis practice",
        "description": (
            "グループを分けて集計する方法を学びます。"
            if lang == "ja"
            else "Practise conditional grouping."
        ),
        "intro": (
            "比較条件を決めて人事会議の準備をします。"
            if lang == "ja"
            else "Prepare a report for a staffing meeting."
        ),
        "question": (
            "集計結果はどうなりますか？" if lang == "ja" else "What are the results?"
        ),
        "pitfall": (
            "主所属だけに絞って人数の重複を防ぎます。"
            if lang == "ja"
            else "Only use primary records to avoid double counting."
        ),
    }


def test_all_composed_exercises_are_compatible_with_the_review_gates():
    axes = ["employment", "hiring", "rating", "department", "grade"]
    for axis, limits in (("tenure", range(1, 11)), ("age", range(30, 51))):
        axes.extend(f"{axis}-{threshold_words(i)[1]}" for i in limits)
    families = set()
    titles = set()
    for measure, axis, tool in product(
        ["pay", "ratings", "management", "engagement", "headcount"],
        axes,
        ["excel", "sql"],
    ):
        slug = f"{measure}-by-{axis}-{tool}"
        try:
            lesson = resolve(slug)
        except ValueError:
            continue
        topic = lesson.topic
        assert len(slug) <= 64
        keys = {"n_a": 10, "n_b": 20}
        if measure != "headcount":
            keys.update(value_a=18.2, value_b=22.8)
        for lang in ("ja", "en"):
            item = dict(
                prose(lang),
                title=lesson.titles[lang],
                question=lesson.questions[lang],
                answer=lesson.answers[lang],
                steps=lesson.steps[lang],
            )
            validate_copy(
                item,
                {
                    "expected": {lang: keys},
                    "tool": topic.tool,
                    "query": topic.query,
                    "brief": topic.brief,
                },
                lang,
            )
            titles.add(item["title"])
        families.add(family(slug))
    assert len(families) >= 27 and len(titles) >= len(families) * 4


@pytest.mark.parametrize(
    "event,phrase",
    [
        ("workflow_dispatch", cloud_search.DEMO["keys"][0]),
        ("schedule", "雇用形態別 エンゲージメント 平均 エクセル"),
        ("schedule", "average salary by tenure under 3 years sql"),
    ],
)
def test_new_exercise_through_the_real_render_and_download_checks(
    monkeypatch, event, phrase
):
    def response(path, payload):
        assert path == "/v1/chat/completions" and phrase not in json.dumps(
            payload, ensure_ascii=False
        )
        lang = "ja" if "日本語" in payload["messages"][0]["content"] else "en"
        return {
            "choices": [
                {
                    "finish_reason": "stop",
                    "message": {"content": json.dumps(prose(lang))},
                }
            ]
        }

    monkeypatch.setattr(cloud_model, "_server", nullcontext)
    monkeypatch.setattr(cloud_model, "_request", response)
    monkeypatch.setattr(guides, "GROUPS", {})
    monkeypatch.setattr(cloud_search, "fetch", lambda *_: [signal(phrase, 6)])
    demo = event == "workflow_dispatch"
    slug, _ = cloud_search.choose(event, "", NOW, demo=demo)
    assert slug == discover(phrase)
    encoded = cloud_publish.stage(slug, event, NOW)
    added = opportunities.EDITORIAL / f"{slug}.json"
    if demo:
        assert encoded is None
    else:
        assert base64.b64decode(encoded, validate=True) == added.read_bytes()
    story = json.loads(added.read_text())
    assert phrase not in added.read_text()
    assert "CASE WHEN" in story["ja"]["query"]
    assert story["ja"]["expected"] != story["en"]["expected"]
    assert story["ja"]["title"] == resolve(slug).titles["ja"]
    assert cloud_search.rank([signal(phrase, 10)]) == "no_candidate"
