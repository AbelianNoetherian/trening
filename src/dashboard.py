"""
Streamlit dashboard over the training log.

Thin UI layer only -- reuses main.build_context() (the same function the
markdown report is built from), so every number/chart here stays in sync
with `python main.py`'s output by construction. Simple single-series trends
(e1RM, bodyweight, jump, volume) render as native interactive charts; the
more complex composite charts (shin trend, readiness, training load, sprint
PR, KPI) reuse the already-saved matplotlib images from plotting.py rather
than being rebuilt natively.

Run: streamlit run src/dashboard.py
"""

import altair as alt
import streamlit as st

import config
import data
import main
import metrics
import report

st.set_page_config(page_title="Training log", layout="wide")

_CACHE_TTL_SECONDS = 24 * 60 * 60  # be polite to Google Sheets: fetch at most once/day


@st.cache_data(ttl=_CACHE_TTL_SECONDS, show_spinner="Fetching from Google Sheets...")
def _load_tables(offline: bool) -> dict:
    return data.load_all(offline=offline)


def _metric(label: str, value: str, delta: str | None = None) -> None:
    st.metric(label, value, delta=delta)


def _render_overview(ctx: dict) -> None:
    cols = st.columns(4)
    cols[0].metric("Block", ctx.get("current_block") or "unknown")
    cols[1].metric("Shin", ctx["shin_alert"]["note"])

    flagged = ctx.get("readiness_flagged_today")
    cols[2].metric(
        "Readiness",
        "convert to LOW" if flagged else ("OK" if flagged is False else "no data"),
    )

    bw_df = ctx.get("bodyweight_df")
    if bw_df is not None and not bw_df.empty:
        latest = bw_df.iloc[-1]
        cols[3].metric(
            "Bodyweight",
            f"{latest['bodyweight_kg']:.1f} kg",
            "ahead of target" if latest["ahead_of_target"] else "behind target",
        )
    else:
        cols[3].metric("Bodyweight", "no data")

    st.divider()
    st.markdown(report._section_alerts(ctx))

    weekly_review_df = ctx.get("weekly_review_df")
    if weekly_review_df is not None and not weekly_review_df.empty:
        st.divider()
        latest = weekly_review_df.iloc[-1]
        _metric("Latest weekly score", f"{latest['score']:.0f}/10")
        st.bar_chart(weekly_review_df.set_index("week_start")["score"])


def _render_bodyweight(ctx: dict) -> None:
    bw_df = ctx.get("bodyweight_df")
    if bw_df is None or bw_df.empty:
        st.info("No bodyweight logged yet.")
        return
    latest = bw_df.iloc[-1]
    delta = None
    if len(bw_df) > 1:
        delta = f"{latest['bodyweight_kg'] - bw_df['bodyweight_kg'].iloc[-2]:+.1f} kg"
    _metric("Latest bodyweight", f"{latest['bodyweight_kg']:.1f} kg", delta)
    st.caption(
        f"Target: {latest['target_kg']:.1f} kg today, at a "
        f"{config.BODYWEIGHT_TARGET_KG_PER_WEEK * 1000:.0f} g/week pace."
    )

    # A zero-anchored y-axis (st.line_chart's default) flattens a few kg of
    # real fluctuation into a straight line -- zoom to the data's own range
    # instead, padded by 1kg, so it stays sensible as the goal progresses.
    long_df = bw_df.melt(
        "date",
        value_vars=["bodyweight_kg", "target_kg"],
        var_name="series",
        value_name="kg",
    )
    y_min, y_max = long_df["kg"].min() - 1, long_df["kg"].max() + 1
    chart = (
        alt.Chart(long_df)
        .mark_line(point=True)
        .encode(
            x=alt.X("date:T", title=None),
            y=alt.Y("kg:Q", scale=alt.Scale(domain=[y_min, y_max]), title="kg"),
            color=alt.Color("series:N", title=None),
        )
    )
    st.altair_chart(chart, width=800)


