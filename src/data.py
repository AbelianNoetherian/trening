"""
Data loading for the training log.

Fetches each Google Sheet tab (published as CSV) over HTTP, falls back to
the local CSV cache if the fetch fails (or if offline=True), and does light
type cleanup (dates, numerics, whitespace). The local cache is refreshed
with the raw fetched text after every successful live fetch, so the CSVs in
this folder are always a recent offline snapshot of the Sheet.
"""

import io
import warnings

import pandas as pd
import requests

import config

# Columns that should be parsed as dates, per table.
_DATE_COLUMNS = {
    "sessions": ["date"],
    "kpi_tests": ["date"],
    "daily_log": ["date"],
    "weekly_review": ["week_start"],
}

# Columns that should be coerced to numeric, per table.
_NUMERIC_COLUMNS = {
    "sessions": [
        "duration_min",
        "shin_score_pre",
        "shin_score_post",
        "session_rpe",
        "execution_score",
        "substituted",
        "calf_routine",
        "external",
    ],
    "sprint_reps": [
        "rep_no",
        "distance_m",
        "run_in_m",
        "time_s",
        "rest_min",
        "intensity_pct",
        "jump_m",
    ],
    "strength_sets": ["set_no", "load_kg", "reps", "rpe"],
    "bike_sessions": ["duration_min", "distance_km", "avg_power_w", "avg_hr", "rpe"],
    "kpi_tests": ["value", "attempt_no"],
    "daily_log": [
        "shin_score",
        "slj_best_m",
        "sleep_h",
        "rhr",
        "sleep_score",
        "hrv",
        "bodyweight_kg",
        *[col for col in config.NIGGLE_SCORE_COLUMNS if col != "shin_score"],
    ],
    "weekly_review": ["score"],
}

# Older spellings rewritten to the canonical code on load, per table/column.
_ALIASES = {
    "sprint_reps": {"start_type": config.START_TYPE_ALIASES},
}

# Columns that default to a specific value when blank/missing, per table --
# for categorical flags where "not filled in" has a real meaning (e.g.
# health_status blank == "none") rather than being a true unknown.
_DEFAULT_VALUES = {
    "daily_log": {"health_status": "none"},
}


def _clean(name: str, df: pd.DataFrame) -> pd.DataFrame:
    """Strip whitespace, drop blank rows, coerce dates/numerics for one table."""
    df = df.dropna(how="all").copy()
    df.columns = [c.strip() for c in df.columns]

    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].str.strip()

    for col in _DATE_COLUMNS.get(name, []):
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce")

    # Raw text that failed numeric coercion (e.g. "03.02" typed as a date),
    # kept in attrs so validate_enums() can report it rather than it silently
    # becoming NaN.
    non_numeric = {}
    for col in _NUMERIC_COLUMNS.get(name, []):
        if col in df.columns:
            coerced = pd.to_numeric(df[col], errors="coerce")
            failed = df[col][coerced.isna() & df[col].notna() & (df[col].astype(str) != "")]
            if not failed.empty:
                non_numeric[col] = sorted(failed.astype(str).unique())
            df[col] = coerced

    for col, aliases in _ALIASES.get(name, {}).items():
        if col in df.columns:
            df[col] = df[col].replace(aliases)

    for col, default in _DEFAULT_VALUES.get(name, {}).items():
        if col in df.columns:
            df[col] = df[col].replace("", pd.NA).fillna(default)

    df = df.reset_index(drop=True)
    df.attrs["non_numeric"] = non_numeric
    return df


def load_table(name: str, offline: bool = False) -> pd.DataFrame:
    """
    Load one named table (e.g. 'sessions', 'sprint_reps', ...).

    Tries the live Google Sheet first (unless offline=True). On any network
    error, falls back to the local CSV cache and warns. After a successful
    live fetch, overwrites the local cache with the raw fetched text.
    """
    if name not in config.SHEET_URLS:
        raise ValueError(
            f"Unknown table '{name}'. Known tables: {sorted(config.SHEET_URLS)}"
        )

    cache_path = config.LOCAL_CACHE[name]
    text: str | None = None

    if not offline:
        try:
            response = requests.get(config.SHEET_URLS[name], timeout=15)
            response.raise_for_status()
            text = response.text
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(text, encoding="utf-8")
        except requests.RequestException as exc:
            warnings.warn(
                f"Could not fetch '{name}' from Google Sheets ({exc}); using local cache."
            )

    if text is None:
        if not cache_path.exists():
            raise FileNotFoundError(
                f"No local cache for '{name}' at {cache_path}, and live fetch was unavailable/skipped."
            )
        text = cache_path.read_text(encoding="utf-8")

    raw_df = pd.read_csv(io.StringIO(text))
    return _clean(name, raw_df)


