"""Build an exercise on demand from semantic components, never from raw text."""

from dataclasses import dataclass

from web.cloud_topics import Topic
from web.comparison_data import Comparison, comparison, threshold_words
from web.comparison_intent import extract

_THRESHOLDS = {threshold_words(n)[1]: n for n in (*range(1, 11), *range(30, 51))}
_TOOLS = {"sql": "SQL", "excel": "Excel"}
_METRICS = {
    "pay": ("平均年収", "mean annual salary", "salary", "円", "USD", ()),
    "engagement": (
        "平均エンゲージメントスコア",
        "mean engagement score",
        "engagement_score",
        "点",
        "points",
        (),
    ),
    "ratings": (
        "高評価者の割合",
        "share of high ratings",
        "performance",
        "％",
        "%",
        ("S", "A"),
    ),
    "management": (
        "管理職比率",
        "share of managers",
        "job_grade",
        "％",
        "%",
        ("Lv3", "Lv4", "Lv5", "Lv6"),
    ),
    "headcount": ("在籍人数", "headcount", "emp_id", "人", "people", ()),
}
_AXES = {
    "employment": ("雇用形態", "employment type"),
    "hiring": ("入社区分", "hire type"),
    "grade": ("等級", "job grade"),
    "tenure": ("勤続年数", "tenure"),
    "age": ("年齢", "age"),
    "department": ("部門", "department"),
    "rating": ("評価", "performance rating"),
}


def discover(query: str) -> str | None:
    parts = extract(query)
    if not parts:
        return None
    measure, axis, cutoff, tool = parts
    try:
        comparison(measure, axis, cutoff)
    except ValueError:
        return None
    band = "-" + threshold_words(cutoff)[1] if cutoff is not None else ""
    return f"{measure}-by-{axis}{band}-{tool.lower()}"


def family(slug: str) -> str:
    # A new cutoff or another tool alone does not warrant a near-duplicate page.
    return "-".join(slug.split("-")[:3]) if "-by-" in slug else slug


@dataclass(frozen=True)
class Exercise:
    topic: Topic
    steps: dict[str, list[str]]
    answers: dict[str, str]
    titles: dict[str, str]
    questions: dict[str, str]


def _steps(data: Comparison, tool: str, lang: str):
    ja = lang == "ja"
    excel = tool == "Excel"
    count = data.measure == "headcount"
    _, _, column, _, _, positive = _METRICS[data.measure]
    labels = ", ".join(positive)
    if ja:
        steps = [
            (
                "XLSXを開き、表の右端にグループを示す cohort 列を作ります。対象外は空欄のままにします。"
                if excel
                else "CSVを Roster として読み込みます。salary と engagement_score は数値、日付とフラグを含む残りの列は文字列にし、空欄は NULL にします。"
            ),
            data.filters[lang],
        ]
        if positive:
            steps.append(
                f"{column} が {labels} のいずれかなら 1、それ以外は 0 とする flag 列を追加します。{column} が空欄の行は集計から外します。"
                if excel
                else f"{column} の値が {labels} のいずれかなら該当者です。空欄を除いた人数を分母にし、該当者の割合を百分率で求めます。"
            )
        if excel:
            steps.extend(
                [
                    "追加列を含む表全体からピボットテーブルを作り、行に cohort を置いて A と B だけを表示します。",
                    f"ピボットのフィルターで base_date は 2025-12-01、is_primary_position は TRUE、resign_date は 2999-12-31 を選びます。{column} の空欄を除外します。",
                    f"値に {column} を入れ、集計方法を個数にします。"
                    + (
                        ""
                        if count
                        else (
                            "値に flag を追加し、平均をパーセント表示にして小数第1位まで読みます。"
                            if positive
                            else f"もう一度 {column} を値に入れ、今度は平均を選んで小数第1位まで表示します。"
                        )
                    ),
                ]
            )
        else:
            steps.extend(
                [
                    f"年末時点の主所属を残すため、base_date が 2025-12-01、is_primary_position が True、resign_date が 2999-12-31 の行を選び、{column} の空欄を除外します。",
                    "掲載のSQLを実行します。n_a と n_b は各グループの集計対象人数です。"
                    + (
                        ""
                        if count
                        else "value_a と value_b が対応する集計値です。小数第1位まで比較します。"
                    ),
                ]
            )
    else:
        steps = [
            (
                "Open the XLSX and add a cohort column to the right of the data. Leave rows outside both groups blank."
                if excel
                else "Import the CSV as Roster. Load salary and engagement_score as numbers, all other fields including dates and flags as text, and blanks as NULL."
            ),
            data.filters[lang],
        ]
        if positive:
            steps.append(
                f"Create a flag column with 1 for {column} values in the list {labels} and 0 otherwise. Exclude rows with missing {column}."
                if excel
                else f"Count values in {labels} as qualifying {column} records. Use only nonblank records in the denominator and express the share as a percentage."
            )
        if excel:
            steps.extend(
                [
                    "Create a PivotTable from the entire range including the new columns. Put cohort in Rows and show only A and B.",
                    f"Set the PivotTable filters to 2025-12-01 for base_date, TRUE for is_primary_position and 2999-12-31 for resign_date. Exclude blanks in {column}.",
                    f"Put {column} in Values and choose Count."
                    + (
                        ""
                        if count
                        else (
                            " Add flag to Values and choose Average. Format it as a percentage with one decimal place."
                            if positive
                            else f" Add {column} again and choose Average. Display one decimal place."
                        )
                    ),
                ]
            )
        else:
            steps.extend(
                [
                    f"Keep year-end primary rows with base_date equal to 2025-12-01, is_primary_position equal to True and resign_date equal to 2999-12-31. Exclude missing {column} values.",
                    "Run the supplied SQL. Read n_a and n_b as the numbers of included employees."
                    + (
                        ""
                        if count
                        else " Compare the matching results in value_a and value_b to one decimal place."
                    ),
                ]
            )
    return steps


