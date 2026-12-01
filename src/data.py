"""
Data loading for the training log.

Fetches each Google Sheet tab (published as CSV) over HTTP, falls back to
the local CSV cache if the fetch fails (or if offline=True), and does light
type cleanup (dates, numerics, whitespace). The local cache is refreshed
with the raw fetched text after every successful live fetch, so the CSVs in
this folder are always a recent offline snapshot of the Sheet.
"""

import io
import os
import tempfile
import warnings
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import requests

import config
import schema

# Columns that should be parsed as dates, per table.
_DATE_COLUMNS = schema.DATE_COLUMNS

# Columns that should be coerced to numeric, per table.
_NUMERIC_COLUMNS = schema.NUMERIC_COLUMNS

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
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    if df.columns.duplicated().any():
        raise ValueError(f"{name}: duplicate column headers")
    for col in df.columns:
        df[col] = df[col].map(lambda value: value.strip() if isinstance(value, str) else value)
    df = df.replace("", np.nan).dropna(how="all")
    missing = [c for c in schema.COLUMNS[name] if c not in df.columns]
    for col in missing:
        df[col] = np.nan
    invalid_dates = {}

    for col in _DATE_COLUMNS.get(name, []):
        raw = df[col]
        parsed = pd.to_datetime(raw, errors="coerce", format="mixed")
        # Sheet dates are calendar dates; offsets are not part of the contract.
        if isinstance(parsed.dtype, pd.DatetimeTZDtype):
            parsed = parsed.dt.tz_localize(None)
        if not pd.api.types.is_datetime64_any_dtype(parsed):
            raise ValueError(f"{name}.{col}: use calendar dates in YYYY-MM-DD format")
        failed = raw[parsed.isna() & raw.notna()]
        if not failed.empty:
            invalid_dates[col] = sorted(failed.astype(str).unique())
        df[col] = parsed.dt.normalize()

    # Raw text that failed numeric coercion (e.g. "03.02" typed as a date),
    # kept in attrs so validate_enums() can report it rather than it silently
    # becoming NaN.
    non_numeric = {}
    out_of_range = {}
    for col in _NUMERIC_COLUMNS.get(name, []):
        if col in df.columns:
            coerced = pd.to_numeric(df[col], errors="coerce")
            failed = df[col][coerced.isna() & df[col].notna() & (df[col].astype(str) != "")]
            if not failed.empty:
                non_numeric[col] = sorted(failed.astype(str).unique())
            low, high = schema.BOUNDS.get(col, (0, np.inf))
            invalid = coerced.notna() & (
                ~np.isfinite(coerced) | (coerced < low) | (coerced > high)
            )
            if col in schema.POSITIVE:
                invalid |= coerced.notna() & (coerced <= 0)
            if col in schema.INTEGERS:
                invalid |= coerced.notna() & (coerced % 1 != 0)
            if invalid.any():
                out_of_range[col] = sorted(df.loc[invalid, col].astype(str).unique())
            coerced = coerced.mask(invalid)
            df[col] = coerced

    for col, aliases in _ALIASES.get(name, {}).items():
        if col in df.columns:
            df[col] = df[col].replace(aliases)

    for col, default in _DEFAULT_VALUES.get(name, {}).items():
        if col in df.columns:
            df[col] = df[col].replace("", pd.NA).fillna(default)

    df = df.reset_index(drop=True)
    df.attrs["non_numeric"] = non_numeric
    df.attrs["invalid_dates"] = invalid_dates
    df.attrs["out_of_range"] = out_of_range
    df.attrs["missing_columns"] = missing
    return df


def empty_tables() -> dict[str, pd.DataFrame]:
    """An empty, typed dataset is a supported first-run state."""
    return {name: _clean(name, pd.DataFrame(columns=cols)) for name, cols in schema.COLUMNS.items()}


def parse_table(name: str, text: str) -> pd.DataFrame:
    raw = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
    raw.columns = raw.columns.str.strip()
    missing = set(schema.REQUIRED_COLUMNS[name]) - set(raw.columns)
    if missing:
        raise ValueError(f"{name}: missing required CSV columns: {', '.join(sorted(missing))}")
    return _clean(name, raw)