def load_all(offline: bool = False) -> dict[str, pd.DataFrame]:
    """Load every table into a dict keyed by table name."""
    return {name: load_table(name, offline=offline) for name in config.SHEET_URLS}


def merge_with_sessions(df: pd.DataFrame, sessions_df: pd.DataFrame) -> pd.DataFrame:
    """
    Left-join a session-linked table (sprint_reps, strength_sets,
    bike_sessions) onto sessions.csv's date/session_type/block/surface, so
    downstream metrics can group/plot by date without repeating the join.
    """
    session_cols = [
        "session_id",
        "date",
        "session_type",
        "block",
        "surface",
        "footwear",
    ]
    if "external" in sessions_df.columns:
        session_cols.append("external")
    return df.merge(sessions_df[session_cols], on="session_id", how="left")


def validate_exercise_names(tables: dict[str, pd.DataFrame]) -> dict[str, list]:
    """
    Check that every 'exercise' value used in sprint_reps/strength_sets
    exists in the exercises.csv lookup. Returns {table_name: [unknown names]}
    (empty lists if everything is recognized) -- print/inspect these as a
    warning rather than a hard failure, since a new exercise just needs
    adding to the lookup, not fixing.
    """
    known = set(tables["exercises"]["canonical_name"].dropna())
    unknown = {}
    for table_name in ("sprint_reps", "strength_sets"):
        used = set(tables[table_name]["exercise"].dropna())
        missing = sorted(used - known)
        unknown[table_name] = missing
    return unknown


# (table, column, allowed codes) checked by validate_enums().
_ENUM_CHECKS = [
    ("sessions", "session_type", config.SESSION_TYPES),
    ("sprint_reps", "start_type", config.START_TYPES),
    ("sprint_reps", "timing_method", config.TIMING_METHODS),
    ("kpi_tests", "timing_method", config.TIMING_METHODS),
    ("kpi_tests", "test", config.KPI_TESTS),
]

# Natural key per table -- a repeat means the same set/rep was logged twice.
_UNIQUE_KEYS = {
    "sprint_reps": ["session_id", "exercise", "rep_no"],
    "strength_sets": ["session_id", "exercise", "set_no"],
}


def validate_enums(tables: dict[str, pd.DataFrame]) -> list[str]:
    """
    Data-quality checks beyond exercise names: unknown codes in the enum
    columns (_ENUM_CHECKS), text that failed numeric coercion (distances,
    times, loads...), and duplicate set/rep rows (_UNIQUE_KEYS). Returns
    human-readable issue strings. Rows are reported, not dropped -- a typo
    is fixed in the Sheet, and silently discarding a logged rep would be
    worse than showing it.
    """
    issues = []
    for table_name, col, allowed in _ENUM_CHECKS:
        df = tables.get(table_name)
        if df is None or col not in df.columns:
            continue
        unknown = sorted(set(df[col].dropna()) - set(allowed))
        if unknown:
            issues.append(f"Unknown {table_name}.{col} values: {unknown}")

    for table_name, df in tables.items():
        for col, values in df.attrs.get("non_numeric", {}).items():
            issues.append(f"Non-numeric {table_name}.{col} values (read as blank): {values}")

    for table_name, key in _UNIQUE_KEYS.items():
        df = tables.get(table_name)
        if df is None or not set(key) <= set(df.columns):
            continue
        dupes = df[df.duplicated(subset=key, keep=False) & df[key].notna().all(axis=1)]
        if not dupes.empty:
            keys = dupes[key].drop_duplicates().astype(str).agg(" / ".join, axis=1)
            issues.append(
                f"{len(dupes)} {table_name} rows share {' + '.join(key)} with another "
                f"row: {list(keys)}"
            )
    return issues
