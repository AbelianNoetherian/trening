import json

import pandas as pd
import pytest
import requests

import analysis
import block_plan
import config
import data
import demo
import journal
import metrics
import planner
import program
import schema


def session(date="2026-11-30", kind="GYM-H", **kwargs):
    return {"session_id": f"{date}_{kind}", "date": date, "session_type": kind, **kwargs}


def test_offline_empty_demo_and_as_of_context():
    empty = analysis.build_context(data.empty_tables(), "2026-11-30")
    assert empty["weekly_summary"]["n_sessions"] == 0
    assert empty["readiness_flagged_today"] is None
    tables = demo.demo_tables("2026-11-30")
    ctx = analysis.build_context(tables, "2026-11-29")
    assert ctx["sessions_df"]["date"].max() <= pd.Timestamp("2026-11-29")
    assert ctx["weekly_summary"]["n_sessions"] > 0
    assert ctx["readiness_flagged_today"] is False
    assert analysis.with_charts(ctx, "Sprint")["sprint_volume_fig"] is not None
    assert analysis.with_charts(ctx, "Shin & load")["training_load_fig"] is not None


def test_stale_readiness_is_unknown_and_rest_days_extend_load():
    tables = demo.demo_tables("2026-11-30")
    tables["daily_log"] = tables["daily_log"].iloc[:-1]
    ctx = analysis.build_context(tables, "2026-11-30")
    assert ctx["readiness_flagged_today"] is None
    assert ctx["shin_traffic_light"]["color"] == "unknown"
    load = metrics.training_load_daily(pd.DataFrame({
        "date": pd.to_datetime(["2026-11-23"]), "session_rpe": [5], "duration_min": [60]
    }), through="2026-11-30")
    assert len(load) == 8 and load.iloc[-1] == 0


def test_duplicate_session_prefers_completed_parent_and_does_not_inflate():
    tables = demo.demo_tables("2026-11-30")
    existing = tables["sessions"].iloc[-1].copy()
    stub = existing.copy()
    stub["notes"] = "AUTO-STUB - fill in duration/RPE/block"
    stub["duration_min"] = None
    tables["sessions"] = pd.concat([tables["sessions"], stub.to_frame().T], ignore_index=True)
    ctx = analysis.build_context(tables, "2026-11-30")
    assert any("sessions rows share session_id" in issue for issue in ctx["data_issues"])
    selected = ctx["sessions_df"].loc[ctx["sessions_df"]["session_id"] == existing["session_id"]]
    assert len(selected) == 1 and selected.iloc[0]["duration_min"] == existing["duration_min"]


def test_bad_live_csv_does_not_overwrite_cache(monkeypatch, tmp_path):
    path = tmp_path / "sessions.csv"
    text = "session_id,date,session_type\n2026-11-30_GYM-H,2026-11-30,GYM-H\n"
    path.write_text(text)
    monkeypatch.setitem(config.LOCAL_CACHE, "sessions", path)

    class Response:
        text = "<html>Not a CSV</html>"

        def raise_for_status(self):
            pass

    monkeypatch.setattr(requests, "get", lambda *args, **kwargs: Response())
    with pytest.warns(UserWarning):
        frame = data.load_table("sessions")
    assert path.read_text() == text
    assert frame.attrs["source"] == "cache fallback"
    assert frame["session_type"].iloc[0] == "GYM-H"


def test_data_validation_reports_bad_values_and_orphans():
    tables = data.empty_tables()
    tables["sessions"] = data._clean("sessions", pd.DataFrame([
        session(session_rpe="99", date="2026-11-30", duration_min="oops")
    ]))
    tables["sprint_reps"] = data._clean("sprint_reps", pd.DataFrame([
        {"session_id": "missing", "rep_no": 1, "exercise": "fly", "time_s": -1}
    ]))
    issues = "\n".join(data.validate_enums(tables))
    assert "Out-of-range sessions.session_rpe" in issues
    assert "Non-numeric sessions.duration_min" in issues
    assert "Out-of-range sprint_reps.time_s" in issues
    assert "no parent session" in issues
    assert pd.isna(tables["sessions"]["session_rpe"].iloc[0])


