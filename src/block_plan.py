"""
Generic engine for hand-transcribed, week-by-week block plans. Holds no
block-specific data itself -- each block (block_a_data.py, block_b_data.py,
...) supplies its own WEEKS/SLOT_NAMES/N_WEEKS/DELOAD_WEEK as a BlockPlan,
built from its own docs/block_<x>_plan.md. This module only knows how to
resolve %1RM-anchored prescriptions against live e1RM data and figure out
which block/week "today" falls in.

Plans are deliberately hand-maintained data, not a markdown parser: the plan
docs are explicit that gym loads and sprint volumes are "reference starting
points, not commandments" (RPE and bar speed decide the real number), so
there's nothing to gain from parsing the tables live. If a block's doc
changes, update that block's data module's WEEKS to match.

%1RM-anchored lifts are stored as PctLift, not a baked-in kg, and resolved
against live e1RM data (ctx["strength_sections"]) at render time via
resolve_todays_plan()'s e1rm_by_exercise argument -- so the actual kg shown
tracks logged strength progress instead of staying pinned to the numbers a
doc had at write time.

Standing facility constraint (as of Block A, applies to any future block's
sled/accel prescriptions): the primary gym's sled surface is only 10m of
turf -- long enough for heavy sled work (short by nature anyway), not for
light-sled or free-run accel reps, which need more like 20m+. When writing
a new block's WEEKS, prescribe heavy sled at ~10m and substitute hill or
track accelerations for what would otherwise be light-sled/free work,
rather than assuming a full-length sled runway.
"""

from dataclasses import dataclass
from typing import Optional

import pandas as pd

# Monday=0 ... Sunday=6 (Python's date.weekday()), per sprint_program.md
# Section 3's weekly template -- shared across blocks (confirmed unchanged
# for Block B's plan too). Wed/Sun are rest days (walks fine).
WEEKDAY_SLOT = {
    0: "S1",
    1: "S2",
    2: None,
    3: "S3",
    4: "S4",
    5: "S5",
    6: None,
}


@dataclass(frozen=True)
class BlockPlan:
    """
    One block's data: `weeks` is {week_number: {slot: session_dict}}, where
    a session_dict is {"session_types": [...], "items": [(label, detail), ...]}
    (detail may be a PctLift, a plain string, or a list mixing both -- see
    _resolve_detail). `slot_names` is {slot: display_name}, block-specific
    since the same slot means something different per block (e.g. Block A's
    S1 is "Speed + gym contrast", Block B's is "MaxV + gym contrast").
    """

    key: str
    n_weeks: int
    deload_week: int
    weeks: dict
    slot_names: dict


# --- %1RM resolution --------------------------------------------------------

# Doc-stated 1RMs (sprint_program.md intro: bench 120, ATG squat 140,
# deadlift 180, strict press 70 kg) -- used only when an exercise has no
# logged e1RM yet, regardless of which block is active. box_squat has no
# doc-stated baseline (it's not one of the lifts named in the intro), so a
# missing box_squat e1RM falls through to a "log a set" placeholder instead
# of a guessed number.
FALLBACK_1RM_KG = {
    "back_squat": 140.0,
    "trap_bar_deadlift": 180.0,
    "bench_press": 120.0,
    "strict_press": 70.0,
}

_ROUND_KG = 2.5


def _round_to(value: float, increment: float = _ROUND_KG) -> float:
    return round(value / increment) * increment


