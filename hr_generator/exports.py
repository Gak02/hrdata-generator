"""Relational exports derived from a clean, unmodified HR dataset."""
import json
import random
from dataclasses import asdict
from datetime import date, timedelta
from io import BytesIO, TextIOWrapper
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import pandas as pd

from hr_generator.models import GeneratorConfig


def _recruitment(first: pd.DataFrame, config: GeneratorConfig) -> pd.DataFrame:
    """Simulate an applicant funnel for each hire, using a separate random stream."""
    rng = random.Random(config.random_seed if config.random_seed is not None else 0)
    rows = []
    for i, person in enumerate(first.itertuples(index=False), start=1):
        start = date.fromisoformat(person.hire_date)
        # One synthetic requisition per hire. Vary the funnel size and outcomes.
        others = rng.choices(
            ["screened_out", "interview_rejected", "declined"],
            weights=[6, 3, 1], k=rng.randint(1, 5),
        )
        for outcome in [*others, "hired"]:
            applied = start - timedelta(days=rng.randint(50, 90))
            interview = offer = None
            decision = applied + timedelta(days=rng.randint(2, 6))
            if outcome != "screened_out":
                interview = applied + timedelta(days=rng.randint(7, 16))
                decision = interview + timedelta(days=rng.randint(1, 5))
            if outcome in {"declined", "hired"}:
                offer = interview + timedelta(days=rng.randint(4, 9))
                decision = offer + timedelta(days=rng.randint(2, 10))
            rows.append({
                "applicant_id": f"APP{len(rows) + 1:07d}",
                "requisition_id": f"REQ{i:06d}",
                "org_id": person.org_id,
                "position": person.position,
                "source": rng.choice(["direct", "agency", "referral", "job_board"]),
                "application_date": applied.isoformat(),
                "interview_date": interview.isoformat() if interview else None,
                "offer_date": offer.isoformat() if offer else None,
                "decision_date": decision.isoformat(),
                "outcome": outcome,
                "emp_id": person.emp_id if outcome == "hired" else None,
                "hire_date": start.isoformat() if outcome == "hired" else None,
            })
    return pd.DataFrame.from_records(rows)


def build_tables(df: pd.DataFrame, config: GeneratorConfig) -> dict[str, pd.DataFrame]:
    """Split clean rows into joinable tables. Never double-count concurrent pay."""
    if df.empty:
        raise ValueError("Cannot export an empty dataset")
    if not df.index.is_unique:
        df = df.reset_index(drop=True)
    org_cols = [f"org_lv{i}" for i in range(1, config.org_depth + 1)]
    # Group missing departments too. Executives need a valid organization key.
    codes = df.groupby(org_cols, sort=False, dropna=False).ngroup()
    orgs = df.loc[~codes.duplicated(), org_cols].reset_index(drop=True)
    orgs.insert(0, "org_id", [f"ORG{i:05d}" for i in range(1, len(orgs) + 1)])
    snapshot = df[[
        "emp_id", "base_date", "is_primary_position", "emp_type", "position",
        "job_category", "job_grade", "contract_end_date",
    ]].copy()
    snapshot.insert(3, "org_id", orgs["org_id"].to_numpy()[codes.to_numpy()])

    primary = df["is_primary_position"].eq(True)
    keys = ["emp_id", "base_date"]
    compensation = df.loc[primary, keys + ["salary", "currency"]]
    if not primary.any() or compensation.duplicated(keys).any():
        raise ValueError("Expected unique primary employee-months")
    performance = df.loc[primary, keys + ["performance", "reviewed"]]
    # A separate simulated payment only at the annual review. Annual salary
    # stays identical to the flat dataset, including nulls for agency staff.
    rates = performance["performance"].map({"S": .12, "A": .08, "B": .05, "C": 0.})
    bonus = compensation["salary"] * rates.where(performance["reviewed"], 0.)
    compensation["bonus_amount"] = bonus.round(0 if config.currency == "JPY" else 2)
    engagement = df.loc[primary, keys + ["engagement_score"]]
    exits = df.loc[primary & df["resign_date"].notna() & df["resign_date"].ne("2999-12-31"),
                   ["emp_id", "resign_date", "resignation_reason"]].drop_duplicates("emp_id")

    # First recorded position is a proxy for employees hired before this period.
    observations = snapshot.loc[primary, ["emp_id", "base_date", "org_id", "position"]]
    if not observations["base_date"].is_monotonic_increasing:
        observations = observations.sort_values("base_date", kind="stable")
    first = observations.drop_duplicates("emp_id").copy()
    master = df.loc[first.index, [
        "emp_id", "name", "birth_date", "gender", "address", "is_married",
        "hire_date", "hire_type",
    ]]
    first["hire_date"] = master["hire_date"]

    return {
        "Employee_Master": master.reset_index(drop=True),
        "Monthly_Snapshot": snapshot.reset_index(drop=True),
        "Organization": orgs,
        "Compensation": compensation.reset_index(drop=True),
        "Performance": performance.reset_index(drop=True),
        "Engagement": engagement.reset_index(drop=True),
        "Recruitment": _recruitment(first, config),
        "Resignation": exits.reset_index(drop=True),
    }


