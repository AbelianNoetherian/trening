"""Block discovery and validation, independent of dashboard/report orchestration."""

import json
from pathlib import Path

import pandas as pd

import config
from block_a_data import BLOCK_A
from block_b_data import BLOCK_B
from block_c_data import BLOCK_C
from block_plan import BlockPlan, Layout, PctLift
from season_2027_data import SEASON_2027

# Block D (block_d_data.py) was never started: the 2027 season replaces it.
BUILTIN_BLOCKS = (BLOCK_A, BLOCK_B, BLOCK_C, *SEASON_2027)


def _detail(value):
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return [_detail(part) for part in value]
    if isinstance(value, dict) and set(value) <= {"exercise", "pct", "sets_reps", "rpe", "note"}:
        if not {"exercise", "pct", "sets_reps"} <= set(value):
            raise ValueError("A lift needs exercise, pct and sets_reps.")
        if not isinstance(value["pct"], (int, float)) or not 0 < value["pct"] <= 1:
            raise ValueError("Lift pct must be a fraction greater than 0 and at most 1.")
        return PctLift(**value)
    raise ValueError("Details must be text, a list of details, or a %1RM lift object.")


def _items(items):
    if not isinstance(items, list):
        raise ValueError("Session items must be a list of [label, detail] pairs.")
    result = []
    for item in items:
        if not isinstance(item, list) or len(item) != 2 or not isinstance(item[0], str):
            raise ValueError("Each session item needs a text label and a detail.")
        result.append((item[0], _detail(item[1])))
    return result


def _layout(raw: dict) -> Layout:
    return Layout(
        slot_names=raw["slot_names"],
        weekday_slots={int(day): slot for day, slot in raw["weekday_slots"].items()},
        rest_days={int(day): note for day, note in raw.get("rest_days", {}).items()},
    )


def block_from_dict(raw: dict) -> BlockPlan:
    """Load declarative JSON without executing code or parsing prose."""
    try:
        weeks = {}
        for number, week in raw["weeks"].items():
            weeks[int(number)] = {"theme": week.get("theme", "")}
            for slot, session in week.items():
                if slot == "theme":
                    continue
                weeks[int(number)][slot] = {
                    "session_types": session["session_types"],
                    "items": _items(session["items"]),
                    "external": session.get("external", False),
                    "fallback": [
                        (label, _items(items)) for label, items in session.get("fallback", [])
                    ],
                }
        block = BlockPlan(
            key=raw["key"], n_weeks=raw["n_weeks"], weeks=weeks, layout=_layout(raw["layout"]),
            deload_weeks=raw.get("deload_weeks", []), test_weeks=raw.get("test_weeks", []),
            layout_from_week={int(w): _layout(layout) for w, layout in raw.get("layout_from_week", {}).items()},
        )
        validate_block(block)
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError(f"Invalid block structure: {exc}") from exc
    return block


def validate_block(block: BlockPlan) -> None:
    if not isinstance(block.key, str) or not block.key.strip():
        raise ValueError("A block needs a nonempty key.")
    if not isinstance(block.n_weeks, int) or not 1 <= block.n_weeks <= 52:
        raise ValueError(f"Block {block.key}: n_weeks must be between 1 and 52.")
    expected = set(range(1, block.n_weeks + 1))
    if set(block.weeks) != expected:
        raise ValueError(f"Block {block.key}: define every week from 1 to {block.n_weeks}.")
    if not (block.deload_weeks | block.test_weeks | set(block.layout_from_week)) <= expected:
        raise ValueError(f"Block {block.key}: flag/layout week outside the block.")
    for week in expected:
        layout = block.layout_for(week)
        scheduled = [slot for slot in layout.weekday_slots.values() if slot is not None]
        if not set(layout.weekday_slots) <= set(range(7)) or len(scheduled) != len(set(scheduled)):
            raise ValueError(f"Block {block.key}: weekdays must be 0-6 and each slot scheduled at most once.")
        sessions = {slot: session for slot, session in block.weeks[week].items() if slot != "theme"}
        if not sessions or set(sessions) - set(layout.slot_names) or set(scheduled) - set(sessions):
            raise ValueError(f"Block {block.key}, week {week}: layout and session slots do not match.")
        for session in sessions.values():
            if not isinstance(session.get("session_types"), list) or set(session["session_types"]) - config.SESSION_TYPES:
                raise ValueError(f"Block {block.key}, week {week}: unknown session type.")
            if not isinstance(session.get("items"), list):
                raise ValueError(f"Block {block.key}, week {week}: items must be a list.")


def registry(settings: dict | None = None, directory: Path = config.PLAN_DIR) -> dict:
    settings = settings or {}
    if not isinstance(settings, dict) or not isinstance(settings.get("repeats", {}), dict):
        raise ValueError("Schedule repeats must be grouped by block.")
    blocks = list(BUILTIN_BLOCKS)
    for path in sorted(directory.glob("*.json")):
        try:
            blocks.append(block_from_dict(json.loads(path.read_text(encoding="utf-8"))))
        except (ValueError, OSError) as exc:
            raise ValueError(f"Cannot load {path.name}: {exc}") from exc
    result = {}
    for block in blocks:
        validate_block(block)
        if block.key in result:
            raise ValueError(f"Duplicate block key: {block.key}")
        start = next((s for key, s, _ in config.BLOCK_CALENDAR if key == block.key), None)
        repeats = list(config.BLOCK_WEEK_REPEATS.get(block.key, []))
        extra = settings.get("repeats", {}).get(block.key, [])
        if not isinstance(extra, list):
            raise ValueError(f"Block {block.key}: repeats must be a list.")
        repeats += extra
        seen = set()
        for entry in repeats:
            if not isinstance(entry, dict) or not isinstance(entry.get("reason"), str) or not entry["reason"].strip():
                raise ValueError(f"Block {block.key}: each repeat needs a date and reason.")
            try:
                date = pd.Timestamp(entry["date"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"Block {block.key}: invalid repeat date.") from exc
            if pd.isna(date):
                raise ValueError(f"Block {block.key}: invalid repeat date.")
            monday = date - pd.Timedelta(days=date.weekday())
            if monday in seen:
                raise ValueError(f"Block {block.key}: a disrupted week can only be repeated once.")
            seen.add(monday)
        result[block.key] = (block, start, repeats)
    if set(settings.get("repeats", {})) - set(result):
        raise ValueError("Repeats refer to an unregistered block.")
    overrides = settings.get("slot_overrides", {})
    if not isinstance(overrides, dict):
        raise ValueError("Slot overrides must be grouped by date.")
    for day, override in overrides.items():
        try:
            parsed = pd.Timestamp(day)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid slot override date: {day}") from exc
        if pd.isna(parsed) or str(parsed.date()) != day or not isinstance(override, dict):
            raise ValueError(f"Invalid slot override: {day}")
        if override.get("slot") is not None and not isinstance(override["slot"], str):
            raise ValueError(f"Invalid slot for {day}.")
        if not isinstance(override.get("reason", ""), str):
            raise ValueError(f"Invalid reason for {day}.")
    return result


def slot_overrides(settings: dict | None = None) -> dict:
    return {**config.SLOT_OVERRIDES, **(settings or {}).get("slot_overrides", {})}
