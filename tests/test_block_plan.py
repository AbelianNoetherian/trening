"""
Block plan engine + data tests (training_plan_update_blocks_C_D.md Section 9,
item 11). Run from the repo root: python -m pytest tests
"""

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import plan_snapshot as ps  # noqa: E402  (also puts src/ on sys.path)

import block_a_data  # noqa: E402
import block_b_data  # noqa: E402
import block_c_data  # noqa: E402
import block_d_data  # noqa: E402
import block_plan  # noqa: E402
import config  # noqa: E402
import data  # noqa: E402
import metrics  # noqa: E402
import plotting  # noqa: E402


def registry(b_repeats=None, c_repeats=None, d_repeats=None) -> dict:
    return {
        "A": (block_a_data.BLOCK_A, "2026-07-27", ps.REPEATS["A"]),
        "B": (block_b_data.BLOCK_B, None, ps.REPEATS["B"] + (b_repeats or [])),
        "C": (block_c_data.BLOCK_C, None, c_repeats),
        "D": (block_d_data.BLOCK_D, None, d_repeats),
    }


def plan(date, reg=None, e1rm=None, **kwargs) -> dict:
    return block_plan.resolve_todays_plan(
        ps.SESSIONS,
        reg or registry(),
        pd.Timestamp(date),
        e1rm_by_exercise=ps.E1RM if e1rm is None else e1rm,
        **kwargs,
    )


def all_text(p: dict) -> str:
    parts = []
    for session in p["week_plan"].values():
        parts += [detail for _, detail in session["items"]]
        for _, items in session["fallback"]:
            parts += [detail for _, detail in items]
    return " ".join(parts)


# --- Block A/B history ----------------------------------------------------------


def test_block_ab_rendering_unchanged_before_9_nov():
    expected = json.loads(ps.SNAPSHOT_PATH.read_text(encoding="utf-8"))
    for date, rendered in expected.items():
        assert ps.render(date, registry=registry()) == rendered, date


# --- Block B weeks 6-7 on the Gneist layout -----------------------------------


def test_block_b_wk6_uses_gneist_map():
    monday = plan("2026-11-09")
    assert (monday["block_key"], monday["week"], monday["slot"]) == ("B", 6, "S5")
    assert list(monday["week_plan"]) == ["S5", "S2", "S1", "S4", "S3"]
    assert monday["week_plan"]["S5"]["session_types"] == ["GYM-U"]

    thursday = plan("2026-11-12")
    s1 = thursday["week_plan"]["S1"]
    assert thursday["slot"] == "S1" and s1["external"]
    assert s1["session_types"] == ["GRP-SS"]
    labels = [label for label, _ in s1["fallback"]]
    assert labels[0].startswith("Fallback A") and labels[1].startswith("Fallback B")
    fallback_a = " ".join(detail for _, detail in s1["fallback"][0][1])
    assert "MV-1: 6x flying 15-20 m" in fallback_a and "MV-2: 3-4x60 m" in fallback_a

    friday = plan("2026-11-13")
    assert friday["slot"] is None and "flush ride" in friday["rest_day_note"]

    assert plan("2026-11-15")["slot"] == "S3"


def test_block_b_wk6_7_drop_box_squat_and_keep_loads():
    wk6, wk7 = plan("2026-11-09"), plan("2026-11-16")
    for p in (wk6, wk7):
        assert "box squat" not in all_text(p).lower()
        assert "PAP primer" not in all_text(p)
    sunday6 = dict(wk6["week_plan"]["S3"]["items"])
    assert sunday6["Main lift -- trap bar deadlift"].startswith("3x3 @ 150 kg (85%")
    assert "Thursday is the sprint day" in sunday6["Posterior chain -- RDL"]
    sunday7 = dict(wk7["week_plan"]["S3"]["items"])
    assert sunday7["Main lift -- back squat"].startswith("3x2 @ 132.5 kg (89%")
    assert sunday7["Posterior chain -- RDL"].startswith("RDL 2x5")
    assert "Optional 2nd accessory (time permitting)" not in sunday7
    assert dict(wk6["week_plan"]["S5"]["items"])["Nordics (main dose)"].startswith(
        "Nordic eccentric 3x5"
    )
    assert dict(wk7["week_plan"]["S5"]["items"])["Nordics (main dose)"].startswith(
        "Nordic eccentric 2x4"
    )


def test_block_b_wk5_still_old_map():
    sunday = plan("2026-11-08")
    assert (sunday["week"], sunday["slot"]) == (5, None)
    assert list(sunday["week_plan"]) == ["S1", "S2", "S3", "S4", "S5"]


