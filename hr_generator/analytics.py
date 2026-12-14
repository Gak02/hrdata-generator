"""Monthly measures for clean workforce snapshots, independent of the UI."""
import pandas as pd

from hr_generator.models import GeneratorConfig


def _roster(rows: pd.DataFrame, date: str) -> pd.DataFrame:
    """Primary positions present during the month, including month-end exits."""
    eligible = (
        rows["is_primary_position"]
        & rows["hire_date"].le(date)
        & (rows["resign_date"].isna() | rows["resign_date"].ge(date))
    )
    return rows.loc[eligible].drop_duplicates("emp_id").set_index("emp_id")


def _closing_mask(roster: pd.DataFrame, date: str) -> pd.Series:
    # ISO strings keep the active sentinel (2999-12-31) out of pandas timestamps.
    next_month = (pd.Timestamp(date) + pd.offsets.MonthBegin()).strftime("%Y-%m-%d")
    end = roster["resign_date"]
    return end.isna() | end.ge(next_month)


def monthly_metrics(df: pd.DataFrame, config: GeneratorConfig) -> pd.DataFrame:
    """Reconcile primary headcount and calculate end-of-month averages.

    Internal moves and grade increases are counted in their effective month,
    even when an employee leaves at the end of that month. A missing month
    breaks the comparison chain. Only one previous closing roster is retained.
    """
    start = config.start_month
    if not start:
        if df.empty:
            start = pd.Timestamp.today().to_period("M") - (config.num_months - 1)
            start = start.start_time
        else:
            start = df["base_date"].min()
    months = pd.date_range(start=start, periods=config.num_months, freq="MS")
    groups = {} if df.empty else df.groupby("base_date", sort=False).indices
    fields = [
        "emp_id", "is_primary_position", "hire_date", "resign_date", "org_lv2",
        "job_grade", "salary", "gender", "engagement_score",
    ]
    previous = None
    records = []
    for date in months.strftime("%Y-%m-%d"):
        item = dict(
            base_date=date, opening=0, hires=0, exits=0, closing=0,
            engagement=float("nan"), salary=float("nan"), female_share=float("nan"),
            transfers=0, promotions=0,
        )
        records.append(item)
        if date not in groups:
            previous = None
            continue
        roster = _roster(df.iloc[groups[date]][fields], date)
        hires = int(roster["hire_date"].eq(date).sum())
        active = _closing_mask(roster, date)
        closing = roster.loc[active]
        item.update(
            opening=len(roster) - hires,
            hires=hires,
            exits=len(roster) - len(closing),
            closing=len(closing),
        )
        if len(closing):
            item.update(
                engagement=closing["engagement_score"].mean(),
                salary=closing["salary"].mean(),
                female_share=closing["gender"].isin(["女性", "Female"]).mean(),
            )
        # Reindex by employee ID so shuffled exports and departures are harmless.
        current = roster[["org_lv2", "job_grade"]].copy()
        current["job_grade"] = pd.to_numeric(
            current["job_grade"].astype("string").str.removeprefix("Lv"), errors="coerce"
        )
        if previous is not None:
            prior = previous.reindex(current.index)
            old, new = prior["org_lv2"], current["org_lv2"]
            item["transfers"] = int((old.notna() & new.notna() & old.ne(new)).sum())
            item["promotions"] = int(current["job_grade"].gt(prior["job_grade"]).sum())
        previous = current.loc[active]
    return pd.DataFrame.from_records(records).set_index("base_date")


def closing_snapshot(df: pd.DataFrame, base_date: str) -> pd.DataFrame:
    """Return one primary row per employee still present after month-end exits."""
    if df.empty:
        return df.copy()
    roster = _roster(df.loc[df["base_date"].eq(base_date)], base_date)
    return roster.loc[_closing_mask(roster, base_date)].reset_index()[df.columns]


def department_counts(df: pd.DataFrame, base_date: str, language: str) -> pd.Series:
    """Closing headcount by department, including executives without a department."""
    if df.empty:
        return pd.Series(dtype="int64", name="count", index=pd.Index([], name="org_lv2"))
    label = "役員（部門なし）" if language == "Japanese" else "Executives"
    org = closing_snapshot(df, base_date)["org_lv2"]
    return org.astype("object").fillna(label).value_counts()
