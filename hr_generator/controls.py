"""Editable settings. Generating is always explicit after the initial example."""
from dataclasses import replace

import streamlit as st

from hr_generator.config import MIN_EMPLOYEES, MAX_EMPLOYEES
from hr_generator.presets import PATTERNS, PRESETS, QUALITY, SALARIES, preset_config


def settings(language):
    index = int(language == "English")

    def tr(ja, en):
        return (ja, en)[index]

    st.markdown(f'**{tr("何を分析しますか？", "What would you like to explore?")}**')
    scenarios = {item.title[index]: code for code, item in PRESETS.items()}
    scenario = scenarios[st.selectbox(
        tr("分析テンプレート", "Scenario"), list(scenarios), key="scenario", label_visibility="collapsed")]
    preset = PRESETS[scenario]
    default = preset_config(scenario, language)
    st.caption(preset.description[index])
    # Reapply the new preset's defaults, even when two presets share a setting.
    key = f"{language}_{scenario}_"
    a, b = st.columns(2)
    count = a.number_input(tr("期首人数", "Opening staff"), MIN_EMPLOYEES, MAX_EMPLOYEES,
                           default.employee_count, step=10, key="count")
    months = b.number_input(tr("月数", "Months"), 1, 60, default.num_months, key=key+"months")
    a, b = st.columns(2)
    yr, mo = map(int, default.start_month.split("-"))
    year = a.number_input(tr("開始年", "Start year"), 1990, 2100, yr, key=key+"year")
    month = b.number_input(tr("開始月", "Start month"), 1, 12, mo, key=key+"month")
    patterns = {label[index]: code for code, label in PATTERNS.items()}
    pattern = patterns[st.selectbox(tr("採用パターン", "Hiring pattern"), list(patterns),
                                    index=list(PATTERNS).index(preset.pattern), key=key+"pattern")]
    if months == 1:
        st.caption(tr("初月は期首社員のみ。採用・異動は2カ月以上で確認できます。",
                      "Month one contains existing staff. Use multiple months to see hires and transfers."))
    elif months < 12 and scenario in ("performance", "pay"):
        st.caption(tr("評価や昇給の変化を見るには12カ月以上を選びます。",
                      "Choose at least 12 months to include an annual review."))
    with st.expander(tr("詳細設定", "Advanced settings")):
        hires = st.number_input(tr("年間採用人数", "Annual hires"), 0, 10_000, preset.hires,
                                key=key+"hires", disabled=months == 1,
                                help=tr("初月は期首社員のみ。2カ月目から採用します。",
                                        "The opening month is the initial roster. Hiring starts in month two."))
        exits = st.slider(tr("年間離職率の基準（%）", "Baseline annual exit rate (%)"),
                          0, 60, preset.exits, key=key+"exits",
                          help=tr("勤続年数やスコアにより実績は変わります。",
                                  "Actual exits vary with tenure and engagement."))
        women = st.slider(tr("女性比率（%）", "Female share (%)"), 0, 98, preset.women,
                          key=key+"women", help=tr("その他の比率は2%です。", "Other is set to 2%."))
        grads = st.slider(tr("新卒採用比率（%）", "Graduate intake (%)"), 0, 100,
                          preset.graduates, key=key+"graduates")
        age = st.slider(tr("在籍開始時の年齢（歳）", "Age at first observation"), 18, 65,
                        default.age_range, key="age")
        depth = st.slider(tr("組織階層数", "Organisation levels"), 2, 6, 4, key="levels")
        concurrent = st.toggle(tr("兼務を含める", "Include concurrent positions"), key="concurrent")
        promotions = st.slider(tr("年間昇格確率（%）", "Annual promotion chance (%)"),
                               0, 100, preset.promotions, key=key+"promotions")
        growth = st.slider(tr("評価Bの昇給率（%）", "Pay rise for B rating (%)"), 0, 20,
                           preset.raise_pct, key=key+"growth")
        currency = st.selectbox(tr("年収の通貨", "Salary currency"), list(SALARIES),
                                index=list(SALARIES).index(default.currency), key=language+"_currency")
        lo, hi, step = SALARIES[currency]
        man = index == 0 and currency == "JPY"
        factor = 10_000 if man else 1
        unit = "万円" if man else currency
        low = st.number_input(tr(f"年収下限（{unit}）", f"Minimum salary ({unit})"),
                              1, 100_000_000//factor, lo//factor, step//factor, key=currency+"_min")
        high = st.number_input(tr(f"年収上限（{unit}）", f"Maximum salary ({unit})"),
                               1, 100_000_000//factor, hi//factor, step//factor, key=currency+"_max")
        seed = st.number_input(tr("乱数シード", "Random seed"), 0, 2**32-1, 42, key="seed",
                               help=tr("同じ設定とシード値で再現できます。", "Repeat the same settings and seed to reproduce the data."))
    modes = {label[index]: code for code, label in QUALITY.items()}
    mode = modes[st.selectbox(tr("データ品質", "Data quality"), list(modes), key="quality")]
    rate = 5
    if mode != "clean":
        rate = st.slider(tr("エラーを加える行の割合（%）", "Rows to modify (%)"), 1, 25, 5, key="rate")
        st.caption(tr("演習用の単一ファイルだけに混ぜます。", "Only flat files contain training errors."))
    valid = low <= high
    if not valid:
        st.error(tr("年収の上限を下限以上にしてください。", "Maximum salary must be at least the minimum."))
    if count * months + hires * months**2 / 24 > 150_000:
        st.caption(tr("大量の行を生成します。集計・ダウンロードに時間がかかります。",
                      "A large request. Generation and exports may take longer."))
    submit = st.button(tr("この条件で生成", "Generate dataset"), key="generate",
                       type="primary", use_container_width=True, disabled=not valid)
    config = replace(
        default, employee_count=count, num_months=months, start_month=f"{year:04d}-{month:02d}",
        age_range=age, salary_range=(low*factor, high*factor), currency=currency,
        include_concurrent_positions=concurrent, org_depth=depth, annual_hires=hires if months>1 else 0,
        hiring_pattern=pattern, promotion_rate=promotions/100, salary_growth=growth/100,
        resignation_rate=exits/100, female_share=women/100, graduate_share=grads/100, random_seed=seed,
    )
    return config, mode, rate, submit