def test_fatigue_and_intensity_keep_timing_methods_and_distances_separate():
    reps = pd.DataFrame({
        "session_id": ["s"] * 4, "exercise": ["fly"] * 4, "distance_m": [20, 20, 30, 30],
        "timing_method": ["hand", "hand", "video240", "video240"],
        "time_s": [2, 2.2, 3, 3.1], "rep_no": [1, 2, 3, 4], "intensity_pct": [90, 95, 90, 95],
        "date": pd.to_datetime(["2026-11-30"] * 4),
    })
    fatigue = metrics.session_fatigue_dropoff(reps)
    assert len(fatigue) == 2 and fatigue.loc[fatigue["distance_m"] == 20, "exceeded_threshold"].iloc[0]
    empty = metrics.session_fatigue_dropoff(reps.iloc[:1])
    assert empty.empty and "exceeded_threshold" in empty.columns
    mixed = pd.concat([reps.iloc[:2], reps.iloc[:2].assign(timing_method="video240")])
    assert "mixed-method" in metrics.predict_time_via_intensity(mixed, "fly", 20, min_points=2)["note"]


def test_weekly_adherence_counts_gaps_and_sunday_is_in_progress():
    sessions = pd.DataFrame({
        "date": pd.to_datetime(["2026-11-02", "2026-11-16"]),
        "session_type": ["GYM-H", "GYM-H"],
    })
    result = metrics.weekly_adherence(sessions, today=pd.Timestamp("2026-11-22"))
    assert len(result) == 3 and result.iloc[1]["sessions_logged"] == 0
    assert not result.iloc[-1]["week_complete"]


def test_journal_overlay_atomicity_backup_restore_and_delete(tmp_path):
    path = tmp_path / "journal.sqlite3"
    base = data.empty_tables()
    original = session(duration_min=40, notes="Sheet")
    base["sessions"] = data._clean("sessions", pd.DataFrame([original]))
    with pytest.raises(ValueError, match="already exists"):
        journal.save_batch({"sessions": [session(duration_min=50)]}, source=base, path=path)
    assert journal.read_tables(path)["sessions"].empty
    journal.save_batch({"sessions": [session(duration_min=50)]}, source=base, path=path, replace=True)
    journal.save_batch({"strength_sets": [{
        "session_id": original["session_id"], "exercise": "back_squat", "set_no": 1,
        "load_kg": 100, "reps": 5, "rpe": 8,
    }]}, source=base, path=path)
    merged = journal.overlay(base, journal.read_tables(path))
    assert merged["sessions"].iloc[0]["duration_min"] == 50
    payload = json.loads(journal.backup(path))
    restored = tmp_path / "restored.sqlite3"
    journal.restore(payload, restored)
    assert len(journal.read_tables(restored)["strength_sets"]) == 1
    key = journal.record_key("sessions", original)
    journal.delete_record("sessions", key, path=restored)
    assert journal.read_tables(restored)["strength_sets"].empty
    assert journal.overlay(base, journal.read_tables(restored))["sessions"].iloc[0]["notes"] == "Sheet"


def test_journal_rejects_bad_batch_without_partial_save(tmp_path):
    path = tmp_path / "journal.sqlite3"
    with pytest.raises(ValueError):
        journal.save_batch({
            "sessions": [session()],
            "strength_sets": [{"session_id": "missing", "exercise": "back_squat", "set_no": 1}],
        }, path=path)
    assert journal.read_tables(path)["sessions"].empty
    with pytest.raises(ValueError):
        journal.restore({"version": 1, "tables": {"sessions": [session(session_rpe=11)]}}, path)
    assert journal.read_tables(path)["sessions"].empty


def test_json_block_validation_and_calendar_escaping(tmp_path):
    block = {
        "key": "E", "n_weeks": 1,
        "layout": {"slot_names": {"S1": "Sprint, easy; café"}, "weekday_slots": {"0": "S1"}},
        "weeks": {"1": {"theme": "Example", "S1": {
            "session_types": ["ACC-1"], "items": [["Squat", {
                "exercise": "back_squat", "pct": .75, "sets_reps": "3x3"
            }]],
        }}},
    }
    (tmp_path / "e.json").write_text(json.dumps(block))
    registry = program.registry(directory=tmp_path)
    assert registry["E"][0].weeks[1]["S1"]["items"][0][1].pct == .75
    sessions = data.empty_tables()["sessions"]
    start = block_plan._block_anchors(sessions, registry)[-1][1]
    plan = planner.schedule(sessions, registry, start, 7)
    assert plan[0]["block"] == "E"
    calendar = planner.calendar(plan)
    assert "SUMMARY:Sprint\\, easy\\; café" in calendar
    assert f"DTSTART;VALUE=DATE:{start:%Y%m%d}" in calendar
    assert all(len(line.encode()) <= 75 for line in calendar.split("\r\n"))
    block["weeks"]["1"]["S1"]["session_types"] = ["TYPO"]
    with pytest.raises(ValueError, match="unknown session type"):
        program.block_from_dict(block)


def test_all_registered_tables_have_contracts():
    assert set(config.SHEET_URLS) == set(schema.COLUMNS)
