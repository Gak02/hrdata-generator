"""Integration checks across presets, downloads and the Streamlit form."""
import gzip
import json
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
import pytest
from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest

from hr_generator.presets import PRESETS, preset_config
from hr_generator.results import download, generate_result, json_bytes


@pytest.mark.parametrize("language", ["English", "Japanese"])
@pytest.mark.parametrize("scenario", PRESETS)
def test_preset_reconciles_with_or_without_training_errors(language, scenario):
    config = preset_config(scenario, language, start_month="2025-04", employee_count=50,
                           include_concurrent_positions=True)
    result = generate_result(config, mode="mixed", rate=10)
    series = result.metrics
    assert series.opening.iloc[0] == 50
    assert series.opening.iloc[1:].tolist() == series.closing.iloc[:-1].tolist()
    assert series.closing.iloc[-1] == 50 + series.hires.sum() - series.exits.sum()
    assert result.audit.issue.nunique() == 4
    assert len(result.questions) == 3
    assert len(result.output) > len(result.clean)
    if scenario == "reorg":
        assert series.transfers.sum() > 0
    if scenario == "growth":
        assert series.closing.iloc[-1] > 50


def test_real_files_round_trip_and_training_errors_are_isolated():
    result = generate_result(preset_config(employee_count=50, num_months=3), "mixed", 20)
    as_csv = pd.read_csv(BytesIO(download(result, "csv")[2]))
    assert len(as_csv) == len(result.output)
    assert as_csv.name.isna().any()
    assert len(pd.read_csv(BytesIO(download(result, "audit")[2]))) == len(result.audit)
    assert len(pd.read_csv(BytesIO(download(result, "clean")[2]))) == len(result.clean)
    assert len(json.loads(download(result, "json")[2])) == len(result.output)
    assert len(json.loads(gzip.decompress(json_bytes(result.output, True)))) == len(result.output)
    workbook = load_workbook(BytesIO(download(result, "xlsx")[2]), read_only=True)
    rows = list(workbook.active.values)
    assert list(rows[0]) == list(result.output.columns)
    assert len(rows) == len(as_csv) + 1
    with ZipFile(BytesIO(download(result, "zip")[2])) as archive:
        assert archive.testzip() is None
        assert len(pd.read_csv(archive.open("Monthly_Snapshot.csv"))) == len(result.clean)
        assert pd.read_csv(archive.open("Employee_Master.csv")).name.notna().all()


def _app():
    return AppTest.from_file(str(Path(__file__).parents[1] / "main.py"), default_timeout=30).run()


def test_sample_stays_available_until_successful_regeneration():
    app = _app()
    assert not app.exception and not app.error
    sample = app.session_state["result"]
    assert sample.sample and sample.config.num_months == 12
    assert {"csv", "xlsx"} <= set(app.session_state["downloads"])
    app.number_input(key="count").set_value(310).run()
    assert app.info and app.session_state["result"].config.employee_count == 300
    app.selectbox(key="scenario").select("組織再編").run()
    app.selectbox(key="quality").select("欠損値").run()
    app.toggle(key="concurrent").set_value(True).run()
    app.button(key="generate").click().run()
    assert not app.exception and not app.error
    new = app.session_state["result"]
    assert not new.sample and new.mode == "missing"
    assert new.config.employee_count == 310 and new.config.scenario == "reorg"
    assert new.config.include_concurrent_positions
    app.button(key="make_zip").click().run()
    assert "zip" in app.session_state["downloads"]
    app.number_input(key="JPY_min").set_value(1500).run()
    assert app.button(key="generate").disabled
    assert app.session_state["revision"] == 2
    assert "zip" in app.session_state["downloads"]


def test_english_sample_and_single_month_pay():
    app = _app()
    app.selectbox(key="language").select("English").run()
    app.selectbox(key="scenario").select("Compensation").run()
    app.number_input(key="English_pay_months").set_value(1).run()
    app.selectbox(key="English_currency").select("GBP").run()
    app.button(key="generate").click().run()
    assert not app.exception and not app.error
    saved = app.session_state["result"]
    assert saved.config.currency == "GBP" and saved.config.num_months == 1
    assert saved.config.language == "English" and not saved.metrics.hires.sum()
    assert saved.clean.salary.dropna().between(30000, 100000).all()
