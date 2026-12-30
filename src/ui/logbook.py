"""Local journal entry and history views."""

import pandas as pd
import streamlit as st

import config
import data
import journal


def _number(label, low=0.0, high=10000.0, step=1.0, *, help=None):
    return st.number_input(label, min_value=low, max_value=high, value=None, step=step, help=help)


def _save(batch, tables, writable, replace):
    if not writable:
        st.error("Demo mode is read-only. Choose Local journal or a Sheet source to save.")
        return
    try:
        count = journal.save_batch(batch, source=tables, replace=replace)
    except (ValueError, OSError) as exc:
        st.error(str(exc))
    else:
        st.success(f"Saved {count} local record(s). They are not written to Google Sheets.")
        st.rerun()


def _session_form(tables, ctx, writable):
    plan = ctx["today_plan"]
    slots = plan.get("week_plan", {})
    planned = slots.get(plan.get("slot"), {}).get("session_types", [])
    session_types = sorted(config.SESSION_TYPES)
    with st.form("session_entry", clear_on_submit=False):
        date = st.date_input("Session date", value=ctx["as_of"].date())
        kind = st.selectbox("Session type", session_types, index=session_types.index(planned[0]) if planned and planned[0] in session_types else 0)
        block_values = [""] + list(ctx["block_registry"]) + ["INTRO", "OTHER"]
        block_values = list(dict.fromkeys(block_values))
        default_block = plan.get("block_key", "")
        block = st.selectbox("Block", block_values, index=block_values.index(default_block) if default_block in block_values else 0)
        columns = st.columns(3)
        with columns[0]:
            surface = st.selectbox("Surface", ["", "track", "grass", "hill", "indoor", "gym", "bike", "road", "asphalt", "other"])
            duration = _number("Duration (min)", high=1440.0)
        with columns[1]:
            footwear = st.selectbox("Footwear", ["", "trainers", "Streakfly 2", "dragonfly2", "training_spike", "sprint_spike", "barefoot", "none"])
            rpe = _number("Session RPE", low=1.0, high=10.0)
        with columns[2]:
            execution = _number("Execution score (0-3)", high=3.0)
            external = st.checkbox("Coach-run group session")
        notes = st.text_area("Session notes")
        replaced = st.checkbox("Replace an existing entry with the same date and type")
        submitted = st.form_submit_button("Save session", type="primary", disabled=not writable)
    if submitted:
        sid = f"{date}_{kind}"
        _save({"sessions": [{
            "session_id": sid, "date": str(date), "session_type": kind, "block": block,
            "surface": surface, "footwear": footwear, "duration_min": duration, "session_rpe": rpe,
            "execution_score": execution, "external": int(external or kind in config.GROUP_SESSION_TYPES),
            "notes": notes,
        }]}, tables, writable, replaced)


def _details_form(tables, writable):
    sessions = data.canonical_tables(tables)["sessions"].sort_values("date", ascending=False)
    if sessions.empty:
        st.info("Save a parent session first.")
        return
    ids = sessions["session_id"].tolist()
    kind = st.radio("Details", ["Strength sets", "Sprint / jump reps", "Bike"], horizontal=True)
    with st.form("workout_details"):
        sid = st.selectbox("Parent session", ids)
        if kind == "Strength sets":
            st.caption("Enter one set per row. Exercise codes should match your exercise lookup.")
            blank = pd.DataFrame([{"exercise": "", "set_no": 1, "load_kg": None, "reps": None, "rpe": None}])
            edited = st.data_editor(blank, num_rows="dynamic", hide_index=True, key="sets_editor")
            name = "strength_sets"
        elif kind == "Sprint / jump reps":
            st.caption("Enter one attempt per row; jumps use jump_m, timed sprints use distance_m and time_s.")
            blank = pd.DataFrame([{
                "exercise": "", "rep_no": 1, "distance_m": None, "run_in_m": None, "time_s": None,
                "timing_method": "video240", "start_type": "", "intensity_pct": None, "jump_m": None,
            }])
            edited = st.data_editor(blank, num_rows="dynamic", hide_index=True, key="reps_editor")
            name = "sprint_reps"
        else:
            duration = _number("Bike duration (min)", high=1440.0)
            distance = _number("Distance (km)", high=1000.0, step=0.1)
            power = _number("Average power (W)", high=2000.0)
            hr = _number("Average heart rate", high=300.0)
            rpe = _number("Bike RPE", low=1.0, high=10.0)
            edited = pd.DataFrame([{"duration_min": duration, "distance_km": distance, "avg_power_w": power, "avg_hr": hr, "rpe": rpe}])
            name = "bike_sessions"
        replaced = st.checkbox("Replace existing matching entries")
        submitted = st.form_submit_button("Save details", type="primary", disabled=not writable)
    if submitted:
        rows = edited.where(pd.notna(edited), None).to_dict("records")
        for row in rows:
            row["session_id"] = sid
        _save({name: rows}, tables, writable, replaced)


