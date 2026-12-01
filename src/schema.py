"""Canonical table contracts shared by loading, local logging and exports."""

import config

COLUMNS = {
    "sessions": [
        "session_id", "date", "session_type", "block", "surface", "footwear",
        "duration_min", "shin_score_pre", "shin_score_post", "session_rpe",
        "execution_score", "substituted", "calf_routine", "notes", "external",
    ],
    "sprint_reps": [
        "session_id", "rep_no", "exercise", "distance_m", "run_in_m", "start_type",
        "time_s", "timing_method", "rest_min", "intensity_pct", "jump_m", "notes",
    ],
    "strength_sets": ["session_id", "exercise", "set_no", "load_kg", "reps", "rpe", "notes"],
    "bike_sessions": [
        "session_id", "duration_min", "distance_km", "avg_power_w", "avg_hr", "rpe", "notes",
    ],
    "kpi_tests": ["date", "test", "value", "timing_method", "attempt_no", "notes"],
    "daily_log": [
        "date", "shin_score", "slj_best_m", "sleep_h", "rhr", "sleep_score", "hrv",
        "bodyweight_kg", "health_status", "notes",
        *[c for c in config.NIGGLE_SCORE_COLUMNS if c != "shin_score"],
    ],
    "exercises": ["canonical_name", "category"],
    "weekly_review": ["week_start", "score", "notes"],
}

KEYS = {
    "sessions": ["session_id"],
    "sprint_reps": ["session_id", "exercise", "rep_no"],
    "strength_sets": ["session_id", "exercise", "set_no"],
    "bike_sessions": ["session_id"],
    "kpi_tests": ["date", "test", "timing_method", "attempt_no"],
    "daily_log": ["date"],
    "exercises": ["canonical_name"],
    "weekly_review": ["week_start"],
}

DATE_COLUMNS = {
    "sessions": ["date"], "kpi_tests": ["date"],
    "daily_log": ["date"], "weekly_review": ["week_start"],
}
NUMERIC_COLUMNS = {
    "sessions": [
        "duration_min", "shin_score_pre", "shin_score_post", "session_rpe",
        "execution_score", "substituted", "calf_routine", "external",
    ],
    "sprint_reps": [
        "rep_no", "distance_m", "run_in_m", "time_s", "rest_min", "intensity_pct", "jump_m",
    ],
    "strength_sets": ["set_no", "load_kg", "reps", "rpe"],
    "bike_sessions": ["duration_min", "distance_km", "avg_power_w", "avg_hr", "rpe"],
    "kpi_tests": ["value", "attempt_no"],
    "daily_log": [
        "slj_best_m", "sleep_h", "rhr", "sleep_score", "hrv", "bodyweight_kg",
        *config.NIGGLE_SCORE_COLUMNS,
    ],
    "weekly_review": ["score"],
}
REQUIRED_COLUMNS = {
    name: list(dict.fromkeys(keys + DATE_COLUMNS.get(name, [])))
    for name, keys in KEYS.items()
}
REQUIRED_COLUMNS["sessions"].append("session_type")
# Early exports may not have a timing method yet.
REQUIRED_COLUMNS["kpi_tests"].remove("timing_method")

ENUMS = {
    ("sessions", "session_type"): config.SESSION_TYPES,
    ("sprint_reps", "start_type"): config.START_TYPES,
    ("sprint_reps", "timing_method"): config.TIMING_METHODS,
    ("kpi_tests", "timing_method"): config.TIMING_METHODS,
    ("kpi_tests", "test"): config.KPI_TESTS,
    ("daily_log", "health_status"): set(config.HEALTH_STATUS_VALUES),
}

# Only physical/scale constraints, not coaching thresholds.
BOUNDS = {
    "session_rpe": (1, 10), "rpe": (1, 10), "execution_score": (0, 3),
    "score": (1, 10), "sleep_score": (0, 100), "sleep_h": (0, 24),
    "intensity_pct": (0, 100), "substituted": (0, 1), "calf_routine": (0, 1),
    "external": (0, 1), "shin_score_pre": (0, 3), "shin_score_post": (0, 3),
    **{c: (0, 3) for c in config.NIGGLE_SCORE_COLUMNS},
}
POSITIVE = {
    "rep_no", "set_no", "attempt_no", "reps", "time_s", "distance_m", "jump_m",
    "slj_best_m", "bodyweight_kg", "rhr", "hrv", "value",
}
INTEGERS = {"rep_no", "set_no", "attempt_no", "reps", "substituted", "calf_routine", "external"}
