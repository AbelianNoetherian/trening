"""Deterministic synthetic fixtures for onboarding and offline integration tests."""

import math

import pandas as pd

import config
import data
import schema


def demo_tables(today=None) -> dict[str, pd.DataFrame]:
    today = pd.Timestamp(today if today is not None else config.today()).normalize()
    start = today - pd.Timedelta(days=today.weekday(), weeks=11)
    rows = {name: [] for name in schema.COLUMNS}
    for offset, date in enumerate(pd.date_range(start, today)):
        week = offset // 7
        block = "B" if week < 6 else "C"
        rows["daily_log"].append({
            "date": date, "shin_score": 0, "slj_best_m": round(2.3 + week * .005, 3),
            "sleep_h": round(7.4 + .6 * math.sin(offset), 1),
            "rhr": 52 + offset % 5, "sleep_score": 80 + offset % 11,
            "hrv": 65 + 8 * math.sin(offset / 3),
            "bodyweight_kg": round(74 - week * .04 + .2 * math.sin(offset), 2),
            "health_status": "none",
        })
        types = {0: ["GYM-U"], 1: ["BIKE-Z"], 3: ["GRP-SS"], 6: ["GYM-E", "GYM-H"]}.get(date.weekday(), [])
        for kind in types:
            sid = f"{date.date()}_{kind}"
            rows["sessions"].append({
                "session_id": sid, "date": date, "session_type": kind, "block": block,
                "surface": "track" if kind == "GRP-SS" else ("bike" if kind == "BIKE-Z" else "gym"),
                "footwear": "trainers", "duration_min": 45 if kind != "GYM-E" else 15,
                "session_rpe": 3 if kind == "BIKE-Z" else 7, "execution_score": 3,
                "substituted": 0, "external": int(kind == "GRP-SS"),
                "notes": "Synthetic example",
            })
            if kind in {"GYM-U", "GYM-H"}:
                exercise = "bench_press" if kind == "GYM-U" else "trap_bar_deadlift"
                for number in range(1, 4):
                    rows["strength_sets"].append({
                        "session_id": sid, "exercise": exercise, "set_no": number,
                        "load_kg": (70 if kind == "GYM-U" else 100) + week * 1.25,
                        "reps": 5, "rpe": 8,
                    })
            if kind == "GRP-SS":
                for number in range(1, 5):
                    rows["sprint_reps"].append({
                        "session_id": sid, "exercise": "sprint_60m", "rep_no": number,
                        "distance_m": 60, "run_in_m": 0, "start_type": "standing",
                        "time_s": round(8.5 - week * .02 + number * .03, 2),
                        "timing_method": "video240", "rest_min": 5, "intensity_pct": 95,
                    })
            if kind == "GYM-E":
                rows["sprint_reps"].append({
                    "session_id": sid, "exercise": "cmj", "rep_no": 1,
                    "jump_m": round(.35 + week * .002, 3), "timing_method": "none",
                })
            if kind == "BIKE-Z":
                rows["bike_sessions"].append({
                    "session_id": sid, "duration_min": 45, "distance_km": 18, "rpe": 3,
                    "avg_hr": 125, "avg_power_w": 140,
                })
        if date.weekday() == 0:
            rows["weekly_review"].append({"week_start": date, "score": 7 + week % 3, "notes": "Example week"})
        if offset in (3, 31, 59):
            for test, value in (("30m_standing", 4.7 - week * .01), ("fly_30m", 3.5 - week * .01)):
                rows["kpi_tests"].append({
                    "date": date, "test": test, "value": value, "attempt_no": 1, "timing_method": "video240",
                })
    rows["exercises"] = [
        {"canonical_name": name, "category": category}
        for name, category in (("bench_press", "strength"), ("trap_bar_deadlift", "strength"),
                               ("sprint_60m", "sprint"), ("cmj", "jump"))
    ]
    tables = {name: data._clean(name, pd.DataFrame(records, columns=schema.COLUMNS[name])) for name, records in rows.items()}
    for frame in tables.values():
        frame.attrs["source"] = "demo (synthetic)"
    return tables
