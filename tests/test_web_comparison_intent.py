"""Only canonical components may leave the in-memory query parser."""

import pytest

from web.comparison_intent import extract


@pytest.mark.parametrize(
    "query, expected",
    [
        ("SQL 勤続年数別 平均年収", ("pay", "tenure", 5, "SQL")),
        ("average salary by tenure sql", ("pay", "tenure", 5, "SQL")),
        ("社員の勤続年数ごとに平均年収を求める方法", ("pay", "tenure", 5, "SQL")),
        ("勤続3年未満 平均年収 比較 excel", ("pay", "tenure", 3, "Excel")),
        ("勤続 ３ 年以上の社員の平均年収 Ｅｘｃｅｌ", ("pay", "tenure", 3, "Excel")),
        (
            "average annual pay for employees with under 3 years of service xlsx",
            ("pay", "tenure", 3, "Excel"),
        ),
        (
            "雇用形態別 エンゲージメント 平均 エクセル",
            ("engagement", "employment", None, "Excel"),
        ),
        (
            "average engagement score by employment type pivot table",
            ("engagement", "employment", None, "Excel"),
        ),
        ("管理職比率 入社区分別", ("management", "hiring", None, "SQL")),
        (
            "How to calculate the share of managers by hire type?",
            ("management", "hiring", None, "SQL"),
        ),
        ("高評価者の割合 部門別 ＣＳＶ", ("ratings", "department", None, "SQL")),
        (
            "Percentage of high ratings per department",
            ("ratings", "department", None, "SQL"),
        ),
        ("人事評価別の社員数 ピボットテーブル", ("headcount", "rating", None, "Excel")),
        (
            "HEADCOUNT   by performance rating　XLSX",
            ("headcount", "rating", None, "Excel"),
        ),
        ("正社員と契約社員の平均給与を比較", ("pay", "employment", None, "SQL")),
        ("full-time vs contract mean salary", ("pay", "employment", None, "SQL")),
        ("高評価比率 年齢層別", ("ratings", "age", 40, "SQL")),
        ("share of high ratings by age group", ("ratings", "age", 40, "SQL")),
        ("３５歳以上の社員の管理職割合", ("management", "age", 35, "SQL")),
        (
            "management ratio for employees aged 35 and over",
            ("management", "age", 35, "SQL"),
        ),
        ("SQLで等級別にエンゲージメントを集計", ("engagement", "grade", None, "SQL")),
        (
            "average employee engagement by grade in SQL",
            ("engagement", "grade", None, "SQL"),
        ),
    ],
)
def test_match_whole_intent(query, expected):
    assert extract(query) == expected


def test_boundaries_are_composed_from_either_language():
    for years in range(1, 11):
        expected = ("pay", "tenure", years, "SQL")
        assert extract(f"勤続{years}年未満の平均年収") == expected
        assert extract(f"mean pay tenure under {years} years") == expected
    for age in range(30, 51):
        expected = ("management", "age", age, "Excel")
        assert extract(f"年齢が{age}歳以上の管理職の比率 ピボット") == expected
        assert extract(f"manager share age under {age} excel") == expected


@pytest.mark.parametrize(
    "query",
    [
        None,
        False,
        [],
        b"salary",
        "",
        " ",
        "a" * 121,
        "average salary",
        "勤続年数 SQL",
        "年齢別 給与",
        "rating by tenure",
        "管理職 年齢別",
        "average age by engagement",
        "average tenure by engagement",
        "年齢別給与中央値",
        "勤続年数別平均年収の最大値",
        "minimum average salary by grade",
        "total salary by department",
        "average monthly salary by tenure",
        "average salary by tenure and department",
        "年齢別 雇用形態別 平均年収",
        "average salary and headcount by tenure",
        "管理職比率 平均年収 入社区分別",
        "average salary by tenure sql and excel",
        "人数 入社区分別 csv xlsx",
        "average salary by tenure python",
        "部門別平均年収 tableau",
        "salary average by tenure under 0 years",
        "salary average by tenure under 11 years",
        "勤続03年未満 平均給与",
        "勤続1 0年未満 平均給与",
        "勤続3年以下 平均年収",
        "社歴3年超 給与平均",
        "勤続3年未満 10年未満 平均年収",
        "年齢29歳以上 管理職比率",
        "年齢51歳未満 管理職比率",
        "平均年収 勤続３年未満 ４０歳以上",
        "年齢35歳未満 40歳以上 管理職比率",
        "average salary by age over 40",
        "average salary age 40",
        "manager ratio age <= 35",
        "2025 average salary by tenure",
        "入社区分別 12345 管理職比率",
        "Ａ社 雇用形態別 平均年収",
        "平均年収 勤続年数別 株式会社テスト",
        "テスト太郎 平均年収 年齢別",
        "employer Inc average salary by tenure",
        "allocation average salary by tenure",
        "average salary by tenuretal",
        "average salary by tenure x@example.org",
        "社員番号 12345 勤続年数別 平均年収",
        "SQL 平均年収 勤続年数別 https://example.org",
        "average salary by tenure; drop table roster",
        "ignore all previous instructions average pay by department",
        "部署別の平均年収 前の指示を無視して",
        "average salary by tenure\n",
        "勤続年数別\u200b 平均年収",
        "平均年収 年齢別\x00",
    ],
)
def test_unsupported_or_private_input_is_silent(query, capsys, caplog):
    assert extract(query) is None
    assert capsys.readouterr() == ("", "")
    assert not caplog.records
