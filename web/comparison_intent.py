"""Parse a whole search into a comparison without retaining any search text."""

import re
import unicodedata


def _aliases(japanese, english):
    """Separate complete English phrases while preserving spaces inside them."""
    return (*japanese.split(), *english.split("|"))


_MEASURES = {
    "pay": _aliases(
        "平均年収 平均年俸 平均給与 年収平均 年収の平均 年収の平均値 給与平均 給与の平均 年俸平均 年俸の平均",
        "average salary|average salaries|average employee salary|average annual salary|average annual pay|"
        "average pay|mean pay|mean salary|mean annual salary|salary average",
    ),
    "engagement": _aliases(
        "エンゲージメントスコア エンゲージメント 平均エンゲージメントスコア 平均エンゲージメント "
        "エンゲージメント平均 エンゲージメントの平均 エンゲージメントスコア平均 エンゲージメントスコアの平均 "
        "エンゲージメント平均点 エンゲージメントスコア平均点 エンゲージメントスコアの平均値",
        "engagement score|engagement scores|engagement|average engagement|average engagement score|"
        "average engagement scores|mean engagement|mean engagement score|average employee engagement|"
        "average employee engagement score",
    ),
    "ratings": _aliases(
        "高評価者比率 高評価者の割合 高評価の割合 高評価率 高評価比率 高評価者割合 高評価者の比率",
        "high rating rate|high performance rate|high rating share|share of high ratings|"
        "percentage of high ratings|high ratings percentage|high ratings %|high performer rate",
    ),
    "management": _aliases(
        "管理職比率 管理職の比率 管理職割合 管理職の割合 管理職率",
        "management ratio|management share|manager ratio|manager share|share of managers|"
        "percentage of managers|manager percentage|managers %",
    ),
    "headcount": _aliases(
        "社員数 従業員数 在籍人数 在籍者数 職員数 人員数 人数",
        "headcount|head count|employee count|employee counts|number of employees|count employees",
    ),
}
_AXES = {
    "employment": _aliases(
        "雇用形態 雇用区分 雇用種別 正社員と契約社員 正社員契約社員",
        "employment type|employment types|contract type|employee type|full-time vs contract|"
        "full time vs contract|full-time and contract",
    ),
    "hiring": _aliases(
        "入社区分 採用区分 新卒と中途 新卒と中途採用 新卒中途",
        "hire type|hiring type|graduate vs experienced|new graduate vs experienced",
    ),
    "grade": _aliases("等級 職級 グレード", "job grade|job grades|grade|grades"),
    "tenure": _aliases(
        "勤続年数 勤続期間 在籍年数 在籍期間 社歴 勤続",
        "tenure|years of service|length of service|service length",
    ),
    "age": _aliases("年齢 年代 年齢層", "age|age group|age groups|age band|age bands"),
    "department": _aliases("部署 部門", "department|departments|division|divisions"),
    "rating": _aliases(
        "人事評価 評価ランク 評価",
        "performance rating|performance ratings|rating|ratings",
    ),
}
_TOOLS = {
    "Excel": _aliases(
        "エクセル ピボット ピボットテーブル", "excel|xlsx|pivot|pivot table|pivottable"
    ),
    "SQL": ("sql", "csv"),
}
# Only harmless glue may appear between the recognized analytical phrases.
_GLUE = (
    "社員 従業員 人事 職員 社員名簿 年末 集計 分析 比較 比べる 計算 求め方 出し方 算出 数え方 集計方法 求める する "
    "練習 例題 演習 サンプル データ ダミー データセット 例 方法 表 作り方 の を で と 別 ごと に について は "
    "hr employee employees staff personnel workforce data dataset sample dummy synthetic practice exercise example examples "
    "group grouped compare comparison analysis analytics calculate calculating calculation query queries how to get "
    "by per across between of for an a the and with in using vs"
)
_KINDS = {
    term: key
    for key, terms in {**_MEASURES, **_AXES, **_TOOLS, "glue": _GLUE.split()}.items()
    for term in terms
}


def _term(word: str) -> str:
    # Japanese words may be concatenated. Never accept part of an English word.
    if word.isascii():
        return rf"(?<![a-z]){re.escape(word)}(?![a-z])"
    return re.escape(word)


# Numeric terms must specify the exact boundary implemented in the exercise:
# a group below the cutoff and another at or above it. No bare IDs or dates.
_AGE = (
    r"(?:年齢(?:が)?|満)?[1-9][0-9]歳(?:未満|以上)"
    r"|(?<![a-z])(?:aged?|employees?) (?:under [1-9][0-9](?: years old)?|[1-9][0-9] (?:and|or) (?:over|older))(?![a-z0-9])"
    r"|(?<![a-z])under [1-9][0-9] years old(?![a-z])"
)
_TENURE = (
    r"(?:勤続(?:年数|期間)?|在籍(?:年数|期間)?|社歴)(?:が)?[1-9][0-9]?年(?:未満|以上)"
    r"|(?<![a-z])(?:under|less than|at least) [1-9][0-9]? years?(?: of service| of tenure)(?![a-z])"
    r"|(?<![a-z])tenure (?:under|less than|at least) [1-9][0-9]? years?(?![a-z])"
    r"|(?<![a-z])tenure [1-9][0-9]? years? (?:and|or) (?:over|more)(?![a-z])"
)
_TOKEN = re.compile(
    rf"(?P<age>{_AGE})|(?P<tenure>{_TENURE})|"
    + "|".join(_term(word) for word in sorted(_KINDS, key=len, reverse=True))
)
_CUTOFF = {"age": (30, 40, 50), "tenure": (1, 5, 10)}


def extract(query: str) -> tuple[str, str, int | None, str] | None:
    """Return canonical measure, axis, optional cutoff and tool, or abstain."""
    if not isinstance(query, str) or not 1 <= len(query) <= 120:
        return None
    text = unicodedata.normalize("NFKC", query).casefold()
    if not re.fullmatch(r"[a-z0-9ぁ-んァ-ヶ一-龥ー %?-]+", text) or re.search(
        r"[0-9] +[0-9]", text
    ):
        return None
    text = re.sub(r"(?<=[ぁ-んァ-ヶ一-龥ー0-9]) +(?=[ぁ-んァ-ヶ一-龥ー0-9])", "", text)
    text = " ".join(text.split()).removesuffix("?")
    kinds = set()
    cutoff = None
    cursor = 0
    while cursor < len(text):
        match = _TOKEN.match(text, cursor)
        if not match:
            return None
        if match.lastgroup:
            if cutoff is not None:
                return None
            cutoff = int(re.findall(r"[0-9]+", match[0])[0])
            kinds.add(match.lastgroup)
        else:
            kinds.add(_KINDS[match[0]])
        cursor = match.end()
        if text.startswith(" ", cursor):
            cursor += 1

    measures = kinds & _MEASURES.keys()
    axes = kinds & _AXES.keys()
    tools = kinds & _TOOLS.keys()
    if len(measures) != 1 or len(axes) != 1 or len(tools) > 1:
        return None
    measure, axis = measures.pop(), axes.pop()
    if axis in _CUTOFF:
        low, default, high = _CUTOFF[axis]
        cutoff = cutoff or default
        if not low <= cutoff <= high:
            return None
    return measure, axis, cutoff, tools.pop() if tools else "SQL"
