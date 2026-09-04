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


def block_week_number(
    sessions_df: pd.DataFrame,
    today: pd.Timestamp,
    block_key: str,
    n_weeks: int,
    fallback_start: Optional[str] = None,
) -> Optional[int]:
    """
    Which week (1-n_weeks) of block `block_key` `today` falls in.

    Anchors week 1 to the Monday of the ISO week containing the earliest
    sessions.csv row logged with that block key -- the logged block is the
    authoritative source (see config.BLOCK_CALENDAR's docstring), so this
    self-corrects if a block actually starts later/earlier than the rough
    calendar guess. Falls back to `fallback_start` (config.BLOCK_CALENDAR's
    entry for this key) only when no session with this block has been
    logged yet. Returns None if today is before the anchor week or beyond
    week n_weeks.
    """
    block_dates = sessions_df.loc[sessions_df["block"] == block_key, "date"].dropna()
    if not block_dates.empty:
        anchor = block_dates.min().normalize()
    elif fallback_start is not None:
        anchor = pd.Timestamp(fallback_start)
    else:
        return None

    anchor -= pd.Timedelta(days=anchor.weekday())  # snap back to that week's Monday
    today = pd.Timestamp(today).normalize()
    days = (today - anchor).days
    if days < 0:
        return None
    week = days // 7 + 1
    return int(week) if week <= n_weeks else None


def _plan_for_week(
    block: BlockPlan,
    week: int,
    today: pd.Timestamp,
    e1rm_by_exercise: Optional[dict],
) -> dict:
    result: dict = {
        "in_block": True,
        "block_key": block.key,
        "date": today,
        "week": week,
        "n_weeks": block.n_weeks,
        "is_deload": week == block.deload_week,
        "slot": WEEKDAY_SLOT[today.weekday()],
    }
    slot = result["slot"]
    if slot is not None:
        session = block.weeks[week][slot]
        result["slot_name"] = block.slot_names[slot]
        result["plan"] = {
            "session_types": session["session_types"],
            "items": _resolve_items(session["items"], e1rm_by_exercise or {}),
        }
    return result


def resolve_todays_plan(
    sessions_df: pd.DataFrame,
    registry: dict,
    today: Optional[pd.Timestamp] = None,
    e1rm_by_exercise: Optional[dict] = None,
) -> dict:
    """
    Assemble the plan entry for `today` (defaults to now), trying each
    registered block in turn -- `registry` is {block_key: (BlockPlan,
    fallback_start)}, tried in the dict's iteration order (insertion order
    in Python, so register blocks chronologically). The first block whose
    date-anchored week range contains `today` wins; blocks aren't expected
    to overlap, but insertion order still makes the pick deterministic.

    Returns a dict always containing "in_block" and "date"; when "in_block"
    is True it also has "block_key", "week", "n_weeks", "is_deload", "slot"
    (None on a rest day) and, on a training day, "slot_name" and "plan".
    %1RM-anchored items in "plan" are resolved to concrete kg using
    `e1rm_by_exercise` (a {exercise: latest_e1rm_kg} lookup, e.g. built from
    ctx["strength_sections"]) -- omit it to get the raw %/doc-reference text.

    Returns {"in_block": False, "date": today} if today falls in none of the
    registered blocks (e.g. no detailed plan written yet for the active
    block, or between blocks) -- callers fall back to a generic message.
    """
    today = pd.Timestamp(today or pd.Timestamp.now()).normalize()
    for block_key, (block, fallback_start) in registry.items():
        week = block_week_number(
            sessions_df, today, block_key, block.n_weeks, fallback_start
        )
        if week is not None:
            return _plan_for_week(block, week, today, e1rm_by_exercise)
    return {"in_block": False, "date": today}