def _render_sleep(ctx: dict) -> None:
    sleep_df = ctx.get("sleep_df")
    if sleep_df is None or sleep_df.empty:
        st.info("No sleep logged yet.")
        return
    latest = sleep_df.iloc[-1]
    _metric("Last logged night", f"{latest['sleep_h']:.1f} h")
    st.caption(
        f"Goal {config.SLEEP_GOAL_HOURS}h/night. Rolling "
        f"{config.SLEEP_DEBT_WINDOW_DAYS}-day debt threshold: "
        f"{config.SLEEP_DEBT_THRESHOLD_H}h."
    )
    st.bar_chart(sleep_df.set_index("date")["sleep_h"])
    st.line_chart(sleep_df.set_index("date")["rolling_debt_h"])


def _render_recovery(ctx: dict) -> None:
    recovery_df = ctx.get("recovery_df")
    if recovery_df is None or recovery_df.empty:
        st.info("No RHR/HRV/sleep score logged yet.")
        return
    cols = st.columns(3)
    for col, metric, label, unit in zip(
        cols,
        ["rhr", "hrv", "sleep_score"],
        ["Resting HR", "HRV", "Sleep score"],
        ["bpm", "ms", ""],
    ):
        latest = recovery_df.dropna(subset=[metric])
        if latest.empty:
            col.metric(label, "no data")
            continue
        value = latest[metric].iloc[-1]
        col.metric(label, f"{value:.0f} {unit}".strip())

    st.caption("Daily value with 7-day rolling average overlay.")
    panels = [
        (
            "rhr",
            "rhr_7d_avg",
            "Resting heart rate (bpm)",
            config.RHR_CHART_PAD_BPM,
            0,
            None,
        ),
        ("hrv", "hrv_7d_avg", "HRV (ms)", config.HRV_CHART_PAD_MS, 0, None),
        (
            "sleep_score",
            "sleep_score_7d_avg",
            "Garmin sleep score",
            config.SLEEP_SCORE_CHART_PAD,
            config.SLEEP_SCORE_MIN,
            config.SLEEP_SCORE_MAX,
        ),
    ]
    for metric_col, avg_col, label, pad, floor, ceiling in panels:
        st.caption(label)
        long_df = recovery_df.melt(
            "date",
            value_vars=[metric_col, avg_col],
            var_name="series",
            value_name="value",
        )
        y_min, y_max = metrics.axis_bounds(
            recovery_df[[metric_col, avg_col]].stack(), pad, floor, ceiling
        )
        chart = (
            alt.Chart(long_df)
            .mark_line(point=True)
            .encode(
                x=alt.X("date:T", title=None),
                y=alt.Y("value:Q", scale=alt.Scale(domain=[y_min, y_max]), title=None),
                color=alt.Color("series:N", title=None),
            )
        )
        st.altair_chart(chart, width=800)


def _render_strength_targets(ctx: dict) -> None:
    targets = ctx.get("strength_targets") or []
    if not targets:
        return
    rows = []
    for t in targets:
        if t.get("current_kg") is None:
            status = t.get("note", "no data")
        elif t.get("on_pace") is True and t.get("projected_hit_date") is None:
            status = "target already met"
        elif t.get("projected_hit_date") is not None:
            pace = "on pace" if t["on_pace"] else "behind pace"
            status = f"{pace} -- projected {t['projected_hit_date'].date()} (n={t['n_points']})"
        else:
            status = t.get("note", "")
        rows.append(
            {
                "exercise": t["exercise"],
                "current (kg)": t.get("current_kg"),
                "target (kg)": t["target_kg"],
                "progress": t.get("progress_pct"),
                "status": status,
            }
        )
    st.caption(f"Strength targets (by {config.STRENGTH_TARGET_DATE})")
    st.caption(
        "Projected dates are a rough linear-trend extrapolation -- with only a few logged "
        "points they can swing wildly, treat as directional only."
    )
    st.dataframe(rows, hide_index=True)


def _render_strength(ctx: dict) -> None:
    _render_strength_targets(ctx)
    sections = {entry["exercise"]: entry for entry in ctx.get("strength_sections", [])}
    if not sections:
        st.info("No strength sets logged yet.")
        return
    exercise = st.selectbox("Exercise", sorted(sections))
    entry = sections[exercise]
    if entry["latest_e1rm"] is not None:
        e1rm_df = entry["e1rm_df"]
        delta = None
        if len(e1rm_df) > 1:
            delta = f"{e1rm_df['e1rm'].iloc[-1] - e1rm_df['e1rm'].iloc[-2]:+.1f} kg"
        _metric("Latest estimated 1RM", f"{entry['latest_e1rm']:.1f} kg", delta)
        st.line_chart(e1rm_df.set_index("date")["e1rm"])
    if entry.get("latest_xbw") is not None:
        xbw_df = entry["xbw_df"]
        delta = None
        if len(xbw_df) > 1:
            delta = f"{xbw_df['xbw'].iloc[-1] - xbw_df['xbw'].iloc[-2]:+.2f}x"
        _metric("Latest xBW", f"{entry['latest_xbw']:.2f}x bodyweight", delta)
        st.line_chart(xbw_df.set_index("date")["xbw"])
    if not entry["volume_df"].empty:
        st.caption("Weekly volume load (kg x reps)")
        st.bar_chart(entry["volume_df"].set_index("date")["volume"])


