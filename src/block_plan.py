"""
Generic engine for hand-transcribed, week-by-week block plans. Holds no
block-specific data itself -- each block (block_a_data.py, block_b_data.py,
...) supplies its own WEEKS, Layout and deload/test weeks as a BlockPlan,
built from its own plan doc. This module only knows how to resolve
%1RM-anchored prescriptions against live e1RM data and figure out which
block/week/slot "today" falls in.

A Layout maps weekdays to slot keys and names the slots. Slot keys (S1-S5)
are only positions in a block's week: the same key means a different
session in different layouts (Block A's S1 is Monday speed, the Gneist
layout's S1 is the Thursday group session), so analytics group by
session_type, never by slot. A block can switch layout from a given week
(layout_from_week) -- week-based rather than date-based, so a repeat week
moves the switch along with everything else.

A session dict may also carry "external": True (a coach-run session: its
items are the personal guardrails, not a prescription) and "fallback": a
list of (label, items) variants to use when the main session can't happen.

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

from dataclasses import dataclass, field
from typing import Optional

import pandas as pd

# Monday=0 ... Sunday=6 (Python's date.weekday()), per sprint_program.md
# Section 3's weekly template -- the default layout (Blocks A and B up to
# B week 5). Wed/Sun are rest days (walks fine).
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
class Layout:
    """
    Which slot each weekday holds ({weekday: slot or None}), each slot's
    display name, and optional notes for slotless days ({weekday: text}).
    """

    slot_names: dict
    weekday_slots: dict = field(default_factory=lambda: dict(WEEKDAY_SLOT))
    rest_days: dict = field(default_factory=dict)


def _as_weeks(value) -> frozenset:
    return frozenset([value]) if isinstance(value, int) else frozenset(value)


@dataclass(frozen=True)
class BlockPlan:
    """
    One block's data: `weeks` is {week_number: {slot: session_dict}}, where
    a session_dict is {"session_types": [...], "items": [(label, detail), ...]}
    plus optional "external"/"fallback" keys (see the module docstring);
    detail may be a PctLift, a plain string, or a list mixing both -- see
    _resolve_detail. `layout` applies from week 1; `layout_from_week`
    ({week: Layout}) switches layout from that week on. `deload_weeks` and
    `test_weeks` accept a single int or any collection of week numbers.
    `start_date` pins an unlogged block to that date's Monday instead of
    chaining it off the block before it (a new season with a set start).
    """

    key: str
    n_weeks: int
    weeks: dict
    layout: Layout
    deload_weeks: int | set | frozenset = frozenset()
    test_weeks: int | set | frozenset = frozenset()
    layout_from_week: dict = field(default_factory=dict)
    start_date: Optional[str] = None

    def __post_init__(self):
        for name in ("deload_weeks", "test_weeks"):
            object.__setattr__(self, name, _as_weeks(getattr(self, name)))

    def is_deload(self, week: int) -> bool:
        return week in _as_weeks(self.deload_weeks)

    def is_test(self, week: int) -> bool:
        return week in _as_weeks(self.test_weeks)

    def layout_for(self, week: int) -> Layout:
        layout = self.layout
        for start in sorted(self.layout_from_week):
            if week >= start:
                layout = self.layout_from_week[start]
        return layout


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

# Lifts with no history of their own, seeded from a related lift's 1RM until
# the first logged set takes over: {exercise: (base_exercise, factor)}.
SEEDED_1RM = {
    "front_squat": ("back_squat", 0.80),
}

_ROUND_KG = 2.5


def _round_to(value: float, increment: float = _ROUND_KG) -> float:
    return round(value / increment) * increment


def _lookup_1rm(exercise: str, e1rm_by_exercise: dict) -> tuple:
    """(1RM kg, source text) from logged e1RM, a seed, or the doc reference."""
    e1rm = e1rm_by_exercise.get(exercise)
    if e1rm is not None:
        return e1rm, f"e1RM ({e1rm:.1f} kg)"
    if exercise in SEEDED_1RM:
        base, factor = SEEDED_1RM[exercise]
        base_kg, _ = _lookup_1rm(base, e1rm_by_exercise)
        if base_kg is not None:
            seeded = factor * base_kg
            return seeded, (
                f"seeded 1RM ({seeded:.1f} kg = {factor:.0%} of {base}'s {base_kg:.1f} kg), "
                f"no {exercise} logged yet -- calibrate it in the first session"
            )
    fallback = FALLBACK_1RM_KG.get(exercise)
    if fallback is not None:
        return fallback, f"doc-reference 1RM ({fallback:.1f} kg), no e1RM logged yet"
    return None, None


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
        e1rm, source = _lookup_1rm(self.exercise, e1rm_by_exercise or {})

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
    The exception is a block with its own BlockPlan.start_date, which holds
    until that block has logged sessions; the blocks after it chain as usual.
    """
    anchors = []
    prev_end = None
    for key, (block, fallback_start, repeats) in registry.items():
        logged = sessions_df.loc[sessions_df["block"] == key, "date"].dropna()
        if not logged.empty:
            anchor = _monday_of(logged.min())
        elif block.start_date is not None:
            anchor = _monday_of(block.start_date)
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


