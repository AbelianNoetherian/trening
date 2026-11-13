"""
Streamlit dashboard over the training log.

Thin UI layer only -- reuses main.build_context() (the same function the
markdown report is built from), so every number/chart here stays in sync
with `python main.py`'s output by construction. Simple single-series trends
(e1RM, bodyweight, jump, volume) render as native Altair charts built
directly here; the more complex composite charts (shin trend, readiness,
training load, execution score, KPI, sprint volume, sprint PR) come from
plotting.py as Plotly Figure objects, rendered via st.plotly_chart.

Run: streamlit run src/dashboard.py
"""

import altair as alt
import pandas as pd
import streamlit as st

import config
import data
import main
import metrics
import report

st.set_page_config(page_title="Training log", layout="wide")

_CACHE_TTL_SECONDS = 24 * 60 * 60  # be polite to Google Sheets: fetch at most once/day
_CONTEXT_CACHE_TTL_SECONDS = 60 * 60  # metrics/figures: recompute at most once/hour


@st.cache_data(ttl=_CACHE_TTL_SECONDS, show_spinner="🏋️Fetching from Google Sheets...")
def _load_tables(offline: bool) -> dict:
    return data.load_all(offline=offline)


@st.cache_data(ttl=_CONTEXT_CACHE_TTL_SECONDS, show_spinner="🏃Computing metrics...")
def _build_context(tables: dict) -> dict:
    return main.build_context(tables)


def _metric(label: str, value: str, delta: str | None = None) -> None:
    st.metric(label, value, delta=delta)


def _flagged_band_chart(ranges: list):
    """
    Altair red background band(s) for flagged date ranges (metrics.
    flagged_date_ranges), meant to be layered under a line chart via `+`
    (e.g. `_flagged_band_chart(ranges) + line_chart`) -- omitting y/y2
    encoding makes mark_rect span the chart's full height automatically.
    Returns None (nothing to layer) when there are no ranges.
    """
    if not ranges:
        return None
    bands_df = pd.DataFrame(
        [{"start": start, "end": end + pd.Timedelta(days=1)} for start, end in ranges]
    )
    return (
        alt.Chart(bands_df)
        .mark_rect(opacity=0.22, color="#de3210")
        .encode(x="start:T", x2="end:T")
    )


def _padded_line_chart(
    df,
    x: str,
    y: str,
    y_title: str,
    pad: float | None = None,
    floor: float | None = None,
    ceiling: float | None = None,
) -> None:
    """
    Line+point chart zoomed to the data's own range (padded), rather than
    st.line_chart's default zero-anchored y-axis -- which flattens real
    fluctuation into a near-straight line whenever the data sits well above
    zero (e.g. e1RM in the 100s of kg, sleep score in the 80s). `pad`
    defaults to 10% of the data's range (or a flat 1.0 for a single value).
    """
    values = df[y]
    if pad is None:
        valid = values.dropna()
        span = (valid.max() - valid.min()) if not valid.empty else 0
        pad = span * 0.1 if span > 0 else 1.0
    y_min, y_max = metrics.axis_bounds(values, pad, floor, ceiling)
    chart = (
        alt.Chart(df)
        .mark_line(point=True)
        .encode(
            x=alt.X(f"{x}:T", title=None),
            y=alt.Y(f"{y}:Q", scale=alt.Scale(domain=[y_min, y_max]), title=y_title),
        )
    )
    st.altair_chart(chart, width=800)


