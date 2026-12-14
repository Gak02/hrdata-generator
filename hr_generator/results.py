"""A generated result and on-demand downloads, scoped to a single session."""
from dataclasses import dataclass
from gzip import GzipFile
from io import BytesIO

import pandas as pd
from openpyxl import Workbook

from hr_generator.analytics import monthly_metrics
from hr_generator.exports import build_zip
from hr_generator.generator import generate_dataset
from hr_generator.models import GeneratorConfig
from hr_generator.practice import exercises, inject_quality


@dataclass
class Result:
    config: GeneratorConfig
    mode: str
    rate: int
    clean: pd.DataFrame
    output: pd.DataFrame
    audit: pd.DataFrame
    metrics: pd.DataFrame
    questions: list
    sample: bool = False


def generate_result(config, mode="clean", rate=5, sample=False):
    """Do not change the visible result until every step succeeds."""
    clean = generate_dataset(config)
    if clean.empty:
        raise ValueError("No rows were generated")
    metrics = monthly_metrics(clean, config)
    previous = metrics.closing.shift(fill_value=config.employee_count)
    if (not previous.eq(metrics.opening).all()
            or not (previous + metrics.hires - metrics.exits).eq(metrics.closing).all()):
        raise ValueError("Monthly headcount reconciliation failed")
    questions = exercises(clean, config)
    if mode == "clean":
        output, audit = clean, pd.DataFrame()
    else:
        output, audit = inject_quality(clean, mode, rate / 100, config.random_seed)
    return Result(config, mode, rate, clean, output, audit, metrics, questions, sample)


def csv_bytes(frame):
    buf = BytesIO()
    frame.to_csv(buf, encoding="utf-8-sig", index=False, chunksize=5000)
    return buf.getvalue()


def excel_bytes(frame):
    # Write-only mode keeps memory bounded; split sheets at Excel's row limit.
    buf = BytesIO()
    workbook = Workbook(write_only=True)
    for offset in range(0, len(frame), 1_048_575):
        sheet = workbook.create_sheet()
        sheet.freeze_panes = "C2"
        sheet.append(list(frame.columns))
        chunk = frame.iloc[offset:offset + 1_048_575]
        for row in chunk.itertuples(index=False, name=None):
            sheet.append([None if pd.isna(v) else v for v in row])
    workbook.save(buf)
    return buf.getvalue()


def json_bytes(frame, compress):
    buf = BytesIO()
    stream = GzipFile(fileobj=buf, mode="wb", mtime=0) if compress else buf
    stream.write(b"[")
    for offset in range(0, len(frame), 5000):
        if offset:
            stream.write(b",")
        chunk = frame.iloc[offset:offset+5000].to_json(orient="records", force_ascii=False)
        stream.write(chunk[1:-1].encode("utf-8"))
    stream.write(b"]")
    if compress:
        stream.close()
    return buf.getvalue()


def download(result, kind):
    """Return (filename, MIME type, bytes). Only flat files include injected errors."""
    cfg = result.config
    stem = f"hr_{cfg.scenario}_{cfg.start_month}"
    if kind == "zip":
        return f"{stem}_tables_clean.zip", "application/zip", build_zip(result.clean, cfg)
    if kind == "audit":
        return f"{stem}_answer_key.csv", "text/csv", csv_bytes(result.audit)
    if kind == "clean":
        return f"{stem}_clean.csv", "text/csv", csv_bytes(result.clean)
    stem += "_" + result.mode
    if kind == "csv":
        return f"{stem}.csv", "text/csv", csv_bytes(result.output)
    if kind == "xlsx":
        return (f"{stem}.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                excel_bytes(result.output))
    if kind == "json":
        compress = len(result.output) > 100_000
        ext, mime = ("json.gz", "application/gzip") if compress else ("json", "application/json")
        return f"{stem}.{ext}", mime, json_bytes(result.output, compress)
    raise ValueError(f"Unknown download format {kind!r}")
