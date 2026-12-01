"""Transactional local journal. Never writes back to Google Sheets."""

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

import pandas as pd

import config
import data
import schema


@contextmanager
def _connection(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS entries "
            "(table_name TEXT NOT NULL, record_key TEXT NOT NULL, payload TEXT NOT NULL, "
            "PRIMARY KEY (table_name, record_key))"
        )
        conn.execute(
            "CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, payload TEXT NOT NULL)"
        )
        with conn:
            yield conn
    finally:
        conn.close()


def _records(frame: pd.DataFrame) -> list[dict]:
    return json.loads(frame.to_json(orient="records", date_format="iso"))


def record_key(name: str, row: dict) -> str:
    values = []
    for col in schema.KEYS[name]:
        value = row.get(col)
        if pd.isna(value):
            value = None
        elif col in schema.DATE_COLUMNS.get(name, []):
            value = str(pd.Timestamp(value).date())
        elif col in schema.NUMERIC_COLUMNS.get(name, []):
            value = float(value)
        values.append(value)
    return json.dumps(values, separators=(",", ":"))


def read_tables(path: Path = config.JOURNAL_PATH) -> dict[str, pd.DataFrame]:
    tables = data.empty_tables()
    if not path.exists():
        return tables
    with _connection(path) as conn:
        rows = conn.execute("SELECT table_name, payload FROM entries ORDER BY rowid").fetchall()
    grouped = {name: [] for name in schema.COLUMNS}
    for name, payload in rows:
        if name not in grouped:
            raise ValueError(f"Unknown journal table: {name}. Restore a supported backup.")
        grouped[name].append(json.loads(payload))
    for name, records in grouped.items():
        if records:
            tables[name] = data._clean(name, pd.DataFrame(records))
        tables[name].attrs["source"] = "local journal"
    return tables


def overlay(base: dict, local: dict) -> dict:
    """Local rows replace matching source keys; source frames are never mutated."""
    result = {}
    for name, frame in base.items():
        additions = local[name]
        if additions.empty:
            result[name] = frame.copy()
            continue
        keys = {record_key(name, row) for row in additions.to_dict("records")}
        keep = [record_key(name, row) not in keys for row in frame.to_dict("records")]
        combined = pd.concat([frame.loc[keep], additions], ignore_index=True)
        combined.attrs = {**frame.attrs, "local_rows": len(additions)}
        result[name] = combined
    return result


def _validate_batch(batch: dict) -> dict[str, pd.DataFrame]:
    if not isinstance(batch, dict) or not batch:
        raise ValueError("Choose at least one record to save.")
    result = {}
    for name, rows in batch.items():
        if name not in schema.COLUMNS or not isinstance(rows, list):
            raise ValueError(f"Unsupported table or record list: {name}")
        if not rows:
            continue
        if not all(isinstance(row, dict) for row in rows):
            raise ValueError(f"{name}: each record must be an object.")
        unknown = set().union(*(set(row) for row in rows)) - set(schema.COLUMNS[name])
        if unknown:
            raise ValueError(f"{name}: unknown columns: {sorted(unknown)}")
        df = data._clean(name, pd.DataFrame(rows))
        if len(df) != len(rows):
            raise ValueError(f"{name}: blank records cannot be saved.")
        issues = data.validate_enums({name: df})
        if issues:
            raise ValueError("\n".join(issues))
        if name == "sessions":
            expected = df["date"].dt.strftime("%Y-%m-%d") + "_" + df["session_type"]
            if not df["session_id"].eq(expected).all():
                raise ValueError("Session IDs must be date_session-type, e.g. 2026-11-30_GYM-H.")
        if name == "weekly_review" and not df["week_start"].dt.weekday.eq(0).all():
            raise ValueError("A weekly review must start on a Monday.")
        result[name] = df
    if not result:
        raise ValueError("Choose at least one record to save.")
    return result