def _render_this_week(ctx: dict) -> None:
    plan = ctx.get("today_plan") or {}
    if not plan.get("in_block"):
        st.info(
            "Today isn't inside a block with a detailed day-by-day plan yet (per "
            "sessions.csv's logged block, or the config fallback calendar if nothing's "
            "logged yet). Currently covered: Blocks A-D."
        )
        return

    header = f"Block {plan['block_key']} -- Week {plan['week']} of {plan['n_weeks']}"
    flags = [
        label
        for label, on in (("deload", plan["is_deload"]), ("test", plan.get("is_test")))
        if on
    ]
    if flags:
        header += f" ({' + '.join(flags)})"
    st.subheader(header)
    if plan.get("theme"):
        st.caption(plan["theme"])

    if plan.get("repeat_note"):
        st.info(f"Schedule adjusted: {plan['repeat_note']}")

    niggle = plan.get("niggle_gate") or {}
    if niggle.get("active"):
        parts = ", ".join(f"{part} {score}" for part, score in niggle["flags"].items())
        st.warning(
            f"Niggle gate this week ({parts}): no pogos, hurdle hops or depth work, "
            "Sunday plyos light, Thursday at the guardrail minimum with a strict stop rule."
        )

    tl = plan.get("shin_traffic_light") or {}
    if tl.get("color") == "unknown":
        st.caption(
            "No shin score logged yet -- log one before training so the traffic "
            "light can flag substitutions."
        )
    elif tl.get("color") and tl["color"] != "Green":
        st.warning(
            f"Shin: {tl['color']} (score {tl['score']}, logged {tl['date'].date()}). "
            f"{tl['note']}"
        )

    if plan.get("readiness_flagged_today"):
        st.warning(
            "Readiness check flagged today as a LOW day (SLJ well below the rolling "
            "2-week best) -- consider converting today's HIGH session to tempo/bike/skills."
        )

    week_plan = plan["week_plan"]
    slots = list(week_plan)
    today_slot = plan.get("slot")
    moved = (
        f" (moved: {plan['slot_override_reason']})" if plan.get("slot_override_reason") else ""
    )
    if today_slot is None:
        st.caption(
            f"Today is a scheduled rest day{moved} -- "
            + (plan.get("rest_day_note") or "walks fine.")
        )
    elif today_slot in week_plan:
        st.caption(f"Scheduled for today{moved}: {week_plan[today_slot]['slot_name']}")

    if today_slot in slots:
        default = slots.index(today_slot)
    else:
        # Rest day: preselect the next session later this week.
        weekday = plan["date"].weekday()
        upcoming = [
            i for i, s in enumerate(slots)
            if week_plan[s].get("weekday") is not None and week_plan[s]["weekday"] > weekday
        ]
        default = upcoming[0] if upcoming else 0
    selected = st.selectbox(
        "Session",
        slots,
        index=default,
        format_func=lambda s: week_plan[s]["slot_name"],
        help="Every session of this plan-week, so you can do them in a different "
        "order than the weekday template. Logging works the same either way.",
    )
    session = week_plan[selected]
    if session["session_types"]:
        st.caption("Session type(s): " + ", ".join(session["session_types"]))
    if session.get("external"):
        st.info(
            "Coach-run session: follow the group program. Below are your personal "
            "guardrails, not a prescription."
        )
    for label, detail in session["items"]:
        st.markdown(f"**{label}:** {detail}")
    for label, items in session.get("fallback") or []:
        with st.expander(f"If you can't attend: {label}"):
            for item_label, detail in items:
                st.markdown(f"**{item_label}:** {detail}")

    logged = plan.get("logged_this_week") or []
    if logged:
        st.divider()
        st.caption("Logged this week:")
        logged_df = pd.DataFrame(logged)
        logged_df["date"] = logged_df["date"].dt.strftime("%a %d %b")
        st.dataframe(logged_df, hide_index=True)