def resolve(slug: str) -> Exercise:
    """Reconstruct every part on the writing runner from a canonical ID."""
    pieces = slug.split("-")
    if len(pieces) < 4 or pieces[1] != "by" or pieces[-1] not in _TOOLS:
        raise ValueError("Invalid comparison ID")
    measure, axis, tool = pieces[0], pieces[2], _TOOLS[pieces[-1]]
    band = "-".join(pieces[3:-1])
    if len(pieces) > 4 and band not in _THRESHOLDS:
        raise ValueError("Invalid band")
    data = comparison(measure, axis, _THRESHOLDS.get(band))
    metric_ja, metric_en, field, unit_ja, unit_en, positive = _METRICS[measure]
    axis_ja, axis_en = _AXES[axis]
    a, b = data.groups["ja"]
    first, second = data.groups["en"]
    count = measure == "headcount"
    band_ja, band_en = "", ""
    if data.cutoff:
        n = data.cutoff
        band_ja = f"（{n}歳で区分）" if axis == "age" else f"（勤続{n}年で区分）"
        band_en = (
            f" at age {n}"
            if axis == "age"
            else f" at {n} year{'s' if n != 1 else ''} of service"
        )
    titles = {
        "ja": f"{tool}で{axis_ja}別の{metric_ja}を比較する{band_ja}",
        "en": f"Compare {metric_en} by {axis_en} in {tool}"
        + (f" (split{band_en})" if band_en else ""),
    }
    ask = {"pay": "いくら", "engagement": "何点", "headcount": "何人"}.get(
        measure, "何％"
    )
    questions = {
        "ja": f"年末時点で、{a}と{b}の{metric_ja}はそれぞれ{ask}ですか？"
        + ("" if count else "計算に含めた人数も答えてください。"),
        "en": f"At year-end, what is the {metric_en} for each group ({first} and {second})?"
        + ("" if count else " How many employees contribute to each result?"),
    }
    if count:
        answers = {
            "ja": f"{a}は{{n_a}}人、{b}は{{n_b}}人です。",
            "en": f"Group A ({first}) has {{n_a}} employees and group B ({second}) has {{n_b}} employees.",
        }
    else:
        label = unit_en if positive else " " + unit_en
        answers = {
            "ja": f"{a}の{metric_ja}は{{value_a}}{unit_ja}（{{n_a}}人）、{b}は{{value_b}}{unit_ja}（{{n_b}}人）です。",
            "en": f"The {metric_en} is {{value_a}}{label} for group A ({first}, {{n_a}} employees) and {{value_b}}{label} for group B ({second}, {{n_b}} employees).",
        }
    definition = f"Qualifying values are {', '.join(positive)}. " if positive else ""
    brief = (
        f"Compare {metric_en} by {axis_en}{band_en} using the synthetic year-end roster. "
        f"{data.filters['en']} Only count employees with nonblank {field} in a primary "
        f"assignment still active at the end of December. {definition}"
        "Explain a concrete work decision and one source of bias. Do not infer causality or quote results."
    )
    topic = Topic(
        "workforce",
        tool,
        "analysis",
        "xlsx" if tool == "Excel" else "csv",
        brief,
        data.query,
        data.expected,
    )
    return Exercise(
        topic,
        {lang: _steps(data, tool, lang) for lang in ("ja", "en")},
        answers,
        titles,
        questions,
    )