def _daily_form(tables, ctx, writable):
    with st.form("daily_entry"):
        date = st.date_input("Date", value=ctx["as_of"].date())
        cols = st.columns(3)
        with cols[0]:
            shin = _number("Shin score (0-3)", high=3.0)
            slj = _number("Standing long jump (m)", high=5.0, step=0.01)
            weight = _number("Bodyweight (kg)", high=300.0, step=0.1)
        with cols[1]:
            sleep = _number("Sleep (h)", high=24.0, step=0.1)
            score = _number("Sleep score", high=100.0)
            health = st.selectbox("Health status", config.HEALTH_STATUS_VALUES)
        with cols[2]:
            rhr = _number("Resting heart rate (bpm)", high=300.0)
            hrv = _number("HRV (ms)", high=1000.0)
        with st.expander("Other niggles (0-3)"):
            niggles = {col: _number(label, high=3.0) for col, label in config.NIGGLE_SCORE_COLUMNS.items() if col != "shin_score"}
        notes = st.text_area("Notes")
        replace = st.checkbox("Replace an existing daily check-in")
        submitted = st.form_submit_button("Save check-in", type="primary", disabled=not writable)
    if submitted:
        _save({"daily_log": [{
            "date": str(date), "shin_score": shin, "slj_best_m": slj, "bodyweight_kg": weight,
            "sleep_h": sleep, "sleep_score": score, "health_status": health, "rhr": rhr,
            "hrv": hrv, "notes": notes, **niggles,
        }]}, tables, writable, replace)


def _review_form(tables, ctx, writable):
    monday = ctx["as_of"] - pd.Timedelta(days=ctx["as_of"].weekday())
    with st.form("review_entry"):
        date = st.date_input("Week start (Monday)", value=monday.date())
        score = _number("Score (1-10)", low=1.0, high=10.0)
        notes = st.text_area("Review notes")
        replace = st.checkbox("Replace an existing review")
        submitted = st.form_submit_button("Save review", disabled=not writable)
    if submitted:
        if score is None:
            st.error("Enter a weekly score.")
        else:
            _save({"weekly_review": [{"week_start": str(date), "score": score, "notes": notes}]}, tables, writable, replace)


def _kpi_form(tables, ctx, writable):
    with st.form("kpi_entry"):
        date = st.date_input("Test date", value=ctx["as_of"].date())
        test = st.selectbox("Test", sorted(config.KPI_TESTS))
        value = _number("Value (seconds, metres or kg as appropriate)", step=0.01)
        method = st.selectbox("Timing method", [""] + sorted(config.TIMING_METHODS))
        attempt = st.number_input("Attempt", min_value=1, max_value=100, value=1)
        notes = st.text_area("Notes")
        replace = st.checkbox("Replace an existing attempt")
        submitted = st.form_submit_button("Save test", disabled=not writable)
    if submitted:
        if value is None:
            st.error("Enter a test value.")
        else:
            _save({"kpi_tests": [{"date": str(date), "test": test, "value": value,
                                   "timing_method": method, "attempt_no": attempt, "notes": notes}]},
                  tables, writable, replace)


def render(tables, ctx, *, writable):
    section = st.radio(
        "Journal", ["History", "Session", "Workout details", "Daily check-in", "Weekly review", "KPI test"],
        horizontal=True,
    )
    st.caption("Local entries live on this server and overlay Sheet rows with the same key. They do not sync to Google Sheets.")
    if section == "Session":
        _session_form(tables, ctx, writable)
    elif section == "Workout details":
        _details_form(tables, writable)
    elif section == "Daily check-in":
        _daily_form(tables, ctx, writable)
    elif section == "Weekly review":
        _review_form(tables, ctx, writable)
    elif section == "KPI test":
        _kpi_form(tables, ctx, writable)
    else:
        sessions = data.canonical_tables(tables)["sessions"].sort_values("date", ascending=False)
        query = st.text_input("Search sessions", placeholder="Type, block, surface, notes...")
        if query:
            mask = sessions.astype(str).apply(lambda col: col.str.contains(query, case=False, regex=False)).any(axis=1)
            sessions = sessions[mask]
        types = st.multiselect("Session types", sorted(sessions["session_type"].dropna().unique()))
        if types:
            sessions = sessions[sessions["session_type"].isin(types)]
        st.dataframe(sessions, hide_index=True, width="stretch")
        if not sessions.empty:
            sid = st.selectbox("Inspect a session", sessions["session_id"].tolist())
            for name in ("sprint_reps", "strength_sets", "bike_sessions"):
                details = data.canonical_tables(tables)[name]
                details = details[details["session_id"] == sid]
                if not details.empty:
                    st.caption(name.replace("_", " ").title())
                    st.dataframe(details, hide_index=True, width="stretch")
        st.download_button("Download session history CSV", sessions.to_csv(index=False), "sessions.csv", "text/csv")