def _render_recap(recap: dict | None, kind_label: str) -> bool:
    """
    One recap banner (block or year), shown only while ctx["block_recap"]/
    ["year_recap"] is non-None -- see metrics.block_recap/year_recap for the
    config.RECAP_WINDOW_DAYS trigger window. Returns whether it rendered
    anything, so the caller only adds a divider when a banner is present.
    """
    if not recap:
        return False
    with st.container(border=True):
        st.subheader(
            f"\U0001f4e6 {kind_label} {recap['label']} recap "
            f"({recap['start']:%b %d} - {recap['end']:%b %d})"
        )
        row1 = st.columns(5)
        row1[0].metric("Sessions logged", recap["n_sessions"])
        adherence = recap["adherence"]
        row1[1].metric(
            "Adherence",
            f"{adherence['completed']}/{adherence['planned']}"
            if adherence["planned"]
            else "no data",
            f"{adherence['pct']:.0f}%" if adherence["pct"] is not None else None,
            delta_color="off",
        )
        row1[2].metric(
            "Avg execution score",
            f"{recap['avg_execution_score']:.1f}/3"
            if recap["avg_execution_score"] is not None
            else "no data",
        )
        row1[3].metric("Sprint distance", f"{recap['total_sprint_distance_m']:.0f} m")
        row1[4].metric(
            "Avg subjective score",
            f"{recap['avg_subjective_score']:.1f}/10"
            if recap["avg_subjective_score"] is not None
            else "not logged",
        )
        row2 = st.columns(4)
        row2[0].metric(
            "Bike",
            f"{recap['total_bike_distance_km']:.1f} km",
            f"{recap['total_bike_duration_min']:.0f} min",
            delta_color="off",
        )
        row2[1].metric("Total volume lifted", f"{recap['total_volume_kg']:.0f} kg")
        row2[2].metric(
            "Avg sleep score",
            f"{recap['avg_sleep_score']:.0f}"
            if recap["avg_sleep_score"] is not None
            else "no data",
        )
        row2[3].metric(
            "Worst shin score",
            recap["worst_shin_score"]
            if recap["worst_shin_score"] is not None
            else "no data",
        )
        if recap["volume_by_main_lift"]:
            st.caption(
                "By main lift: "
                + ", ".join(
                    f"{ex} {kg:.0f} kg"
                    for ex, kg in recap["volume_by_main_lift"].items()
                )
            )

        e1rm_lines = [
            f"- {exercise}: {p['first_kg']:.1f} kg ({p['first_date']:%b %d}) "
            f"-> {p['last_kg']:.1f} kg ({p['last_date']:%b %d}) "
            f"({'+' if p['delta_kg'] >= 0 else ''}{p['delta_kg']:.1f} kg)"
            for exercise, p in recap["e1rm_progress"].items()
        ]
        if e1rm_lines:
            st.caption("e1RM change across the span (first vs. last logged set):")
            st.markdown("\n".join(e1rm_lines))

        pr_lines = [
            f"- {row['exercise']} {row['distance_m']:.0f}m ({row['timing_method']}): {row['best_time_s']:.2f}s"
            for _, row in recap["sprint_pr_board"].iterrows()
        ] + [
            f"- {row['exercise']}: {row['best_jump_m']:.2f}m"
            for _, row in recap["jump_pr_board"].iterrows()
        ]
        if pr_lines:
            st.caption("Bests set during this span:")
            st.markdown("\n".join(pr_lines))

        pb_progress = recap["pb_progress"]
        if pb_progress:
            pb_lines = [
                f"- {row['exercise']} {row['distance_m']:.0f}m ({row['timing_method']}): "
                f"{row['previous_best_s']:.2f}s -> {row['current_best_s']:.2f}s "
                f"({row['delta_s']:+.2f}s)"
                for row in pb_progress["sprint"]
            ] + [
                f"- {row['exercise']}: {row['previous_best_m']:.2f}m -> {row['current_best_m']:.2f}m "
                f"({row['delta_m']:+.2f}m)"
                for row in pb_progress["jump"]
            ]
            if pb_lines:
                st.caption(
                    f"PB progress vs. {kind_label.lower()} {recap['previous_label']}:"
                )
                st.markdown("\n".join(pb_lines))
        elif recap["previous_label"] is None:
            st.caption(
                f"PB progress unlocks once a second full {kind_label.lower()} has been completed."
            )

        st.caption(
            f"Showing because {kind_label.lower()} {recap['triggered_by']} has started -- "
            f"visible for {config.RECAP_WINDOW_DAYS} days from its first logged session."
        )
    return True