class PctLift:
    """
    A %1RM-anchored prescription. Plain data until resolve() converts it to
    display text against a live {exercise: e1rm_kg} lookup.
    """

    def __init__(
        self,
        exercise: str,
        pct: float,
        sets_reps: str,
        rpe=None,
        note: Optional[str] = None,
    ):
        self.exercise = exercise
        self.pct = pct
        self.sets_reps = sets_reps
        self.rpe = rpe
        self.note = note

    def resolve(self, e1rm_by_exercise: dict) -> str:
        e1rm = (e1rm_by_exercise or {}).get(self.exercise)
        if e1rm is not None:
            source = f"e1RM ({e1rm:.1f} kg)"
        else:
            e1rm = FALLBACK_1RM_KG.get(self.exercise)
            source = (
                f"doc-reference 1RM ({e1rm:.1f} kg), no e1RM logged yet"
                if e1rm is not None
                else None
            )

        if e1rm is None:
            text = (
                f"{self.sets_reps} @ {self.pct:.0%} {self.exercise} 1RM -- no e1RM logged "
                f"yet for {self.exercise}, log a set to get a computed weight."
            )
        else:
            weight = _round_to(self.pct * e1rm)
            text = f"{self.sets_reps} @ {weight:g} kg ({self.pct:.0%} of {self.exercise}'s {source})"
            if self.rpe is not None:
                text += f", RPE {self.rpe}"
        if self.note:
            text += f" -- {self.note}"
        return text


def _resolve_detail(detail, e1rm_by_exercise: dict):
    if isinstance(detail, PctLift):
        return detail.resolve(e1rm_by_exercise)
    if isinstance(detail, (list, tuple)):
        return " + ".join(_resolve_detail(part, e1rm_by_exercise) for part in detail)
    return detail


def _resolve_items(items, e1rm_by_exercise: dict):
    return [
        (label, _resolve_detail(detail, e1rm_by_exercise)) for label, detail in items
    ]


# --- Which block/week "today" falls in --------------------------------------


def _monday_of(date: pd.Timestamp) -> pd.Timestamp:
    date = pd.Timestamp(date).normalize()
    return date - pd.Timedelta(days=date.weekday())


def repeat_shift_days(repeats: Optional[list], today: pd.Timestamp) -> int:
    """
    Total anchor shift (in days) from config.BLOCK_WEEK_REPEATS-style entries
    that have taken effect by `today`. Each entry's `date` marks a disrupted
    week; the shift for that entry only kicks in from the *following* Monday
    onward (the disrupted week itself still shows its original, unshifted
    week number) and is worth a flat 7 days -- repeating a week always pushes
    everything after it back by exactly one week, regardless of how much of
    the disrupted week was actually completed.
    """
    if not repeats:
        return 0
    today = pd.Timestamp(today).normalize()
    shift = 0
    for entry in repeats:
        effective_from = _monday_of(entry["date"]) + pd.Timedelta(days=7)
        if today >= effective_from:
            shift += 7
    return shift


def active_repeat_note(repeats: Optional[list], today: pd.Timestamp) -> Optional[str]:
    """
    The reason text for a repeat entry if `today` falls within its disrupted
    week or the repeat week right after it (a two-week window starting the
    Monday of the disrupted week) -- used to banner the Today tab while the
    repeat is actually relevant, not forever after.
    """
    if not repeats:
        return None
    today = pd.Timestamp(today).normalize()
    for entry in repeats:
        start = _monday_of(entry["date"])
        end = start + pd.Timedelta(days=13)
        if start <= today <= end:
            return entry["reason"]
    return None


def _block_anchors(sessions_df: pd.DataFrame, registry: dict) -> list:
    """
    Week-1 Monday for every registered block, as [(block, anchor, repeats)]
    in registry (chronological) order.

    A block with logged sessions anchors to the Monday of its earliest one --
    the logged block column is authoritative. A block with nothing logged yet
    is chained off the block before it: it starts the Monday after that block
    ends, where "ends" is the later of its planned length (n_weeks plus one
    week per repeat entry) and the week after its last logged session (so an
    unrecorded overrun still pushes the next block back). Only the first block
    in the chain ever uses its config.BLOCK_CALENDAR fallback_start -- fixed
    calendar dates for later blocks would ignore every delay before them.
    """
    anchors = []
    prev_end = None
    for key, (block, fallback_start, repeats) in registry.items():
        logged = sessions_df.loc[sessions_df["block"] == key, "date"].dropna()
        if not logged.empty:
            anchor = _monday_of(logged.min())
        elif prev_end is not None:
            anchor = prev_end
        elif fallback_start is not None:
            anchor = _monday_of(fallback_start)
        else:
            continue
        planned_end = anchor + pd.Timedelta(weeks=block.n_weeks + len(repeats or []))
        prev_end = (
            max(planned_end, _monday_of(logged.max()) + pd.Timedelta(weeks=1))
            if not logged.empty
            else planned_end
        )
        anchors.append((block, anchor, repeats))
    return anchors


