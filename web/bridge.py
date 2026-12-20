"""Keep the full synthetic dataset in one worker and return a small JSON view."""

import json
from dataclasses import asdict

from hr_generator.analytics import closing_snapshot
from hr_generator.models import GeneratorConfig
from hr_generator.results import Result, download, generate_result

MAX_ESTIMATED_ROWS = 150_000
PREVIEW_FIRST = [
    "base_date",
    "emp_id",
    "is_primary_position",
    "name",
    "org_lv2",
    "position",
]
_last_result: Result | None = None


def _breakdown(result):
    """Compute each month's composition from clean primary positions only."""
    executive = (
        "役員（部門なし）" if result.config.language == "Japanese" else "Executives"
    )
    groups = result.clean.groupby("base_date", sort=False).indices
    months = []
    for date in result.metrics.index:
        month = result.clean.iloc[groups.get(date, [])]
        roster = closing_snapshot(month, date)
        departments = roster["org_lv2"].fillna(executive)
        pay = []
        for _, group in roster.dropna(subset=["salary"]).groupby("job_grade"):
            values = group["salary"].quantile([0, 0.25, 0.5, 0.75, 1]).tolist()
            pay.append(
                {
                    "position": group["position"].iloc[0],
                    **dict(zip(("min", "q1", "median", "q3", "max"), values)),
                }
            )
        months.append(
            {
                "departments": departments.value_counts().to_dict(),
                "gender": roster["gender"].value_counts().to_dict(),
                "pay": pay,
            }
        )
    return months


def _nullable(frame):
    # Missing salaries, training errors and undefined averages must become JSON null.
    return frame.astype(object).where(frame.notna(), None)


def generate(payload_json: str) -> str:
    """Replace the export source only after the entire new view serializes."""
    global _last_result
    payload = json.loads(payload_json)
    config = GeneratorConfig(**payload["config"])
    months = config.num_months
    hires = config.annual_hires if months > 1 else 0
    estimated_rows = config.employee_count * months + hires * months**2 / 24
    if estimated_rows > MAX_ESTIMATED_ROWS:
        raise ValueError("too_large")

    result = generate_result(config, payload["mode"], payload["rate"])
    columns = PREVIEW_FIRST + [c for c in result.output if c not in PREVIEW_FIRST]
    preview = result.output.head(100)[columns]
    view = json.dumps(
        {
            "config": asdict(config),
            "mode": result.mode,
            "rate": result.rate,
            "rows": len(result.output),
            "issues": len(result.audit),
            "metrics": _nullable(result.metrics.reset_index()).to_dict("records"),
            "breakdown": _breakdown(result),
            "preview": _nullable(preview).to_dict("split", index=False),
            "questions": result.questions,
        },
        ensure_ascii=False,
        allow_nan=False,
    )
    _last_result = result
    return view


def export_file(kind: str) -> tuple[str, str, bytes]:
    """Export the last successful run, including rows beyond the preview."""
    if _last_result is None:
        raise ValueError("no_result")
    return download(_last_result, kind)