# --- Blocks C and D: calendar, repeats, flags -----------------------------------


def test_cd_week_numbers_follow_repeat_config():
    assert (plan("2026-11-23")["block_key"], plan("2026-11-23")["week"]) == ("C", 1)
    assert plan("2026-11-22")["block_key"] == "B"
    assert (plan("2027-01-11")["block_key"], plan("2027-01-11")["week"]) == ("D", 1)
    assert (plan("2027-02-28")["block_key"], plan("2027-02-28")["week"]) == ("D", 7)
    assert not plan("2027-03-01")["in_block"]

    extra_b = registry(b_repeats=[{"date": "2026-11-17", "reason": "B again"}])
    assert (plan("2026-11-23", extra_b)["block_key"], plan("2026-11-23", extra_b)["week"]) == ("B", 7)
    assert plan("2026-11-30", extra_b)["week"] == 1

    extra_c = registry(c_repeats=[{"date": "2026-12-22", "reason": "Christmas"}])
    assert plan("2026-12-28", extra_c)["week"] == 5
    assert plan("2027-01-11", extra_c)["block_key"] == "C"
    assert (plan("2027-01-18", extra_c)["block_key"], plan("2027-01-18", extra_c)["week"]) == ("D", 1)


@pytest.mark.parametrize(
    "date,block,week,deload,test",
    [
        ("2026-11-23", "C", 1, True, True),
        ("2026-11-30", "C", 2, False, False),
        ("2026-12-21", "C", 5, True, False),
        ("2027-01-11", "D", 1, True, True),
        ("2027-02-08", "D", 5, True, True),
        ("2027-02-15", "D", 6, False, False),
    ],
)
def test_deload_and_test_flags(date, block, week, deload, test):
    p = plan(date)
    assert (p["block_key"], p["week"], p["is_deload"], p["is_test"]) == (block, week, deload, test)


def test_int_deload_week_is_converted_to_a_set():
    b = block_plan.BlockPlan(key="X", n_weeks=1, weeks={}, layout=block_plan.Layout({}), deload_weeks=4)
    assert b.deload_weeks == frozenset({4}) and b.is_deload(4) and not b.is_test(4)


# --- Fallback / external rendering ----------------------------------------------


def test_fallback_and_external_render_for_every_cd_week():
    for block in (block_c_data.BLOCK_C, block_d_data.BLOCK_D):
        for week in range(1, 8):
            p = block_plan._plan_for_week(block, week, pd.Timestamp("2027-01-14"), ps.E1RM)
            for slot, session in p["week_plan"].items():
                assert session["external"] == (slot == "S1"), (block.key, week, slot)
                for _, detail in session["items"]:
                    assert isinstance(detail, str) and detail, (block.key, week, slot)
                for _, items in session["fallback"]:
                    assert all(isinstance(d, str) and d for _, d in items)
            assert len(p["week_plan"]["S1"]["fallback"]) == 2


def test_test_weeks_show_kpi_battery():
    for date in ("2026-11-26", "2027-01-14", "2027-02-11"):
        items = dict(plan(date)["week_plan"]["S1"]["items"])
        assert "30m_block" in items["KPI test battery"], date
    assert "KPI test battery" not in dict(plan("2026-12-03")["week_plan"]["S1"]["items"])


def test_christmas_fallback_order_follows_config(monkeypatch):
    s1 = block_c_data._thursday(5)
    assert s1["fallback"][0][0].startswith("Fallback A")
    assert "Christmas hours" in dict(s1["items"])
    monkeypatch.setattr(config, "GNEIST_TRACK_ACCESS_OVER_CHRISTMAS", False)
    s1 = block_c_data._thursday(5)
    assert s1["fallback"][0][0].startswith("Fallback B")
    assert "Christmas hours" not in dict(s1["items"])


# --- Slot override, seeding, adherence --------------------------------------------


def test_slot_override_moves_todays_session():
    overrides = {"2026-11-28": {"slot": "S3", "reason": "rain on Sunday"}}
    saturday = plan("2026-11-28", slot_overrides=overrides)
    assert saturday["slot"] == "S3" and saturday["slot_override_reason"] == "rain on Sunday"
    sunday = plan("2026-11-29", slot_overrides={"2026-11-29": {"slot": None}})
    assert sunday["slot"] is None
    assert plan("2026-11-28")["slot"] == "S4"


