"""Render only the last completed result, independent of edits to the controls."""
from dataclasses import asdict
from html import escape

import pandas as pd
import streamlit as st

from hr_generator.charts import breakdown, trend
from hr_generator.presets import PRESETS, QUALITY
from hr_generator.results import download


def _offer(result, kind, label, idx, eager=False):
    """Prepare small, common downloads once. Don't build large files on every rerun."""
    cache = st.session_state.downloads
    if kind not in cache:
        if not eager:
            button = (label + " を準備", "Prepare " + label)[idx]
            if not st.button(button, use_container_width=True, key="make_" + kind):
                return
        try:
            with st.spinner(("ファイルを準備中…", "Preparing file…")[idx]):
                cache[kind] = download(result, kind)
        except Exception as exc:
            st.error(("ファイル作成に失敗しました。", "Could not prepare the file. ")[idx] + str(exc))
            return
        if not eager:
            st.rerun()
    name, mime, data = cache[kind]
    st.download_button(label, data, name, mime, key="save_" + kind, use_container_width=True)


def _totals(metrics, idx):
    stats = [
        (("期首人数", "Opening"), metrics.opening.iloc[0], "+"),
        (("入社", "Hires"), metrics.hires.sum(), "−"),
        (("退職", "Exits"), metrics.exits.sum(), "="),
        (("期末人数", "Closing"), metrics.closing.iloc[-1], ""),
    ]
    unit = ("人", "")[idx]
    cards = "".join(
        f'<div class="kpi" data-op="{op}"><span>{label[idx]}</span>'
        f'<b>{value:,}<em>{unit}</em></b></div>' for label, value, op in stats)
    st.markdown(f'<div class="strip">{cards}</div>', unsafe_allow_html=True)


def _practice(result, idx):
    if result.mode != "clean":
        st.markdown(("**クレンジング演習**", "**Cleaning challenge**")[idx])
        st.write((
            "単一ファイルを使い、欠損や重複などを探して修正してください。解答の行番号はヘッダーを除いて1から数えます。",
            "Find and correct issues in the flat export. Answer key row numbers start at 1 after the header.",
        )[idx])
        with st.expander(("答え合わせ", "Check your work")[idx]):
            st.write((f"追加したエラーは{len(result.audit):,}件です。",
                      f"{len(result.audit):,} injected issues.")[idx])
            a, b = st.columns(2)
            with a:
                _offer(result, "audit", ("変更箇所 CSV", "Answer key CSV")[idx], idx, True)
            with b:
                _offer(result, "clean", ("元データ CSV", "Original CSV")[idx], idx,
                       len(result.clean) < 20_000)
    st.caption(("解答は意図的な誤りを加える前のデータを使います。月初の名簿には当月の退職者を含みます。",
                "Solutions use clean data. The start-of-month roster includes employees leaving that month.")[idx])
    for n, (question, solution) in enumerate(result.questions, 1):
        st.markdown(f"**{n}.** {question}")
        with st.expander((f"問{n}の解答", f"Answer {n}")[idx]):
            st.write(solution)


def _preview(result, idx):
    frame = result.output
    st.caption((f"保存対象の先頭100行までを表示します。全{len(frame):,}行・{len(frame.columns)}列。",
                f"Up to the first 100 of {len(frame):,} rows · {len(frame.columns)} columns.")[idx])
    keys = ["base_date", "emp_id", "is_primary_position", "name", "org_lv2", "position"]
    st.dataframe(frame.head(100), column_order=keys + [k for k in frame if k not in keys],
                 hide_index=True, use_container_width=True, height=365)
    st.caption(("月初の行にはその月の退職者も含みます。主所属のみを集計するには is_primary_position を True に絞ります。",
                "Each roster includes month-end departures. Filter is_primary_position to True to avoid double counting.")[idx])