def _atomic_cache(path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
            temp_path = file.name
            file.write(text)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp_path, path)
    finally:
        if temp_path and os.path.exists(temp_path):
            os.unlink(temp_path)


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
    failure = None

    if not offline:
        try:
            response = requests.get(config.SHEET_URLS[name], timeout=15)
            response.raise_for_status()
            df = parse_table(name, response.text)
        except (requests.RequestException, ValueError, pd.errors.ParserError) as exc:
            failure = f"{type(exc).__name__}: could not fetch or validate {name}"
            warnings.warn(
                f"{failure}; using local cache.", stacklevel=2
            )
        else:
            _atomic_cache(cache_path, response.text)
            df.attrs.update(source="live", fetched_at=datetime.now(timezone.utc).isoformat())
            return df

    if not cache_path.exists():
        raise FileNotFoundError(
            f"No local cache for '{name}'. Choose Local journal or Demo, or refresh when Sheets is available."
        )
    df = parse_table(name, cache_path.read_text(encoding="utf-8"))
    df.attrs.update(
        source="offline" if offline else "cache fallback",
        fetched_at=datetime.fromtimestamp(cache_path.stat().st_mtime, timezone.utc).isoformat(),
        load_warning=failure,
    )
    return df


def load_all(offline: bool = False) -> dict[str, pd.DataFrame]:
    """Load every table into a dict keyed by table name."""
    if offline:
        return {name: load_table(name, offline=True) for name in config.SHEET_URLS}
    with ThreadPoolExecutor(max_workers=4) as pool:
        frames = pool.map(load_table, config.SHEET_URLS)
        return dict(zip(config.SHEET_URLS, frames))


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
    return df.merge(sessions_df[session_cols], on="session_id", how="left", validate="many_to_one")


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
_ENUM_CHECKS = [(table, col, values) for (table, col), values in schema.ENUMS.items()]

# Natural key per table -- a repeat means the same set/rep was logged twice.
_UNIQUE_KEYS = schema.KEYS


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
        for col, values in df.attrs.get("invalid_dates", {}).items():
            issues.append(f"Invalid {table_name}.{col} dates (read as blank): {values}")
        for col, values in df.attrs.get("out_of_range", {}).items():
            issues.append(f"Out-of-range {table_name}.{col} values (excluded from metrics): {values}")
        required = [c for c in schema.REQUIRED_COLUMNS[table_name] if c in df.columns]
        missing_rows = df[required].isna().any(axis=1).sum()
        if missing_rows:
            issues.append(f"{table_name}: {missing_rows} row(s) have missing identity/date fields.")

    for table_name, key in _UNIQUE_KEYS.items():
        df = tables.get(table_name)
        if df is None or not set(key) <= set(df.columns):
            continue
        dupes = df[df.duplicated(subset=key, keep=False) & df[key].notna().all(axis=1)]
        if not dupes.empty:
            keys = dupes[key].drop_duplicates().astype(str).agg(" / ".join, axis=1)
            issues.append(
                f"{len(dupes)} {table_name} rows share {' + '.join(key)} with another "
                f"row: {list(keys)}. Analysis uses the last entry (completed sessions take priority over auto-stubs)."
            )
    sessions = tables.get("sessions")
    if sessions is not None and "session_id" in sessions:
        known = set(sessions["session_id"].dropna())
        for name in ("sprint_reps", "strength_sets", "bike_sessions"):
            if name not in tables:
                continue
            orphan = set(tables[name]["session_id"].dropna()) - known
            if orphan:
                issues.append(f"{name}: no parent session for {sorted(orphan)}; excluded from dated analysis.")
    return issues


def canonical_tables(tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Resolve natural-key duplicates for analysis without changing source rows."""
    result = {}
    for name, frame in tables.items():
        df = frame.copy()
        if name == "sessions":
            df["_completed"] = ~df["notes"].fillna("").str.contains("AUTO-STUB", regex=False)
            df = df.sort_values("_completed", kind="stable").drop(columns="_completed")
            for column in _DATE_COLUMNS.get(name, []):
                df[column] = pd.to_datetime(df[column])
            df = df.dropna(subset=schema.REQUIRED_COLUMNS[name])
        result[name] = df.drop_duplicates(schema.KEYS[name], keep="last").reset_index(drop=True)
    return result
