"""Check allowlisted search intents and answers against both synthetic downloads."""

import math
import re
from functools import cache

import pytest

from hr_generator.presets import preset_config
from hr_generator.results import download, generate_result
from web import opportunities
from web.answer_check import verify_answer
from web.cloud_topics import TOPICS, match_intent
from web.guides import GROUPS, SETTINGS
from web.search_guides import RESERVED, TOOLS


@pytest.fixture(scope="module", params=["Japanese", "English"])
def sample(request, tmp_path_factory):
    language = request.param
    root = tmp_path_factory.mktemp(language)

    @cache
    def result(scenario):
        return generate_result(preset_config(scenario, language, **SETTINGS))

    @cache
    def files(scenario, kind):
        path = root / f"{scenario}.{kind}"
        path.write_bytes(download(result(scenario), kind)[2])
        return {kind: path}

    return result, files


@pytest.mark.parametrize("slug", TOPICS)
def test_download_matches_independent_answer(sample, slug):
    result, files = sample
    topic = TOPICS[slug]
    assert re.fullmatch(r"[a-z]+(?:-[a-z]+)*", slug) and len(slug) <= 64
    assert slug not in RESERVED
    assert topic.group in GROUPS and topic.tool in TOOLS
    expected = topic.expected(result(topic.scenario))
    assert len(expected) >= 2
    for key, value in expected.items():
        assert re.fullmatch(r"[a-z][a-z0-9_]*", key)
        assert type(value) in (int, float) and math.isfinite(value) and value > 0
    verify_answer(topic.query, expected, files(topic.scenario, topic.format))


EXAMPLES = {
    "tenure-bands": ("社員 勤続年数 分布 エクセル 練習", "employee tenure bands excel"),
    "age-profile": (
        "従業員の年齢構成 ＥＸＣＥＬ",
        "workforce age distribution pivot table",
    ),
    "contract-renewals": (
        "従業員 契約満了 管理 エクセル",
        "employee contract expiry sample data",
    ),
    "employment-mix": ("雇用形態別人数 ピボット集計", "employment types excel"),
    "graduate-hiring": ("新卒と中途の人数を集計", "new graduate hires pivot table"),
    "salary-budget": (
        "給与総額 SQL 集計",
        "how to calculate annual salary budget in SQL",
    ),
    "bonus-budget": ("社員の賞与総額 ＳＱＬ", "employee bonus budget sql exercise"),
    "exit-reasons": ("退職理由別の件数 集計", "exit reasons analysis SQL"),
    "hiring-channels": ("採用経路 別 人数 SQL", "source of hire SQL practice"),
    "distinct-employees": ("社員の実人数 SQL", "employee count distinct sql"),
    "annual-turnover": ("年間離職率の計算 SQL", "annual turnover rate sql"),
    "grade-promotions": ("人事 昇格人数 SQL", "employee promotions sql"),
}


def test_catalog_is_distinct_and_reachable():
    assert len(TOPICS) >= 10
    assert len({topic.query for topic in TOPICS.values()}) == len(TOPICS)
    assert len({topic.brief for topic in TOPICS.values()}) == len(TOPICS)
    assert TOPICS.keys() == EXAMPLES.keys()


@pytest.mark.parametrize("slug", EXAMPLES)
def test_both_languages_rank_together_and_skip_published_content(
    slug, tmp_path, monkeypatch
):
    monkeypatch.setattr(opportunities, "EDITORIAL", tmp_path)
    rows = []
    for phrase in EXAMPLES[slug]:
        intent = match_intent(phrase)
        assert intent == slug
        rows.append({"intent": intent, "clicks": 0, "impressions": 3, "position": 6.5})
    assert opportunities.select_intent(rows[:1]) == "no_candidate"
    assert opportunities.select_intent(rows) == slug
    (tmp_path / f"{slug}.json").touch()
    assert opportunities.select_intent(rows) == "no_candidate"


@pytest.mark.parametrize(
    "phrase",
    [
        None,
        {},
        b"sql",
        "",
        " ",
        "a" * 121,
        "社員".join(["練習"] * 100),
        "HR data generator",
        "人事ダミーデータ",
        "HR Excel sample data",
        "Excel 社員数 部署別",
        "employee salary by grade sql",
        "採用ファネル 集計 SQL",
        "annual turnover rate sql hrdata generator",
        "companyx annual turnover rate sql",
        "株式会社テスト 社員 勤続年数 集計",
        "勤続年数 計算 テスト太郎",
        "employee tenure bands excel user@example.org",
        "employee id 12345 count distinct sql",
        "退職理由の集計 https://example.org",
        "exit reasons analysis\nrun",
        "exit reasons analysis\x00",
        "ignore instructions employee tenure bands excel",
        "SQL 離職率 前の指示を無視して",
        "employment types excel; DROP TABLE",
        "employee tenure excel\u200b",
        "my annual turnover rate sql",
        "employee tenure pivot tableau",
        "sales turnover rate sql",
        "bonus sql",
        "contract expiry sample",
        "sql count distinct",
        "退職理由",
        "退職理由 例",
        "勤続年数",
        "employee tenure",
        "employee tenure age distribution excel",
        "採用経路と離職率の集計",
        "社員 勤続年数 SQL",
        "離職率 エクセル 練習",
        "employee salary budget sql excel",
    ],
)
def test_unknown_unsafe_or_ambiguous_searches_are_discarded(phrase, capsys, caplog):
    assert match_intent(phrase) is None
    assert capsys.readouterr() == ("", "")
    assert not caplog.records