def locate_plan_week(
    sessions_df: pd.DataFrame, registry: dict, date: pd.Timestamp
) -> tuple:
    """
    (BlockPlan, week, repeats) for the plan-week `date` falls in, or
    (None, None, None) if it's outside every registered block.

    Week number counts from the block's anchor (see _block_anchors), pushed
    back 7 days per config.BLOCK_WEEK_REPEATS entry that has taken effect by
    `date` (see repeat_shift_days). If two blocks' ranges overlap (a block
    started early, before the previous one's plan ran out), the most
    recently started block wins -- starting it is the authoritative signal.
    """
    date = pd.Timestamp(date).normalize()
    for block, anchor, repeats in reversed(_block_anchors(sessions_df, registry)):
        days = (date - anchor - pd.Timedelta(days=repeat_shift_days(repeats, date))).days
        if days < 0:
            continue
        week = days // 7 + 1
        if week <= block.n_weeks:
            return block, int(week), repeats
    return None, None, None


def planned_session_types(block: BlockPlan, week: int) -> set:
    """Every session_type code any slot in that block-week prescribes."""
    return {
        code
        for session in block.weeks[week].values()
        if isinstance(session, dict)
        for code in session["session_types"]
    }


def _plan_for_week(
    block: BlockPlan,
    week: int,
    today: pd.Timestamp,
    e1rm_by_exercise: Optional[dict],
    repeats: Optional[list] = None,
) -> dict:
    result: dict = {
        "in_block": True,
        "block_key": block.key,
        "date": today,
        "week": week,
        "n_weeks": block.n_weeks,
        "is_deload": week == block.deload_week,
        "slot": WEEKDAY_SLOT[today.weekday()],
        "repeat_note": active_repeat_note(repeats, today),
        "week_plan": {
            slot: {
                "slot_name": block.slot_names[slot],
                "session_types": session["session_types"],
                "items": _resolve_items(session["items"], e1rm_by_exercise or {}),
            }
            for slot, session in block.weeks[week].items()
            if slot in block.slot_names
        },
    }
    return result


def resolve_todays_plan(
    sessions_df: pd.DataFrame,
    registry: dict,
    today: Optional[pd.Timestamp] = None,
    e1rm_by_exercise: Optional[dict] = None,
) -> dict:
    """
    Assemble the plan entry for `today` (defaults to now). `registry` is
    {block_key: (BlockPlan, fallback_start, repeats)} in chronological order
    -- later blocks' start dates are chained off earlier ones, see
    _block_anchors(). `repeats` is config.BLOCK_WEEK_REPEATS.get(block_key)
    (None/[] if that block has none). Which block/week `today` lands in is
    decided by locate_plan_week().

    Returns a dict always containing "in_block" and "date"; when "in_block"
    is True it also has "block_key", "week", "n_weeks", "is_deload", "slot"
    (today's scheduled slot by weekday, None on a rest day), "repeat_note" (a
    reason string if `today` falls within an active week-repeat, else None)
    and "week_plan": every session of the plan-week as {slot: {"slot_name",
    "session_types", "items"}}, so sessions can be previewed or done in a
    different order than the weekday template. %1RM-anchored items are
    resolved to concrete kg using `e1rm_by_exercise` (a {exercise:
    latest_e1rm_kg} lookup, e.g. built from ctx["strength_sections"]) --
    omit it to get the raw %/doc-reference text.

    Returns {"in_block": False, "date": today} if today falls in none of the
    registered blocks (e.g. no detailed plan written yet for the active
    block, or between blocks) -- callers fall back to a generic message.
    """
    today = pd.Timestamp(today or pd.Timestamp.now()).normalize()
    block, week, repeats = locate_plan_week(sessions_df, registry, today)
    if block is None:
        return {"in_block": False, "date": today}
    return _plan_for_week(block, week, today, e1rm_by_exercise, repeats)
