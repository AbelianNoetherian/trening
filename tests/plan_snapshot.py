"""
Renders every date in a range through block_plan.resolve_todays_plan() into
plain JSON-able data, against a fixed synthetic sessions table and e1RM map,
so plan rendering can be compared before/after engine changes.

Regenerate the stored Block A/B snapshot (only when an A/B change is
intended): python tests/plan_snapshot.py
"""

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import block_a_data  # noqa: E402
import block_b_data  # noqa: E402
import block_plan  # noqa: E402

SNAPSHOT_PATH = Path(__file__).parent / "snapshots" / "plan_ab_until_2026-11-08.json"
SNAPSHOT_START = "2026-07-27"
SNAPSHOT_END = "2026-11-08"

E1RM = {
    "back_squat": 150.0,
    "trap_bar_deadlift": 175.0,
    "bench_press": 115.0,
    "strict_press": 68.0,
    "box_squat": 172.5,
}

# Real logged anchors: first Block A session 3 Aug, last 26 Sep; first Block B
# session 28 Sep.
SESSIONS = pd.DataFrame(
    {
        "date": pd.to_datetime(["2026-08-03", "2026-09-26", "2026-09-28"]),
        "block": ["A", "A", "B"],
    }
)

REPEATS = {
    "A": [{"date": "2026-09-15", "reason": "A repeat"}],
    "B": [{"date": "2026-10-12", "reason": "B repeat"}],
}


def ab_registry() -> dict:
    return {
        "A": (block_a_data.BLOCK_A, "2026-07-27", REPEATS["A"]),
        "B": (block_b_data.BLOCK_B, None, REPEATS["B"]),
    }


def render(date, registry=None, sessions=SESSIONS) -> dict:
    plan = block_plan.resolve_todays_plan(
        sessions, registry or ab_registry(), pd.Timestamp(date), e1rm_by_exercise=E1RM
    )
    if not plan["in_block"]:
        return {"in_block": False}
    return {
        "block_key": plan["block_key"],
        "week": plan["week"],
        "n_weeks": plan["n_weeks"],
        "is_deload": plan["is_deload"],
        "slot": plan["slot"],
        "repeat_note": plan["repeat_note"],
        "week_plan": [
            {
                "slot": slot,
                "slot_name": session["slot_name"],
                "session_types": list(session["session_types"]),
                "items": [list(item) for item in session["items"]],
            }
            for slot, session in plan["week_plan"].items()
        ],
    }


def snapshot(start=SNAPSHOT_START, end=SNAPSHOT_END) -> dict:
    return {
        str(d.date()): render(d) for d in pd.date_range(start, end, freq="D")
    }


if __name__ == "__main__":
    SNAPSHOT_PATH.parent.mkdir(parents=True, exist_ok=True)
    SNAPSHOT_PATH.write_text(json.dumps(snapshot(), indent=1), encoding="utf-8")
    print(f"wrote {SNAPSHOT_PATH}")
