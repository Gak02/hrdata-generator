"""Monthly trend and month-end composition views, rendered from clean data."""
import plotly.graph_objects as go
import streamlit as st

from hr_generator.analytics import closing_snapshot, department_counts
from hr_generator.presets import PRESETS

BLUE = "#0966db"
TEAL = "#058571"
INK = "#334761"
LABELS = {
    "closing": ("月末在籍人数", "Closing headcount"),
    "hires": ("入社人数", "Hires"),
    "exits": ("退職人数", "Exits"),
    "salary": ("平均年収", "Mean annual pay"),
    "engagement": ("平均エンゲージメント", "Mean engagement"),
    "female_share": ("女性比率", "Female share"),
    "promotions": ("昇格人数", "Promotions"),
    "transfers": ("部門異動人数", "Transfers"),
}


def _show(fig, height=294):
    fig.update_layout(
        height=height, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Helvetica Neue, Hiragino Sans, sans-serif", color=INK, size=12),
        margin=dict(l=10, r=20, t=14, b=10), hoverlabel=dict(bgcolor="white", font_color=INK),
        legend=dict(orientation="h", x=.5, xanchor="center", y=-.1),
    )
    fig.update_yaxes(gridcolor="#e8edf4", zerolinecolor="#e2e9f2", automargin=True)
    fig.update_xaxes(showgrid=False, automargin=True)
    st.plotly_chart(fig, theme=None, use_container_width=True,
                    config={"displayModeBar": False, "scrollZoom": False})


def trend(result, idx):
    cfg, metrics = result.config, result.metrics
    default = PRESETS[cfg.scenario].metric
    choices = {label[idx]: key for key, label in LABELS.items()}
    measure = st.selectbox(("表示指標", "Measure")[idx], list(choices),
                           index=list(LABELS).index(default), key=f"trend_{st.session_state.revision}",
                           label_visibility="collapsed")
    metric = choices[measure]
    values = metrics[metric].astype(float)
    dates = [d[:7] for d in metrics.index]
    precision, unit = ",.0f", ("人", "")[idx]
    if metric == "female_share":
        values, precision, unit = values * 100, ".1f", "%"
    if metric == "salary":
        if cfg.currency == "JPY" and idx == 0:
            values, precision, unit = values / 10000, ",.1f", "万円"
        else:
            unit = " " + cfg.currency
    if metric == "engagement":
        precision, unit = ".1f", ("点", "")[idx]
    if values.isna().all():
        st.caption(("対象データがありません。", "No observations.")[idx])
        return
    fig = go.Figure()
    opts = dict(x=dates, y=values, name=measure,
                hovertemplate="%{x}<br>%{y:" + precision + "}" + unit + "<extra></extra>")
    if metric in {"hires", "exits", "promotions", "transfers"} or len(dates) == 1:
        fig.add_bar(**opts, marker_color=TEAL if metric == "hires" else BLUE, width=.56)
    else:
        fig.add_scatter(**opts, mode="lines+markers", line=dict(color=BLUE, width=3),
                        marker=dict(color="white", size=7, line=dict(width=2, color=BLUE)))
    fig.update_xaxes(type="category", tickmode="array", tickangle=-25,
                     tickvals=dates[::max(1, (len(dates)+7)//8)])
    fig.update_yaxes(tickformat=precision, ticksuffix=unit, nticks=6)
    _show(fig)
    if metric == "promotions" and len(dates) < 12:
        st.caption(("年次評価は生成開始から12カ月ごとです。", "Annual reviews run every 12 months.")[idx])


def breakdown(result, idx):
    months = [day[:7] for day in result.metrics.index]
    month = st.selectbox(("集計月", "Month")[idx], months, index=len(months)-1,
                         key=f"month_{st.session_state.revision}") + "-01"
    roster = closing_snapshot(result.clean, month)
    if roster.empty:
        st.info(("月末の在籍者はいません。", "No employees at month end.")[idx])
        return
    language = ("Japanese", "English")[idx]
    counts = department_counts(result.clean, month, language).sort_values()
    f1 = go.Figure(go.Bar(x=counts.values, y=counts.index, orientation="h", marker_color=BLUE,
                          text=counts.values, textposition="outside",
                          hovertemplate="%{y}  %{x}<extra></extra>"))
    f1.update_xaxes(range=[0, counts.max()*1.25], visible=False)
    f1.update_yaxes(showgrid=False)
    st.markdown(("**月末の部門別人数**", "**Closing headcount by department**")[idx] +
                f"　{len(roster):,}" + ("人", " total")[idx])
    _show(f1, 240)
    dist = roster.gender.value_counts()
    a, b = st.columns([2, 3])
    with a:
        st.markdown(("**性別構成**", "**Gender mix**")[idx])
        f2 = go.Figure(go.Pie(values=dist.values, labels=dist.index, hole=.6,
                              textinfo="percent", marker_colors=[BLUE, TEAL, "#a1adbf"]))
        _show(f2, 260)
    with b:
        st.markdown(("**役職別の年収分布**", "**Pay by position**")[idx] + "  ·  " + result.config.currency)
        f3 = go.Figure()
        for _, group in roster.dropna(subset=["salary"]).groupby("job_grade", sort=True):
            f3.add_box(y=group.salary, name=group.position.iloc[0], marker_color=BLUE,
                       showlegend=False, boxpoints=False)
        f3.update_xaxes(tickangle=-40)
        _show(f3, 260)
