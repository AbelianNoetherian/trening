"""At-a-glance home and next-session guidance."""

import pandas as pd
import streamlit as st

import planner
import program
from ui.analytics import _render_this_week


def render(ctx: dict, settings: dict) -> None:
    today = ctx["as_of"]
    week = ctx["weekly_summary"]
    plan = ctx["today_plan"]
    cols = st.columns(4)
    cols[0].metric("Current block", plan.get("block_key", "Not planned"))
    cols[1].metric("Plan week", f"{plan['week']} / {plan['n_weeks']}" if plan["in_block"] else "--")
    cols[2].metric("Sessions this week", week["n_sessions"])
    cols[3].metric("Sprint distance", f"{week['total_sprint_distance_m']:,.0f} m")

    st.subheader("Your next step")
    daily = ctx["tables"]["daily_log"]
    if not daily["date"].eq(today).any():
        st.info("Today's check-in is missing. Open Journal > Daily check-in to record it.")
    missing_load = ctx["sessions_df"].loc[
        (ctx["sessions_df"]["date"] >= today - pd.Timedelta(days=7))
        & ctx["sessions_df"][["duration_min", "session_rpe"]].isna().any(axis=1)
    ]
    if not missing_load.empty:
        st.warning(
            f"{len(missing_load)} recent session(s) are missing duration or RPE. "
            "Training load is understated until those fields are filled in."
        )
    if ctx["data_issues"]:
        st.warning(f"{len(ctx['data_issues'])} data check(s) need attention. Open Data & tools for details.")

    start = today - pd.Timedelta(days=today.weekday())
    days = planner.schedule(
        ctx["sessions_df"], ctx["block_registry"], start,
        e1rm=ctx["e1rm_by_exercise"], overrides=program.slot_overrides(settings),
    )
    with st.expander("Week at a glance", expanded=True):
        rows = []
        for entry in days:
            rows.append({
                "Day": entry["date"].strftime("%a %d %b"),
                "Planned": entry["label"],
                "Logged": ", ".join(entry["logged"]) or "--",
                "Focus": " / ".join(label for label, on in (("Deload", entry["deload"]), ("Test", entry["test"])) if on),
            })
        st.dataframe(rows, hide_index=True, width="stretch")
        st.caption("Logged session types are shown, not an automatic completion verdict: some slots offer alternatives.")

    with st.container(border=True):
        _render_this_week(ctx)
    st.caption("Training and recovery indicators summarize your log; they are not medical advice or clearance to train.")