def _render_overview(ctx: dict) -> None:
    recap_shown = _render_recap(ctx.get("block_recap"), "Block")
    recap_shown = _render_recap(ctx.get("year_recap"), "Year") or recap_shown
    if recap_shown:
        st.divider()

    cols = st.columns(5)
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
        cols[3].metric("Bodyweight", f"{latest['bodyweight_kg']:.1f} kg", **_bw_status_delta(latest))
    else:
        cols[3].metric("Bodyweight", "no data")

    sleep_status = ctx.get("sleep_score_status") or {}
    if sleep_status.get("value") is not None:
        cols[4].metric(
            "Sleep score (7d avg)",
            f"{sleep_status['value']:.0f}",
            sleep_status["label"],
            delta_color="off",
        )
    else:
        cols[4].metric("Sleep score (7d avg)", "no data")

    st.divider()
    st.markdown(report._section_alerts(ctx))

    st.divider()
    ws = ctx.get("weekly_summary") or {}
    if ws:
        st.subheader(f"This week ({ws['week_start']:%b %d} - {ws['week_end']:%b %d})")
        row1 = st.columns(4)
        row1[0].metric("Sessions logged", ws["n_sessions"])
        row1[1].metric(
            "Avg execution score",
            f"{ws['avg_execution_score']:.1f}/3"
            if ws["avg_execution_score"] is not None
            else "no data",
        )
        row1[2].metric("Sprint distance", f"{ws['total_sprint_distance_m']:.0f} m")
        row1[3].metric(
            "Subjective score",
            f"{ws['subjective_score']:.0f}/10"
            if ws["subjective_score"] is not None
            else "not logged yet",
        )
        row2 = st.columns(4)
        row2[0].metric(
            "High-intensity sprint, own",
            f"{ws['high_intensity_m_own']:.0f} m",
            help="Speed-session reps incl. run-in, from your own sessions.",
        )
        row2[1].metric(
            "High-intensity sprint, group",
            f"{ws['high_intensity_m_group']:.0f} m",
            help="Same, from coach-run group sessions (GRP-SS, or external = 1).",
        )
        row2[2].metric(
            "Bike",
            f"{ws['total_bike_distance_km']:.1f} km",
            f"{ws['total_bike_duration_min']:.0f} min",
            delta_color="off",
        )
        row2[3].metric(
            "Total volume lifted (working sets)", f"{ws['total_volume_kg']:.0f} kg"
        )
        if ws["volume_by_main_lift"]:
            st.caption(
                "By main lift: "
                + ", ".join(
                    f"{ex} {kg:.0f} kg" for ex, kg in ws["volume_by_main_lift"].items()
                )
            )

    weekly_review_df = ctx.get("weekly_review_df")
    if weekly_review_df is not None and not weekly_review_df.empty:
        st.divider()
        latest = weekly_review_df.iloc[-1]
        _metric("Latest weekly score", f"{latest['score']:.0f}/10")
        # Categorical (nominal) x-axis rather than temporal -- with only a
        # handful of logged weeks, a real date axis spaces bars by actual
        # elapsed time (days of near-empty axis between two logged weeks);
        # a categorical axis packs the bars evenly regardless of the gap.
        review = weekly_review_df.copy()
        review["week_label"] = review["week_start"].dt.strftime("%b %d")
        bar = (
            alt.Chart(review)
            .mark_bar()
            .encode(
                x=alt.X("week_label:N", sort=None, title=None),
                y=alt.Y(
                    "score:Q", scale=alt.Scale(domain=[0, 10]), title="score (0-10)"
                ),
            )
        )
        avg_line = (
            alt.Chart(review)
            .mark_line(point=True, color="darkorange")
            .encode(x=alt.X("week_label:N", sort=None), y="score_4wk_avg:Q")
        )
        st.altair_chart(bar + avg_line, width=800)


