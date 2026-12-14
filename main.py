"""Streamlit entry point. All generated data stays in this browser session."""
import logging
from pathlib import Path

import streamlit as st

from hr_generator.controls import settings
from hr_generator.presets import preset_config
from hr_generator.results import generate_result
from hr_generator.views import render_results


def main():
    st.set_page_config(page_title="HR Data Generator", page_icon="📊", layout="wide")
    css = Path(__file__).with_name("hr_generator").joinpath("styles.css").read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
    header, selector = st.columns([5, 1])
    selected = selector.selectbox(
        "言語 / Language", ["日本語", "English"], key="language", label_visibility="collapsed")
    language = "Japanese" if selected == "日本語" else "English"
    ja = language == "Japanese"
    intro = ("実在の社員情報を使わずに、Excel・Tableau・Pythonで人事分析を練習できます。" if ja else
             "Practise HR analytics in Excel, Tableau or Python with synthetic workforce data.")
    header.markdown(
        '<div class="brand"><span class="mark" aria-hidden="true"><i></i><i></i><i></i></span>'
        f'HR Data Generator</div><div class="intro">{intro}</div>', unsafe_allow_html=True)

    controls, results = st.columns([3, 7], gap="medium")
    with controls, st.container(border=True):
        config, mode, rate, submit = settings(language)
    with results, st.container(border=True):
        state = st.session_state
        # While viewing the built-in sample, localise that sample too. Never
        # discard a user-generated dataset merely because the locale changed.
        sample = ("result" not in state or
                  (state.result.sample and state.result.config.language != language))
        if submit or sample:
            with st.spinner("データを生成中…" if ja else "Generating dataset…"):
                try:
                    new = (generate_result(config, mode, rate) if submit else
                           generate_result(preset_config(language=language), sample=True))
                except Exception as exc:
                    logging.exception("Dataset generation failed")
                    st.error(("生成に失敗しました。設定を確認してください。" if ja else
                              "Generation failed. Review your settings. ") + str(exc))
                else:
                    state.result = new
                    state.downloads = {}
                    state.revision = state.get("revision", 0) + 1
        if "result" in state:
            saved = state.result
            changed = (config, mode, rate) != (saved.config, saved.mode, saved.rate)
            if changed:
                st.info("条件を編集中です。下の表示と保存対象は、再生成するまで変わりません。" if ja else
                        "Settings edited. The preview and downloads still use the previous settings.")
            render_results(saved, language)
    st.caption("[GitHub](https://github.com/Gak02/hrdata-generator)　·　"
               "[𝕏 @hrdata_gen](https://x.com/hrdata_gen)　·　"
               "[Contact](mailto:hrdata.generator@gmail.com)")


if __name__ == "__main__":
    main()