def _render_jumps(ctx: dict) -> None:
    sections = {entry["exercise"]: entry for entry in ctx.get("jump_sections", [])}
    if not sections:
        st.info("No jumps logged yet.")
        return
    st.dataframe(ctx["jump_board"], hide_index=True)
    exercise = st.selectbox("Exercise", sorted(sections))
    st.line_chart(sections[exercise]["trend_df"].set_index("date")["jump_m"])


def _render_sprint(ctx: dict) -> None:
    st.subheader("PR board")
    st.dataframe(ctx.get("sprint_pr_board"), hide_index=True)
    if ctx.get("sprint_volume_fig"):
        st.image(ctx["sprint_volume_fig"])

    for p in ctx.get("predictions", []):
        with st.expander(f"{p['exercise']} {p['distance_m']}m ({p['timing_method']})"):
            trend, intensity = p.get("trend", {}), p.get("intensity", {})
            if trend.get("prediction") == trend.get("prediction"):  # not NaN
                st.write(
                    f"Trend extrapolation: {trend['prediction']:.2f}s "
                    f"(R²={trend['r_squared']:.2f}, n={trend['n_points']})"
                )
            if intensity.get("prediction") == intensity.get("prediction"):
                st.write(
                    f"Intensity-based: {intensity['prediction']:.2f}s "
                    f"(R²={intensity['r_squared']:.2f}, n={intensity['n_points']})"
                )

    for fig in ctx.get("sprint_pr_figs", {}).values():
        if fig:
            st.image(fig)


def _render_shin_load(ctx: dict) -> None:
    for fig in (
        ctx.get("shin_fig"),
        ctx.get("readiness_fig"),
        ctx.get("training_load_fig"),
        ctx.get("execution_score_fig"),
    ):
        if fig:
            st.image(fig)
    ms_df = ctx.get("monotony_strain_df")
    if ms_df is not None and not ms_df.empty:
        st.caption("Recent weekly monotony/strain")
        st.dataframe(ms_df.tail(6), hide_index=True)


def _render_kpi(ctx: dict) -> None:
    figs = ctx.get("kpi_figs", {})
    if not figs:
        st.info("No KPI test results logged yet.")
        return
    for test, fig in figs.items():
        st.subheader(test)
        if fig:
            st.image(fig)


def render() -> None:
    st.sidebar.title("Training log")
    offline = st.sidebar.checkbox("Offline (local cache only)", value=False)
    if st.sidebar.button("Refresh from Sheets now"):
        _load_tables.clear()
    st.sidebar.caption(
        "Sheet data is cached for 24h to avoid hammering Google Sheets on every "
        "page load -- use the button above to force an immediate refresh."
    )

    tables = _load_tables(offline)
    ctx = main.build_context(tables)

    st.title("Training log dashboard")
    st.caption(f"Generated {ctx['generated_at']:%Y-%m-%d %H:%M}")

    tabs = st.tabs(
        [
            "Overview",
            "Bodyweight",
            "Sleep",
            "Recovery",
            "Strength",
            "Jumps",
            "Sprint",
            "Shin & load",
            "KPI",
        ]
    )
    with tabs[0]:
        _render_overview(ctx)
    with tabs[1]:
        _render_bodyweight(ctx)
    with tabs[2]:
        _render_sleep(ctx)
    with tabs[3]:
        _render_recovery(ctx)
    with tabs[4]:
        _render_strength(ctx)
    with tabs[5]:
        _render_jumps(ctx)
    with tabs[6]:
        _render_sprint(ctx)
    with tabs[7]:
        _render_shin_load(ctx)
    with tabs[8]:
        _render_kpi(ctx)


render()
