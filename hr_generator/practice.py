"""Optional cleaning challenges and answer keys derived from clean snapshots."""

import numpy as np
import pandas as pd

from hr_generator.config import LANGUAGE_DATA
from hr_generator.models import GeneratorConfig


_ISSUES = ("missing", "duplicates", "inconsistent", "outliers")
_KEYS = ["emp_id", "base_date", "is_primary_position"]
_AUDIT_COLUMNS = [
    "issue", "row_number", "source_row_number", *_KEYS,
    "column", "original_value", "injected_value",
]


def inject_quality(
    df: pd.DataFrame, mode: str = "clean", rate: float = 0.05, seed=None
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return a separate training dataset and a row-level answer key.

    Rate is a fraction of the original rows; mixed mode splits that budget.
    Each source row is sampled at most once. Row numbers start at 1, excluding
    headers. For a duplicate, source_row_number identifies its entire original.
    """
    if mode not in ("clean", "mixed", *_ISSUES):
        raise ValueError(f"Unknown quality mode: {mode}")
    if not 0 <= rate <= 1:
        raise ValueError("rate must be between 0 and 1")
    if mode == "clean" or rate == 0 or df.empty:
        return df.copy(), pd.DataFrame(columns=_AUDIT_COLUMNS)

    # Concatenating duplicates already allocates a new frame.
    dirty = df if mode == "duplicates" else df.copy()

    rng = np.random.default_rng(0 if seed is None else seed)
    budget = max(1, round(len(df) * rate))
    modes = _ISSUES if mode == "mixed" else (mode,)
    share, remainder = divmod(budget, len(modes))
    targets = {kind: share + int(i < remainder) for i, kind in enumerate(modes)}
    available = np.ones(len(df), dtype=bool)
    entries = []

    def sample(kind, eligible=None):
        pool = np.flatnonzero(available if eligible is None else available & eligible)
        size = min(targets.get(kind, 0), len(pool))
        rows = rng.choice(pool, size=size, replace=False)
        available[rows] = False
        return rows

    def record(kind, rows, column, replacement):
        if len(rows) == 0:
            return
        entry = pd.DataFrame({key: df[key].iloc[rows].to_numpy() for key in _KEYS if key in df})
        entry["issue"] = kind
        entry["source_row_number"] = rows + 1
        if kind == "duplicates":
            entry["row_number"] = len(df) + np.arange(1, len(rows) + 1)
        else:
            entry["row_number"] = rows + 1
            entry["original_value"] = df[column].iloc[rows].to_numpy()
            entry["injected_value"] = replacement
            dirty.iloc[rows, dirty.columns.get_loc(column)] = replacement
        entry["column"] = column
        entries.append(entry)

    # Reserve rows with measured pay before sampling other fields. Temporary
    # workers' intentionally absent salaries must not become fabricated values.
    if targets.get("outliers"):
        eligible = df["salary"].gt(0).fillna(False).to_numpy(dtype=bool)
        rows = sample("outliers", eligible)
        record("outliers", rows, "salary", df["salary"].iloc[rows].to_numpy() * 10)
        if mode == "mixed":
            targets["duplicates"] += targets["outliers"] - len(rows)

    if targets.get("missing"):
        rows = sample("missing", df["name"].notna().to_numpy())
        record("missing", rows, "name", None)
    if targets.get("inconsistent"):
        rows = sample("inconsistent", df["emp_type"].notna().to_numpy())
        variants = " " + df["emp_type"].iloc[rows].astype(str) + "\u3000"
        record("inconsistent", rows, "emp_type", variants.to_numpy())
    if targets.get("duplicates"):
        rows = sample("duplicates")
        record("duplicates", rows, "*", None)
        dirty = pd.concat([dirty, df.iloc[rows]], ignore_index=True)

    if not entries:
        return dirty, pd.DataFrame(columns=_AUDIT_COLUMNS)
    audit = pd.concat(entries, ignore_index=True).reindex(columns=_AUDIT_COLUMNS)
    return dirty, audit.sort_values("row_number", ignore_index=True)


def exercises(df: pd.DataFrame, config: GeneratorConfig) -> list[tuple[str, str]]:
    """Return bilingual (prompt, solution) pairs for the unmodified dataset.

    A snapshot counts employees on the first of the month. A departure later
    in that month affects closing headcount, but not the snapshot.
    """
    if df.empty:
        return []
    ja = config.language == "Japanese"

    def tr(japanese, english):
        return japanese if ja else english

    def ratio(count, total):
        if total == 0:
            return tr("対象者がいないため計算できません。", "No eligible employees.")
        return f"{count:,} / {total:,} = {count / total:.1%}"

    def highest(values, fmt, unit=""):
        values = values.dropna()
        if values.empty:
            return tr("集計対象がありません。", "No eligible observations.")
        best = values.max()
        labels = tr("、", ", ").join(sorted(values.index[values.eq(best)]))
        return f"{labels} ({best:{fmt}}{unit})"

    # Select only the rows needed for each question; a long history can
    # contain hundreds of thousands of employee-months.
    primary = df["is_primary_position"].eq(True) if "is_primary_position" in df else df["emp_id"].notna()
    if not primary.any():
        return []
    dates = df.loc[primary, "base_date"]
    start, end = dates.min(), dates.max()
    first = df.loc[primary & df["base_date"].eq(start)].drop_duplicates("emp_id")
    last = df.loc[primary & df["base_date"].eq(end)].drop_duplicates("emp_id")
    date = pd.Timestamp(end)
    month = tr(f"{date.year}年{date.month}月", date.strftime("%Y-%m"))
    exits = df["resign_date"]
    leavers = df.loc[primary & exits.notna() & exits.ne("2999-12-31"),
                     ["emp_id", "hire_date", "resign_date"]]
    leavers = leavers[leavers["resign_date"].astype(str).str[:7].between(str(start)[:7], str(end)[:7])]
    leavers = leavers.drop_duplicates("emp_id")
    scenario = config.scenario

    if scenario == "pay":
        medians = last.groupby("job_grade")["salary"].median()
        question = tr(
            f"{month}の主所属で年収の中央値が最も高い等級は？ 等級・年収の空欄は除きます。",
            f"Which grade has the highest median annual salary in {month}? Use primary positions with grade and salary.",
        )
        solution = highest(medians, ",.0f" if config.currency == "JPY" else ",.2f", " " + config.currency)
    elif scenario == "engagement":
        means = last.groupby("org_lv2")["engagement_score"].mean().round(1)
        question = tr(
            f"{month}の主所属で平均エンゲージメントが最も高い部門は？ 部門・得点の空欄を除き、小数第1位で比較します。",
            f"Which primary department has the highest mean engagement in {month}? Exclude missing departments and scores, then compare to one decimal.",
        )
        solution = highest(means, ".1f", tr("点", " points"))
    elif scenario == "performance":
        ratings = last["performance"].dropna()
        question = tr(
            f"{month}の主所属で評価がある社員のうち、SまたはAの割合は？",
            f"In {month}, what share of rated employees have an S or A on their primary position?",
        )
        solution = ratio(ratings.isin(["S", "A"]).sum(), len(ratings))
    elif scenario == "diversity":
        managers = last.loc[last["job_grade"].isin(["Lv3", "Lv4", "Lv5", "Lv6"]), "gender"].dropna()
        question = tr(
            f"{month}の主所属がLv3〜Lv6で性別の記録がある社員のうち、女性の割合は？",
            f"In {month}, what share of employees with recorded gender and a primary grade of Lv3–Lv6 are female?",
        )
        female = LANGUAGE_DATA[config.language]["genders"]["choices"][1]
        solution = ratio(managers.eq(female).sum(), len(managers))
    elif scenario == "attrition":
        hires = pd.to_datetime(leavers["hire_date"], errors="coerce")
        ended = pd.to_datetime(leavers["resign_date"], errors="coerce")
        complete = hires.notna() & ended.notna()
        early = ended < hires + pd.DateOffset(years=3)
        question = tr(
            "期間中の退職者のうち、勤続3年未満で退職した人の割合は？ 入退社日がそろう社員をIDで一度だけ数えます。",
            "What share of leavers left before their third anniversary? Count distinct employees with both dates.",
        )
        solution = ratio((early & complete).sum(), complete.sum())
    elif scenario == "reorg" and start != end:
        before = first.set_index("emp_id")["org_lv2"].dropna()
        after = last.set_index("emp_id")["org_lv2"].dropna()
        common = before.index.intersection(after.index)
        question = tr(
            "初月と最終月の両方で主所属部門が記録された人のうち、両月で部門が異なる人の割合は？",
            "What share changed primary department between the first and last snapshot? Require both departments.",
        )
        solution = ratio(before.loc[common].ne(after.loc[common]).sum(), len(common))
    elif scenario == "growth" and start != end:
        question = tr(
            "最終月の主所属人数のうち、初月の名簿になかった人の割合は？",
            "What share of final-month primary employees did not appear on the first-month roster?",
        )
        solution = ratio((~last["emp_id"].isin(first["emp_id"])).sum(), len(last))
    elif start != end:
        changes = last["org_lv2"].value_counts().sub(first["org_lv2"].value_counts(), fill_value=0)
        question = tr(
            "初月から最終月までの主所属人数の増減が最大の部門は？ 部門の空欄を除き、最終月から初月を引きます。",
            "Which primary department has the largest signed change in headcount? Exclude blanks and subtract first month from last.",
        )
        solution = highest(changes, "+,.0f", tr("人", ""))
    else:
        question = tr(
            f"{month}の主所属人数が最も多い部門は？ 部門の空欄は除きます。",
            f"Which primary department has the most employees in {month}? Exclude blank departments.",
        )
        solution = highest(last["org_lv2"].value_counts(), ",.0f", tr("人", ""))

    headcount = tr(
        f"{month}の名簿に載る社員は何人ですか？ 当月の入社者と退職者を含め、兼務は二重に数えません。",
        f"How many people are on the {month} roster? Include that month’s hires and leavers, counting each employee once.",
    )
    headcount_answer = tr(
        f"{len(last):,}人。該当月の主所属に絞り、emp_idの重複を除きます。",
        f"{len(last):,} {'employee' if len(last) == 1 else 'employees'}. "
        "Filter to primary positions that month and count distinct emp_id values.",
    )
    balance = tr(
        "初月の名簿を起点に、翌月以降の入社と全期間の退職を反映した期末人数は？",
        "Starting with the first roster, add subsequent hires and deduct all departures. What is the closing headcount?",
    )
    entrants = df.loc[primary, "emp_id"].nunique() - len(first)
    closing = len(first) + entrants - len(leavers)
    balance_answer = tr(
        f"期首{len(first):,}人 ＋ 入社{entrants:,}人 − 退職{len(leavers):,}人 ＝ 期末{closing:,}人。",
        f"Opening ({len(first):,}) + hires ({entrants:,}) − departures ({len(leavers):,}) = closing ({closing:,}).",
    )
    return [(question, solution), (headcount, headcount_answer), (balance, balance_answer)]