def save_batch(
    batch: dict,
    *,
    path: Path = config.JOURNAL_PATH,
    source: dict | None = None,
    replace: bool = False,
) -> int:
    """Validate and save an entire workout atomically; duplicate keys need consent."""
    frames = _validate_batch(batch)
    with _connection(path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        local_sessions = {
            json.loads(payload)["session_id"]
            for (payload,) in conn.execute("SELECT payload FROM entries WHERE table_name='sessions'")
        }
        parent_ids = local_sessions | set(frames.get("sessions", pd.DataFrame()).get("session_id", []))
        if source:
            parent_ids |= set(source["sessions"]["session_id"].dropna())
        count = 0
        for name, frame in frames.items():
            if name in ("strength_sets", "sprint_reps", "bike_sessions"):
                if set(frame["session_id"]) - parent_ids:
                    raise ValueError("Save the parent session before its sets, reps or bike details.")
            source_keys = (
                {record_key(name, row) for row in source[name].to_dict("records")}
                if source else set()
            )
            for row in _records(frame):
                key = record_key(name, row)
                exists = conn.execute(
                    "SELECT 1 FROM entries WHERE table_name=? AND record_key=?", (name, key)
                ).fetchone()
                if not replace and (exists or key in source_keys):
                    raise ValueError(f"{name}: this entry already exists. Enable replacement to update it.")
                conn.execute(
                    "INSERT INTO entries VALUES (?, ?, ?) "
                    "ON CONFLICT(table_name, record_key) DO UPDATE SET payload=excluded.payload",
                    (name, key, json.dumps(row, allow_nan=False)),
                )
                count += 1
    return count


def delete_record(name: str, key: str, *, path: Path = config.JOURNAL_PATH) -> None:
    """Delete a local override only; source Sheet rows cannot be deleted here."""
    if not path.exists():
        raise ValueError("The local journal is empty.")
    with _connection(path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        if name == "sessions":
            row = conn.execute(
                "SELECT payload FROM entries WHERE table_name=? AND record_key=?", (name, key)
            ).fetchone()
            if row:
                session_id = json.loads(row[0])["session_id"]
                for child in ("strength_sets", "sprint_reps", "bike_sessions"):
                    for child_key, payload in conn.execute(
                        "SELECT record_key, payload FROM entries WHERE table_name=?", (child,)
                    ).fetchall():
                        if json.loads(payload)["session_id"] == session_id:
                            conn.execute(
                                "DELETE FROM entries WHERE table_name=? AND record_key=?", (child, child_key)
                            )
        cursor = conn.execute("DELETE FROM entries WHERE table_name=? AND record_key=?", (name, key))
        if not cursor.rowcount:
            raise ValueError("This local entry no longer exists.")


def read_settings(path: Path = config.JOURNAL_PATH) -> dict:
    if not path.exists():
        return {}
    with _connection(path) as conn:
        return {key: json.loads(payload) for key, payload in conn.execute("SELECT key, payload FROM settings")}


def save_setting(key: str, value, path: Path = config.JOURNAL_PATH) -> None:
    if key not in {"repeats", "slot_overrides"}:
        raise ValueError(f"Unknown setting: {key}")
    with _connection(path) as conn:
        conn.execute(
            "INSERT INTO settings VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET payload=excluded.payload",
            (key, json.dumps(value, allow_nan=False)),
        )


def backup(path: Path = config.JOURNAL_PATH) -> str:
    return json.dumps(
        {"version": 1, "tables": {name: _records(df) for name, df in read_tables(path).items()},
         "settings": read_settings(path)},
        indent=2, allow_nan=False,
    )


def restore(payload: dict, path: Path = config.JOURNAL_PATH) -> None:
    """Validate a backup completely, then merge it in a single transaction."""
    if not isinstance(payload, dict) or payload.get("version") != 1:
        raise ValueError("Unsupported backup format.")
    tables = payload.get("tables")
    settings = payload.get("settings", {})
    if not isinstance(tables, dict) or not isinstance(settings, dict):
        raise ValueError("Backup must contain tables and settings objects.")
    if set(tables) - set(schema.COLUMNS) or set(settings) - {"repeats", "slot_overrides"}:
        raise ValueError("Backup contains unknown tables or settings.")
    nonempty = {name: rows for name, rows in tables.items() if rows}
    frames = _validate_batch(nonempty) if nonempty else {}
    import program
    program.registry(settings)
    if not isinstance(settings.get("slot_overrides", {}), dict):
        raise ValueError("Invalid slot overrides in backup.")
    with _connection(path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        for name, frame in frames.items():
            for row in _records(frame):
                conn.execute(
                    "INSERT INTO entries VALUES (?, ?, ?) "
                    "ON CONFLICT(table_name, record_key) DO UPDATE SET payload=excluded.payload",
                    (name, record_key(name, row), json.dumps(row, allow_nan=False)),
                )
        for key, value in settings.items():
            conn.execute(
                "INSERT INTO settings VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET payload=excluded.payload",
                (key, json.dumps(value, allow_nan=False)),
            )
