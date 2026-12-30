"""The 2027 season: calendar, weekly loads and rendering (season_2027_data.py)."""

import pandas as pd
import pytest

import block_plan
import config
import planner
import program
import season_2027_data as season

E1RM = {"back_squat": 153.0, "trap_bar_deadlift": 200.0}
WEEKS = [(phase, n, week) for phase, weeks in season.RUNNING.items() for n, week in enumerate(weeks, 1)]


def sessions(*rows) -> pd.DataFrame:
    rows = rows or (("2026-11-30", "C"),)
    return pd.DataFrame({
        "date": pd.to_datetime([r[0] for r in rows]),
        "block": [r[1] for r in rows],
        "session_type": ["GYM-H"] * len(rows),
    })


def plan(date, tmp_path, settings=None, logged=None) -> dict:
    registry = program.registry(settings, directory=tmp_path)
    logged = sessions() if logged is None else logged
    return block_plan.resolve_todays_plan(logged, registry, pd.Timestamp(date), E1RM)


@pytest.mark.parametrize("phase,n,week", WEEKS, ids=lambda v: str(v) if isinstance(v, (str, int)) else "")
def test_reps_add_up_to_the_weekly_cap(phase, n, week):
    assert season.fast_metres(week) == week.cap


def test_no_session_is_over_300_fast_metres():
    for phase, n, week in WEEKS:
        for reps in (week.tue, week.thu, week.weekend):
            assert sum(rep.fast_m for rep in reps) <= 300, (phase, n)


def test_fast_metres_never_jump_more_than_25_percent():
    # P1 is excluded: it rebuilds from the injury under its own stage rules.
    caps = [week.cap for _, _, week in WEEKS]
    first = len(season.RUNNING["P1"])
    for i in range(first, len(caps)):
        assert caps[i] <= 1.25 * max(caps[i - 4:i]), WEEKS[i][:2]


@pytest.mark.parametrize("date,phase,week,slot", [
    ("2027-01-05", "P1", 1, "S1"), ("2027-02-14", "P1", 6, "S3"), ("2027-02-18", "P2", 1, "S2"),
    ("2027-04-12", "P3", 1, None), ("2027-06-07", "P4", 1, None), ("2027-09-10", "P5", 1, "S5"),
    ("2027-11-06", "P6", 1, "S4"), ("2027-12-19", "P6", 7, "S3"),
])
def test_calendar(date, phase, week, slot, tmp_path):
    result = plan(date, tmp_path)
    assert (result["block_key"], result["week"], result["slot"]) == (phase, week, slot)


def test_season_replaces_rest_of_block_c_and_block_d(tmp_path):
    assert plan("2027-01-03", tmp_path)["block_key"] == "C"
    assert plan("2027-01-04", tmp_path)["block_key"] == "P1"
    assert not plan("2027-12-20", tmp_path)["in_block"]
    assert "D" not in program.registry(directory=tmp_path)


def test_start_is_pinned_even_if_block_c_is_logged_late(tmp_path):
    logged = sessions(("2026-11-30", "C"), ("2027-01-20", "C"))
    assert plan("2027-01-06", tmp_path, logged=logged)["block_key"] == "P1"


def test_repeating_a_week_moves_the_rest_of_the_season(tmp_path):
    settings = {"repeats": {"P1": [{"date": "2027-01-07", "reason": "shins not ready"}]}}
    assert plan("2027-01-14", tmp_path, settings)["week"] == 1
    assert plan("2027-02-15", tmp_path, settings)["block_key"] == "P1"
    assert (plan("2027-02-22", tmp_path, settings)["block_key"]) == "P2"


def test_every_day_renders_and_exports(tmp_path):
    entries = planner.schedule(
        sessions(), program.registry(directory=tmp_path), pd.Timestamp("2027-01-04"), 350, e1rm=E1RM
    )
    details = [item for e in entries if e["session"] for item in e["session"]["items"]]
    assert all(isinstance(detail, str) and detail for _, detail in details)
    assert all(entry["block"] for entry in entries)
    assert planner.calendar(entries).startswith("BEGIN:VCALENDAR")
    text = planner.markdown(entries)
    assert "no e1RM logged" not in text


def test_phase_calendar_in_config_matches_the_plan(tmp_path):
    for key, start, end in config.BLOCK_CALENDAR:
        if key.startswith("P"):
            assert plan(start, tmp_path)["block_key"] == plan(end, tmp_path)["block_key"] == key


def test_no_heavy_leg_or_calf_work_in_race_weeks():
    for block in season.SEASON_2027:
        for n, week in enumerate(season.RUNNING[block.key], 1):
            if week.weekend:
                labels = [label for slot in ("S2", "S3", "S4") for label, _ in block.weeks[n][slot]["items"]]
                assert not any("Heavy" in label or "Hamstrings" in label or "heel raise" in label for label in labels)


def _items(block, n, slot) -> dict:
    return dict(block.weeks[n].get(slot, {}).get("items", []))


def test_hip_thrusts_once_a_week_except_race_taper_and_reset_weeks():
    for block in season.SEASON_2027:
        for n, week in enumerate(season.RUNNING[block.key], 1):
            count = sum("Barbell hip thrust" in _items(block, n, slot) for slot in ("S3", "S5"))
            off = bool(week.weekend) or week.has("taper") or week.has("rest")
            assert count == (0 if off else 1), (block.key, n)


def test_race_spikes_only_for_tests_and_races():
    for block in season.SEASON_2027:
        for n in block.weeks:
            for slot in ("S1", "S2", "S3"):
                runs = [d for label, d in _items(block, n, slot).items() if label.startswith("Run ")]
                is_test = "TEST" in block.weeks[n][slot]["session_types"]
                assert all(("Shoes: SP4" in d) == is_test for d in runs), (block.key, n, slot)


def test_no_sled_before_february_or_in_the_taper():
    p1, p6 = season.SEASON_2027[0], season.SEASON_2027[-1]
    assert all("None" in _items(p1, n, "S3")["Sled, in training spikes"] for n in range(1, 5))
    assert "None" in _items(p6, 5, "S3")["Sled, in training spikes"]