def _resolve_session(slot: str, session: dict, layout: Layout, e1rm: dict) -> dict:
    return {
        "slot_name": layout.slot_names[slot],
        "weekday": next((d for d, s in layout.weekday_slots.items() if s == slot), None),
        "session_types": session["session_types"],
        "items": _resolve_items(session["items"], e1rm),
        "external": bool(session.get("external", False)),
        "fallback": [
            (label, _resolve_items(items, e1rm))
            for label, items in session.get("fallback", [])
        ],
    }


def _plan_for_week(
    block: BlockPlan,
    week: int,
    today: pd.Timestamp,
    e1rm_by_exercise: Optional[dict],
    repeats: Optional[list] = None,
    slot_overrides: Optional[dict] = None,
) -> dict:
    layout = block.layout_for(week)
    weekday = today.weekday()
    sessions = {
        slot: session
        for slot, session in block.weeks[week].items()
        if slot in layout.slot_names
    }
    # Chronological (Mon-Sun) order for the session picker.
    ordered = [s for _, s in sorted(layout.weekday_slots.items()) if s in sessions]
    ordered += [s for s in sessions if s not in ordered]

    result: dict = {
        "in_block": True,
        "block_key": block.key,
        "date": today,
        "week": week,
        "n_weeks": block.n_weeks,
        "theme": block.weeks[week].get("theme"),
        "is_deload": block.is_deload(week),
        "is_test": block.is_test(week),
        "slot": layout.weekday_slots.get(weekday),
        "slot_override_reason": None,
        "rest_day_note": None,
        "repeat_note": active_repeat_note(repeats, today),
        "week_plan": {
            slot: _resolve_session(slot, sessions[slot], layout, e1rm_by_exercise or {})
            for slot in ordered
        },
    }
    override = (slot_overrides or {}).get(str(today.date()))
    if override is not None:
        result["slot"] = override.get("slot")
        result["slot_override_reason"] = override.get("reason") or "config.SLOT_OVERRIDES"
    if result["slot"] is None:
        result["rest_day_note"] = layout.rest_days.get(weekday)
    return result


def resolve_todays_plan(
    sessions_df: pd.DataFrame,
    registry: dict,
    today: Optional[pd.Timestamp] = None,
    e1rm_by_exercise: Optional[dict] = None,
    slot_overrides: Optional[dict] = None,
) -> dict:
    """
    Assemble the plan entry for `today` (defaults to now). `registry` is
    {block_key: (BlockPlan, fallback_start, repeats)} in chronological order
    -- later blocks' start dates are chained off earlier ones, see
    _block_anchors(). `repeats` is config.BLOCK_WEEK_REPEATS.get(block_key)
    (None/[] if that block has none). Which block/week `today` lands in is
    decided by locate_plan_week(); `slot_overrides` (config.SLOT_OVERRIDES)
    can move which slot is scheduled on a given date.

    Returns a dict always containing "in_block" and "date"; when "in_block"
    is True it also has "block_key", "week", "n_weeks", "theme", "is_deload",
    "is_test", "slot" (today's scheduled slot, None on a rest day),
    "slot_override_reason", "rest_day_note" (the layout's note for a slotless
    day), "repeat_note" (a reason string if `today` falls within an active
    week-repeat, else None) and "week_plan": every session of the plan-week,
    Mon-Sun order, as {slot: {"slot_name", "session_types", "items",
    "external", "fallback"}}, so sessions can be previewed or done in a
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
    return _plan_for_week(block, week, today, e1rm_by_exercise, repeats, slot_overrides)