def _dictionary(japanese: bool) -> str:
    if japanese:
        return """# 人事分析用データ辞書

実在の個人・会社とは無関係な合成データです。CSVはUTF-8（BOM付き）、日付はYYYY-MM-DDです。
練習用の欠損・重複などを意図的に追加する前のデータを使用しています。空欄は該当なし、または値がないことを示します。

| ファイル | 主キー | 収録内容 |
|---|---|---|
| Employee_Master | emp_id | 社員ごとの初回観測時の属性。hire_date は入社日、hire_type は新卒・中途の区分 |
| Monthly_Snapshot | emp_id, base_date, is_primary_position | 月ごとの配属・雇用形態・役職・等級と契約満了日。主所属は True、兼務は False |
| Organization | org_id | 組織階層の組み合わせ。org_lv1 が最上位。役員などの空欄も有効な組織として扱う |
| Compensation | emp_id, base_date | 月ごとの年収額 salary と通貨 currency。月給や実際の支給額ではない |
| Performance | emp_id, base_date | 各月に有効な評価。reviewed が True の月だけが評価実施月 |
| Engagement | emp_id, base_date | 月ごとのエンゲージメントスコア（0〜100） |
| Recruitment | applicant_id | 応募者ごとの応募・面接・内定・決定日、流入経路 source と最終結果 outcome |
| Resignation | emp_id | 期間中の退職日と退職理由。退職していない社員の行は含まない |

## 集計方法

- base_date は対象月の初日です。月末に退職する社員は当月の行に含まれます。退職反映後の人数を求める場合は当月の退職者を除きます。
- Monthly_Snapshot の主所属を選び、社員は emp_id、組織は org_id で結合します。給与・評価・エンゲージメントは emp_id と base_date の両方で結合します。兼務を含むと給与が重複します。
- bonus_amount は年収とは別に、評価月にだけ仮定した賞与額です。評価 S・A・B・C に応じて年収の12・8・5・0%を設定し、年収が空欄の場合は賞与も空欄です。
- 採用選考は社員ごとに1つの架空の求人 requisition_id を割り当て、追加の不採用者や辞退者を模擬生成しています。期間前入社も含み、組織・役職は初回観測値で代用しています。採用実績の集計には hire_date で対象期間を指定してください。
- screened_out は書類不合格、interview_rejected は面接不合格、declined は内定辞退、hired は入社です。hired のみ emp_id があります。未到達の選考段階は空欄です。
- config.json に開始月と生成条件を記録しています。同一の生成ロジック・依存環境・固定シードで再現できます。random_seed が null の場合は再現を保証できません。
"""
    return """# HR analytics data dictionary

Synthetic data. CSV uses UTF-8 with a BOM. Dates are YYYY-MM-DD.
The tables exclude deliberate training errors. Blanks indicate unknown or inapplicable values.

| File | Primary key | Contents |
|---|---|---|
| Employee_Master | emp_id | First observed personal attributes, hire date and graduate or experienced hire_type |
| Monthly_Snapshot | emp_id, base_date, is_primary_position | Monthly assignments, employment type, position, grade and contract expiry. True for primary, False for concurrent |
| Organization | org_id | Unique hierarchy paths starting at org_lv1. Blank lower levels are valid, e.g. for executives |
| Compensation | emp_id, base_date | Annual salary effective each month and its currency. This is an annual rate, not a monthly payment |
| Performance | emp_id, base_date | Effective monthly rating. Filter reviewed to True for review events |
| Engagement | emp_id, base_date | Monthly engagement score from 0 to 100 |
| Recruitment | applicant_id | Application, interview, offer and decision dates, source and final outcome |
| Resignation | emp_id | Exit dates and reasons for leavers in the period |

## Joins and assumptions

- base_date is the first day of the month. The snapshot includes employees leaving at month end. Subtract that month's leavers for headcount after departures.
- Filter Monthly_Snapshot to primary positions. Join employees by emp_id and organizations by org_id. Join compensation, performance and engagement on both emp_id and base_date. Concurrent assignments would duplicate salaries.
- bonus_amount is a separate illustrative payment in review months only. Ratings S, A, B and C pay 12%, 8%, 5% and 0% of annual salary respectively. A missing salary implies a missing bonus.
- Recruitment simulates one requisition_id per hire plus unsuccessful candidates. It includes pre-period hires and uses the first observed organization and position as proxies. Filter hire_date to the reporting period to count hires.
- Outcomes are screened_out, interview_rejected, declined and hired. Only hired applicants have emp_id. Unreached stages are blank.
- config.json records the resolved start month and parameters. Reproduction requires the same generator, dependencies and a fixed random_seed. A null seed does not guarantee reproducibility.
"""


def _entry(name: str) -> ZipInfo:
    # Fixed timestamp keeps archives byte-stable for a given seeded dataset.
    entry = ZipInfo(name)
    entry.compress_type = ZIP_DEFLATED
    return entry


def build_zip(df: pd.DataFrame, config: GeneratorConfig) -> bytes:
    """Write each table directly to ZIP without buffering full CSV strings."""
    settings = asdict(config)
    settings["start_month"] = str(df["base_date"].min())[:7]
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        for name, table in build_tables(df, config).items():
            with archive.open(_entry(f"{name}.csv"), "w") as dest:
                with TextIOWrapper(dest, encoding="utf-8-sig", newline="") as text:
                    table.to_csv(text, index=False, lineterminator="\n", chunksize=10000)
        archive.writestr(_entry("DATA_DICTIONARY.md"), _dictionary(config.language == "Japanese"))
        archive.writestr(_entry("config.json"), json.dumps(settings, indent=2, ensure_ascii=False))
    return buffer.getvalue()