def test_front_squat_seeded_from_back_squat():
    seeded = dict(plan("2027-01-24")["week_plan"]["S3"]["items"])["Front squat (primary)"]
    assert "seeded 1RM (120.0 kg = 80% of back_squat's 150.0 kg)" in seeded
    assert seeded.startswith("4x4 @ 90 kg (75%")
    logged = dict(plan("2027-01-24", e1rm={**ps.E1RM, "front_squat": 130.0})["week_plan"]["S3"]["items"])
    assert "e1RM (130.0 kg)" in logged["Front squat (primary)"]


def test_planned_categories_include_gym_upper_but_fallback_does_not():
    planned = block_plan.planned_session_types(block_c_data.BLOCK_C, 2)
    assert {"GRP-SS", "GYM-U", "GYM-E", "GYM-H", "BIKE-Z", "ACC-T"} <= planned
    assert "gym_upper" not in config.ADHERENCE_FALLBACK_CATEGORIES
    sessions = pd.DataFrame(
        {"date": pd.to_datetime(["2026-07-20"]), "session_type": ["GYM-H"]}
    )
    row = metrics.weekly_adherence(sessions).iloc[0]
    assert row["expected_categories"] == config.ADHERENCE_FALLBACK_CATEGORIES


# --- Data checks, group volume, niggle gate, KPI chart ----------------------------


def test_clean_normalises_start_types_and_flags_non_numeric():
    raw = pd.DataFrame(
        {
            "session_id": ["s1", "s1"],
            "exercise": ["fly", "fly"],
            "rep_no": ["1", "1"],
            "distance_m": ["20", "2O"],
            "start_type": ["3point", "blocks"],
        }
    )
    reps = data._clean("sprint_reps", raw)
    assert list(reps["start_type"]) == ["three_point", "block"]
    issues = data.validate_enums({"sprint_reps": reps})
    assert any("Non-numeric sprint_reps.distance_m" in i and "2O" in i for i in issues)
    assert any("sprint_reps rows share session_id + exercise + rep_no" in i for i in issues)


def test_validate_enums_flags_unknown_codes():
    tables = {
        "sessions": pd.DataFrame({"session_type": ["GRP-SS", "GYM-X"]}),
        "kpi_tests": pd.DataFrame({"test": ["30m_block", "40m"], "timing_method": ["photocell", "laser"]}),
    }
    issues = " | ".join(data.validate_enums(tables))
    assert "GYM-X" in issues and "40m" in issues and "laser" in issues
    assert "GRP-SS" not in issues and "photocell" not in issues


def test_high_intensity_split_own_vs_group():
    reps = pd.DataFrame(
        {
            "session_type": ["GRP-SS", "ACC-1", "MV-1", "GYM-E"],
            "distance_m": [60.0, 30.0, 20.0, None],
            "run_in_m": [None, None, 30.0, None],
            "external": [None, None, 1, None],
        }
    )
    assert metrics._high_intensity_split(reps) == {
        "high_intensity_m_own": 30.0,
        "high_intensity_m_group": 110.0,
    }


def test_niggle_gate():
    log = pd.DataFrame(
        {
            "date": pd.to_datetime(["2026-11-09", "2026-11-16", "2026-11-17"]),
            "shin_score": [2, 0, 0],
            "ham_r": [None, 0, 1],
        }
    )
    gate = metrics.niggle_gate(log, pd.Timestamp("2026-11-18"))
    assert gate["active"] and gate["flags"] == {"right hamstring": 1}
    assert "calf_l" in gate["missing_columns"]
    assert not metrics.niggle_gate(log, pd.Timestamp("2026-11-16"))["active"]


def test_kpi_chart_splits_timing_methods():
    kpi = pd.DataFrame(
        {
            "date": pd.to_datetime(["2026-08-24", "2026-11-26", "2026-11-26"]),
            "test": ["fly_30m"] * 3,
            "value": [3.10, 3.02, 2.95],
            "timing_method": ["video240", "photocell", "video240"],
        }
    )
    fig = plotting.plot_kpi_trend(kpi, "fly_30m")
    assert sorted(trace.name for trace in fig.data) == ["photocell", "video240"]


def test_bodyweight_target_range_uses_7_day_average():
    log = pd.DataFrame({
        "date": pd.to_datetime(["2026-11-01", "2026-11-05", "2026-11-06", "2026-11-20"]),
        "bodyweight_kg": [73.6, 73.8, 74.4, 71.5],
    })
    out = metrics.bodyweight_vs_goal(log)
    # 6 Nov: one 74.4 reading, but the 7-day avg (73.6, 73.8, 74.4) = 73.93 -> in range
    assert out.loc[2, "avg_kg"] == pytest.approx(73.933, abs=1e-3)
    assert list(out["status"]) == ["in range", "in range", "in range", "below"]