def _bw_status_delta(row) -> dict:
    """st.metric delta kwargs for a bodyweight_vs_goal row's range status."""
    status = row["status"]
    if status == "in range":
        return {"delta": "in target range", "delta_color": "green", "delta_arrow": "off"}
    return {
        "delta": f"{status} target range",
        "delta_color": "orange",
        "delta_arrow": "up" if status == "above" else "down",
    }


def _render_bodyweight(ctx: dict) -> None:
    bw_df = ctx.get("bodyweight_df")
    if bw_df is None or bw_df.empty:
        st.info("No bodyweight logged yet.")
        return
    low, high = config.BODYWEIGHT_TARGET_RANGE_KG
    latest = bw_df.iloc[-1]
    _metric("Latest bodyweight", f"{latest['bodyweight_kg']:.1f} kg")
    st.metric(
        f"{config.BODYWEIGHT_AVG_DAYS}-day average",
        f"{latest['avg_kg']:.1f} kg",
        **_bw_status_delta(latest),
    )
    st.caption(f"Target range: {low:.0f}-{high:.0f} kg, judged on the {config.BODYWEIGHT_AVG_DAYS}-day average.")

    # A zero-anchored y-axis (st.line_chart's default) flattens a few kg of
    # real fluctuation into a straight line -- zoom to the data and the
    # target band instead, padded by 1kg.
    y_min = min(bw_df["bodyweight_kg"].min(), low) - 1
    y_max = max(bw_df["bodyweight_kg"].max(), high) + 1
    y_scale = alt.Scale(domain=[y_min, y_max])
    band = (
        alt.Chart(pd.DataFrame({"low": [low], "high": [high]}))
        .mark_rect(color="#2a9d8f", opacity=0.15)
        .encode(y=alt.Y("low:Q", scale=y_scale), y2="high:Q")
    )
    line = (
        alt.Chart(bw_df)
        .mark_line(point=True)
        .encode(
            x=alt.X("date:T", title=None),
            y=alt.Y("bodyweight_kg:Q", scale=y_scale, title="kg"),
            tooltip=[
                alt.Tooltip("date:T", title="Date"),
                alt.Tooltip("bodyweight_kg:Q", title="Bodyweight (kg)", format=".1f"),
                alt.Tooltip("avg_kg:Q", title=f"{config.BODYWEIGHT_AVG_DAYS}-day avg (kg)", format=".1f"),
            ],
        )
    )
    st.altair_chart(band + line, width=800)


def _render_sleep(ctx: dict) -> None:
    sleep_df = ctx.get("sleep_df")
    if sleep_df is None or sleep_df.empty:
        st.info("No sleep logged yet.")
    else:
        latest = sleep_df.iloc[-1]
        _metric("Last logged night", f"{latest['sleep_h']:.1f} h")
        st.caption(
            f"Goal {config.SLEEP_GOAL_HOURS}h/night. Rolling "
            f"{config.SLEEP_DEBT_WINDOW_DAYS}-day debt threshold: "
            f"{config.SLEEP_DEBT_THRESHOLD_H}h."
        )
        st.bar_chart(sleep_df.set_index("date")["sleep_h"])
        st.line_chart(sleep_df.set_index("date")["rolling_debt_h"])

    st.divider()
    st.subheader("Garmin sleep score")
    recovery_df = ctx.get("recovery_df")
    score_df = (
        recovery_df.dropna(subset=["sleep_score_7d_avg"])
        if recovery_df is not None and not recovery_df.empty
        else None
    )
    if score_df is None or score_df.empty:
        st.info("No sleep score logged yet.")
        return

    status = ctx.get("sleep_score_status") or {}
    value = status.get("value")
    if value is None:
        st.info("No 7-day sleep-score average yet.")
        return
    _metric("7-day avg sleep score", f"{value:.0f}")
    caption = (
        f"Target {config.SLEEP_SCORE_TARGET}. Warning below "
        f"{config.SLEEP_SCORE_WARNING_BELOW}, excellent above "
        f"{config.SLEEP_SCORE_EXCELLENT_ABOVE}."
    )
    if status.get("level") == "warning":
        st.warning(f"{status['label']}. {caption}")
    elif status.get("level") == "excellent":
        st.success(f"{status['label']}. {caption}")
    else:
        st.caption(f"{status.get('label', 'on target')}. {caption}")

    _padded_line_chart(
        score_df,
        "date",
        "sleep_score_7d_avg",
        "sleep score",
        config.SLEEP_SCORE_CHART_PAD,
        config.SLEEP_SCORE_MIN,
        config.SLEEP_SCORE_MAX,
    )