def _files(result, idx):
    st.markdown(("**結合練習用の8テーブル**", "**Eight tables for join practice**")[idx])
    st.write(("社員・月次配属・組織・報酬・評価・エンゲージメント・採用・退職のCSVと、データ辞書・生成条件をまとめます。",
              "Employee, assignment, organisation, pay, performance, engagement, recruitment and exit CSVs, with a dictionary and settings.")[idx])
    st.caption(("ZIPには研修用の誤りを含めません。賞与と採用選考は練習用に補った架空の履歴です。",
                "The ZIP excludes training errors. Bonuses and applicant histories are simulated.")[idx])
    a, b = st.columns(2)
    with a:
        _offer(result, "zip", ("8テーブル ZIP", "8-table ZIP")[idx], idx)
    with b:
        _offer(result, "json", "JSON.gz" if len(result.output) > 100_000 else "JSON", idx)
    with st.expander(("今回の生成条件", "Saved settings")[idx]):
        st.json(dict(asdict(result.config), quality=result.mode,
                     issue_percent=result.rate if result.mode != "clean" else 0))
    with st.expander(("項目と集計の説明", "Column and metric guide")[idx]):
        rows = [
            ("base_date", "月初の基準日", "Month start"),
            ("emp_id / name", "社員IDと氏名", "Employee ID and name"),
            ("birth_date / gender", "生年月日と性別", "Birth date and gender"),
            ("address / is_married", "居住都市と婚姻フラグ", "City and marital flag"),
            ("org_lv1 … org_lv6", "会社から順に下位の組織へ。役員は部門なし", "Hierarchy from company down. Executives lack a department."),
            ("is_primary_position", "主所属はTrue、兼務はFalse", "True for primary, False for secondary"),
            ("position / job_grade", "役職と等級", "Position and grade"),
            ("emp_type / job_category", "雇用形態と職種", "Employment type and job family"),
            ("hire_date / hire_type", "入社日と新卒・中途区分", "Hire date and intake type"),
            ("salary / currency", "年収と通貨。派遣社員は年収なし", "Annual pay and currency. No pay for temporary staff."),
            ("performance / reviewed", "評価と評価実施月のフラグ", "Rating and review event flag"),
            ("engagement_score", "エンゲージメント（0〜100）", "Engagement (0–100)"),
            ("contract_end_date", "契約満了日", "Contract expiry"),
            ("resign_date", "退職日。2999-12-31は退職記録なし", "Exit date. 2999-12-31 means no exit recorded."),
            ("resignation_reason", "退職理由", "Exit reason"),
        ]
        table = pd.DataFrame([(row[0], row[idx+1]) for row in rows],
                             columns=[("項目", "Field")[idx], ("説明", "Description")[idx]])
        st.dataframe(table, hide_index=True, use_container_width=True)


def render_results(result, language):
    idx = int(language == "English")
    cfg = result.config
    title = PRESETS[cfg.scenario].title[idx]
    badge = ("サンプル", "Sample")[idx] if result.sample else ("生成済み", "Generated")[idx]
    period = f"{result.metrics.index[0][:7]} – {result.metrics.index[-1][:7]}"
    rows = len(result.output)
    meta = (f"{period}　·　{rows:,}行　·　{cfg.currency}", f"{period}　·　{rows:,} rows　·　{cfg.currency}")[idx]
    main, csv, excel = st.columns([3.5, 1.3, 1.3])
    main.markdown(f'<div class="report">{title}<span class="pill">{badge}</span></div>'
                  f'<div class="meta">{meta}　·　{QUALITY[result.mode][idx]}</div>',
                  unsafe_allow_html=True)
    with csv:
        _offer(result, "csv", "CSV", idx, rows <= 20_000)
    with excel:
        _offer(result, "xlsx", "Excel", idx, rows <= 5_000)
    if result.mode != "clean":
        st.warning(("単一ファイルは演習用です。人数・グラフ・解答・ZIPは元のデータに基づきます。",
                    "Flat files contain practice errors. Metrics, charts, solutions and ZIP use clean data.")[idx])
    _totals(result.metrics, idx)
    labels = (["月別推移", "構成", "データ表", "練習問題", "出力・項目"],
              ["Trends", "Breakdown", "Preview", "Exercises", "Files & fields"])[idx]
    trends, detail, preview, practice, files = st.tabs(labels)
    with trends:
        trend(result, idx)
        st.caption(("月末の在籍人数は主所属で集計し、当月の退職者を除いています。",
                    "Closing headcount counts primary assignments after month-end departures.")[idx])
        if result.questions:
            tip = escape(result.questions[0][0])
            st.markdown('<div class="question"><strong>' + ("練習問題", "Exercise")[idx] +
                        '</strong>' + tip + '</div>', unsafe_allow_html=True)
    with detail:
        breakdown(result, idx)
    with preview:
        _preview(result, idx)
    with practice:
        _practice(result, idx)
    with files:
        _files(result, idx)
