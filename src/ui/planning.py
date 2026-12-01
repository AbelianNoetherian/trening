"""Plan browsing, schedule adjustments and downloads."""

import pandas as pd
import streamlit as st

import block_plan
import journal
import planner
import program
from ui.analytics import _render_this_week


def render(tables: dict, ctx: dict, settings: dict, build_context, *, writable: bool) -> None:
    selected = st.date_input("Plan date", value=ctx["as_of"].date())
    date = pd.Timestamp(selected)
    preview = build_context(tables, str(min(date, ctx["as_of"]).date()), settings)
    plan = block_plan.resolve_todays_plan(
        preview["sessions_df"], preview["block_registry"], date,
        preview["e1rm_by_exercise"], program.slot_overrides(settings),
    )
    st.caption(
        "Browse past or future sessions. Historical loads use only sets logged by the selected date; "
        "future loads use your current estimates. Rest days and repeats are respected."
    )
    monday = date - pd.Timedelta(days=date.weekday())
    weeks = st.selectbox("Export horizon", [1, 2, 4, 8], format_func=lambda n: f"{n} week(s)")
    entries = planner.schedule(
        preview["sessions_df"], preview["block_registry"], monday, weeks * 7,
        e1rm=preview["e1rm_by_exercise"], overrides=program.slot_overrides(settings),
    )
    columns = st.columns(2)
    columns[0].download_button("Download plan", planner.markdown(entries), "training-plan.md", "text/markdown")
    columns[1].download_button("Add to calendar (.ics)", planner.calendar(entries), "training-plan.ics", "text/calendar")
    st.caption("Calendar files are snapshots, not a live subscription. Re-import carefully after schedule changes.")
    with st.container(border=True):
        _render_this_week({**preview, "today_plan": plan})

    with st.expander("Adjust schedule"):
        st.caption("Local adjustments persist across restarts and affect the app and exports, never your logged dates.")
        if not plan["in_block"]:
            st.info("Choose a date inside a registered block to adjust its schedule.")
            return
        with st.form("repeat_week"):
            reason = st.text_input("Reason for repeating this week")
            repeat = st.form_submit_button("Repeat this plan week next week", disabled=not writable)
        if repeat:
            if not reason.strip():
                st.error("Enter a reason so the schedule change is understandable later.")
            else:
                repeats = {key: list(value) for key, value in settings.get("repeats", {}).items()}
                repeats.setdefault(plan["block_key"], []).append({"date": str(selected), "reason": reason.strip()})
                proposed = {**settings, "repeats": repeats}
                try:
                    program.registry(proposed)
                    journal.save_setting("repeats", repeats)
                except (ValueError, OSError) as exc:
                    st.error(str(exc))
                else:
                    st.rerun()

        with st.form("move_session"):
            destination = st.date_input(
                "Swap selected day's session with",
                value=(monday + pd.Timedelta(days=(date.weekday() + 1) % 7)).date(),
                min_value=monday.date(), max_value=(monday + pd.Timedelta(days=6)).date(),
            )
            move_reason = st.text_input("Reason for swapping days")
            move = st.form_submit_button("Swap days", disabled=not writable)
        if move:
            if destination == selected or not move_reason.strip():
                st.error("Choose a different day and enter a reason.")
            else:
                other = block_plan.resolve_todays_plan(
                    preview["sessions_df"], preview["block_registry"], pd.Timestamp(destination),
                    slot_overrides=program.slot_overrides(settings),
                )
                overrides = dict(settings.get("slot_overrides", {}))
                overrides[str(selected)] = {"slot": other.get("slot"), "reason": move_reason.strip()}
                overrides[str(destination)] = {"slot": plan.get("slot"), "reason": move_reason.strip()}
                journal.save_setting("slot_overrides", overrides)
                st.rerun()

        for key, entries in settings.get("repeats", {}).items():
            for index, entry in enumerate(entries):
                st.write(f"Block {key}: repeat week containing {entry['date']} - {entry['reason']}")
                if st.button("Remove repeat", key=f"remove_repeat_{key}_{index}", disabled=not writable):
                    remaining = {k: list(v) for k, v in settings["repeats"].items()}
                    remaining[key].pop(index)
                    journal.save_setting("repeats", remaining)
                    st.rerun()
        if settings.get("slot_overrides"):
            st.dataframe(settings["slot_overrides"])
            if st.button("Clear local day swaps", disabled=not writable):
                journal.save_setting("slot_overrides", {})
                st.rerun()