def _render_recovery(ctx: dict) -> None:
    recovery_df = ctx.get("recovery_df")
    if recovery_df is None or recovery_df.empty:
        st.info("No RHR/HRV/sleep score logged yet.")
        return

    flag_status = ctx.get("recovery_flag_status") or {}
    if flag_status.get("available"):
        if flag_status["combined_flag"]:
            st.warning(
                f"{flag_status['flag_count']} recovery flags active as of "
                f"{flag_status['date'].date()}: {', '.join(flag_status['flagged_metrics'])} "
                f"-- {config.RECOVERY_FLAG_COMBINED_THRESHOLD}+ at once is treated as a real "
                "signal, not noise from one metric."
            )
        elif flag_status["flag_count"] == 1:
            st.caption(
                f"1 recovery flag active ({flag_status['flagged_metrics'][0]}) as of "
                f"{flag_status['date'].date()} -- below the "
                f"{config.RECOVERY_FLAG_COMBINED_THRESHOLD}-flag threshold, treated as noise."
            )
        each_vs_baseline = f"vs. a {config.RECOVERY_BASELINE_WINDOW_DAYS}-day baseline (illness/injury days excluded)."
        st.caption(
            f"Flags: RHR high, HRV low, sleep score low, each {config.RECOVERY_FLAG_SD_THRESHOLD:g} SD "
            + each_vs_baseline
        )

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
    sickness_band = _flagged_band_chart(ctx.get("sickness_ranges") or [])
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
        if sickness_band is not None:
            chart = sickness_band + chart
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
        _padded_line_chart(e1rm_df, "date", "e1rm", "e1RM (kg)", floor=0)
    if entry.get("latest_xbw") is not None:
        xbw_df = entry["xbw_df"]
        delta = None
        if len(xbw_df) > 1:
            delta = f"{xbw_df['xbw'].iloc[-1] - xbw_df['xbw'].iloc[-2]:+.2f}x"
        _metric("Latest xBW", f"{entry['latest_xbw']:.2f}x bodyweight", delta)
        _padded_line_chart(xbw_df, "date", "xbw", "e1RM / bodyweight", floor=0)
    if not entry["volume_df"].empty:
        st.caption("Weekly working sets volume (kg x reps)")
        st.bar_chart(entry["volume_df"].set_index("date")["volume"])


def _render_jumps(ctx: dict) -> None:
    sections = {entry["exercise"]: entry for entry in ctx.get("jump_sections", [])}
    if not sections:
        st.info("No jumps logged yet.")
        return
    st.dataframe(ctx["jump_board"], hide_index=True)
    exercise = st.selectbox("Exercise", sorted(sections))
    _padded_line_chart(
        sections[exercise]["trend_df"], "date", "jump_m", "distance/height (m)", floor=0
    )


def _render_sprint_distance_estimates(ctx: dict) -> None:
    """
    Mechanical (not statistical) sprint-time estimates for distances beyond
    what's actually been tested -- see metrics.sprint_distance_estimates.
    """
    result = ctx.get("sprint_distance_estimates") or {}
    with st.expander("Estimated sprint times (mechanical model, not a trend fit)"):
        if not result.get("available"):
            st.info(
                result.get("note") or "Sprint distance estimates aren't available yet."
            )
            return
        st.caption(
            f"Calibrated from your best 30m standing start ({result['standing_30m_s']:.2f}s) "
            f"and flying 30m ({result['flying_30m_s']:.2f}s), both timed by "
            f"{result['timing_method']} -- fitted v(t) = v_max*(1-e^-t/tau): "
            f"v_max={result['v_max_mps']:.2f} m/s ({result['v_max_mps'] * 3.6:.2f} km/h), tau={result['tau_s']:.2f}s."
        )
        fig = ctx.get("sprint_distance_estimate_fig")
        if fig:
            st.plotly_chart(
                fig,
                use_container_width=True,
                theme=None,
                key="sprint_distance_estimate",
            )
        rows = [
            {
                "distance (m)": e["distance_m"],
                "estimated time (s)": round(e["time_s"], 2),
                "basis": e["basis"],
            }
            for e in result["estimates"]
        ]
        st.dataframe(rows, hide_index=True)
        st.caption(
            '"measured" = your actual logged time. "interpolated" = read off the fitted '
            'curve between your two tests. "extrapolated" (80m/100m) assumes a small '
            f"{config.SPRINT_ESTIMATE_TOPSPEED_DECAY_PCT:.0%} top-speed decay past 60m, since "
            "the model has no fatigue term of its own -- treat those two as rougher than the rest."
        )


def _render_sprint(ctx: dict) -> None:
    _render_sprint_distance_estimates(ctx)
    st.subheader("PR board")
    st.dataframe(ctx.get("sprint_pr_board"), hide_index=True)
    if ctx.get("sprint_volume_fig"):
        st.plotly_chart(ctx["sprint_volume_fig"], use_container_width=True, theme=None)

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

    for key, fig in ctx.get("sprint_pr_figs", {}).items():
        if fig:
            st.plotly_chart(
                fig, use_container_width=True, theme=None, key=f"sprint_pr_{key}"
            )


def _render_shin_load(ctx: dict) -> None:
    for key, fig in (
        ("shin", ctx.get("shin_fig")),
        ("readiness", ctx.get("readiness_fig")),
        ("training_load", ctx.get("training_load_fig")),
        ("execution_score", ctx.get("execution_score_fig")),
    ):
        if fig:
            st.plotly_chart(fig, use_container_width=True, theme=None, key=key)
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
            st.plotly_chart(
                fig, use_container_width=True, theme=None, key=f"kpi_{test}"
            )


def render() -> None:
    st.sidebar.title("Training log")
    offline = st.sidebar.checkbox("Offline (local cache only)", value=False)
    if st.sidebar.button("Refresh from Sheets now"):
        _load_tables.clear()
        _build_context.clear()
    st.sidebar.caption(
        "Sheet data is cached for 24h to avoid hammering Google Sheets on every "
        "page load, and computed metrics/charts for 1h so navigating the "
        "dashboard doesn't recompute them -- use the button above to force an "
        "immediate refresh of both."
    )

    tables = _load_tables(offline)
    ctx = _build_context(tables)

    st.title("Erlend's training log")
    st.caption(f"Status {ctx['generated_at']:%Y-%m-%d %H:%M}")

    tabs = st.tabs(
        [
            "This week",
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
        _render_this_week(ctx)
    with tabs[1]:
        _render_overview(ctx)
    with tabs[2]:
        _render_bodyweight(ctx)
    with tabs[3]:
        _render_sleep(ctx)
    with tabs[4]:
        _render_recovery(ctx)
    with tabs[5]:
        _render_strength(ctx)
    with tabs[6]:
        _render_jumps(ctx)
    with tabs[7]:
        _render_sprint(ctx)
    with tabs[8]:
        _render_shin_load(ctx)
    with tabs[9]:
        _render_kpi(ctx)


render()
