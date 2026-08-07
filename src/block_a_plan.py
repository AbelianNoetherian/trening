"""
Structured week-by-week session plan for Block A, transcribed by hand from
docs/block_a_plan.md (weight-room/jump/sprint prescriptions) and
docs/sprint_program.md Section 3 (weekly template / weekday -> slot mapping).

This is deliberately hand-maintained data, not a markdown parser: the plan
docs are explicit that gym loads and sprint volumes are "reference starting
points, not commandments" (RPE and bar speed decide the real number), so
there's nothing to gain from parsing the tables live. If block_a_plan.md
changes, update WEEKS here to match.

%1RM-anchored lifts (S1 gym contrast, S3 main lift, S3 upper maintenance)
are stored as PctLift, not a baked-in kg, and resolved against live e1RM
data (ctx["strength_sections"]) at render time via todays_plan()'s
e1rm_by_exercise argument -- so the actual kg shown tracks logged strength
progress instead of staying pinned to the numbers this doc had at write time.

Deviation from block_a_plan.md, by request: the doc alternates the S3 main
lift between trap bar deadlift (odd weeks) and box/back squat (even weeks),
with the S1 gym-contrast lift being "whichever lift you didn't do Thursday".
For this block that's overridden to a fixed split instead: S1 gym contrast
is always box_squat, S3 main lift is always back_squat, every week --
trap bar deadlift isn't programmed in Block A under this override.

Only Block A is covered. Blocks B/C/etc. have no detailed day-by-day plan
written yet -- todays_plan() returns in_block_a=False outside Block A's date
range so callers can fall back to a generic message.
"""

from typing import Optional

import pandas as pd

N_WEEKS = 7
DELOAD_WEEK = 4

# Monday=0 ... Sunday=6 (Python's date.weekday()), per sprint_program.md
# Section 3's weekly template. Wed/Sun are rest days (walks fine).
WEEKDAY_SLOT = {
    0: "S1",
    1: "S2",
    2: None,
    3: "S3",
    4: "S4",
    5: "S5",
    6: None,
}

SLOT_NAMES = {
    "S1": "S1 -- Speed + gym contrast (Mon)",
    "S2": "S2 -- Easy bike (Tue)",
    "S3": "S3 -- Gym heavy (Thu)",
    "S4": "S4 -- Speed / speed-endurance (Fri)",
    "S5": "S5 -- Explosive + bike (Sat)",
}

# --- %1RM resolution ------------------------------------------------------

# Doc-stated 1RMs (sprint_program.md intro: bench 120, ATG squat 140,
# deadlift 180, strict press 70 kg) -- used only when an exercise has no
# logged e1RM yet. box_squat has no doc-stated baseline (it's not one of the
# lifts named in the intro), so a missing box_squat e1RM falls through to a
# "log a set" placeholder instead of a guessed number.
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


# --- Static (non-%1RM) building blocks ------------------------------------

_CALF_TIB = (
    "Straight-leg calf raise 3x6-8, soleus iso holds 3x30-45s, tibialis raises 3x15-20."
)
_CALF_TIB_DELOAD = _CALF_TIB + " Deload week: ~60% volume (2 sets instead of 3)."
_CORE = "Pallof press + side plank row, 2-3 sets. Add band tension/hold time as it gets easy."
_UPPER_ODD = [PctLift("bench_press", 0.80, "3x4"), "weighted pull-up 3x5 @ +10-15 kg"]
_UPPER_EVEN = [PctLift("strict_press", 0.75, "3x3"), "row 3x8"]
_S2_NORMAL = "40-50 min Z1-Z2, conversational pace. No structure needed -- recovery/aerobic maintenance, not a stimulus."
_S2_DELOAD = "30 min Z1-Z2, conversational pace (deload week)."
_S5_BIKE_NORMAL = "20-30 min Z1-Z2 easy spin after the jumps/throws. If a sprint session was missed this week, swap for BIKE-P instead (8-10x10-15s max-effort starts vs heavy resistance, 2-3 min easy spin between)."
_S5_BIKE_DELOAD = "~15 min Z1-Z2 easy spin (deload, shorter)."


def _s1(sprint: str, lift_pct: float, jump: str) -> dict:
    return {
        "session_types": ["ACC-1", "ACC-H", "ACC-S"],
        "items": [
            ("Sprint", sprint),
            ("Gym contrast -- box squat", PctLift("box_squat", lift_pct, "3x3", 7)),
            ("Gym contrast -- jump", jump),
        ],
    }


def _s3(
    main_lift_pct: float, sets_reps: str, rpe, accessory: str, upper, calf_tib: str
) -> dict:
    return {
        "session_types": ["GYM-H"],
        "items": [
            (
                "Main lift -- back squat",
                PctLift("back_squat", main_lift_pct, sets_reps, rpe),
            ),
            ("Posterior chain accessory", accessory),
            ("Upper maintenance", upper),
            ("Calf/tib (constant, non-negotiable)", calf_tib),
            ("Core", _CORE),
        ],
    }


def _s4(sprint: str) -> dict:
    return {"session_types": ["ACC-1", "ACC-H", "ACC-S"], "items": [("Sprint", sprint)]}


def _s5(jump: str, tbjs: str, throws: str, bike: str) -> dict:
    return {
        "session_types": ["GYM-E"],
        "items": [
            ("Jump progression", jump),
            ("Trap bar jump squat", tbjs),
            ("Throws", throws),
            ("Bike", bike),
        ],
    }


WEEKS = {
    1: {
        "theme": "Reintroduce load",
        "S1": _s1(
            "ACC-1: 6x20 m, standing + 3-point starts mixed", 0.70, "3x3 broad jump"
        ),
        "S2": {"session_types": ["BIKE-Z"], "items": [("Easy bike", _S2_NORMAL)]},
        "S3": _s3(
            0.85,
            "3x3",
            8,
            "Hip thrust 3x8, start ~100-110 kg, RPE 7.",
            _UPPER_ODD,
            _CALF_TIB,
        ),
        "S4": _s4("ACC-H: 6x30 m hill (moderate section) @ RPE 8"),
        "S5": _s5(
            "Box jump 75 cm, 4x3.",
            "4x3 @ ~25% DL est. (~45 kg), max bar speed.",
            "Rotational MB throw 3x5.",
            _S5_BIKE_NORMAL,
        ),
    },
    2: {
        "theme": "Build",
        "S1": _s1("ACC-1: 6-8x20-30 m, add push-up starts", 0.72, "3x3 box jump"),
        "S2": {"session_types": ["BIKE-Z"], "items": [("Easy bike", _S2_NORMAL)]},
        "S3": _s3(
            0.78,
            "4x4",
            "7-8",
            "Nordic curl (band-assisted) 3x5, heavy band, 3-4s controlled eccentric.",
            _UPPER_EVEN,
            _CALF_TIB,
        ),
        "S4": _s4("ACC-S: 5x15 m heavy sled march + 4x20 m light sled + 3x20 m free"),
        "S5": _s5(
            "Box jump + broad jump: 4x4 boxes + 3x4 broad.",
            "4x3 @ ~45 kg.",
            "Overhead MB throw 3x5.",
            _S5_BIKE_NORMAL,
        ),
    },
    3: {
        "theme": "Peak (pre-deload)",
        "S1": _s1("ACC-1: 8x30 m, full intent", 0.75, "3x3 broad jump"),
        "S2": {"session_types": ["BIKE-Z"], "items": [("Easy bike", _S2_NORMAL)]},
        "S3": _s3(
            0.82,
            "4x3",
            8,
            "RDL 3x8, start ~110-120 kg, RPE 7.",
            _UPPER_ODD,
            _CALF_TIB,
        ),
        "S4": _s4("ACC-H: 8x30 m hill, best quality so far"),
        "S5": _s5(
            "Low hurdle hops (~30 cm), 4x4.",
            "4x3 @ ~50 kg.",
            "Rotational MB throw 3x5.",
            _S5_BIKE_NORMAL,
        ),
    },
    4: {
        "theme": "Deload + test",
        "S1": {
            "session_types": ["KPI-TEST"],
            "items": [
                (
                    "KPI test (fresh, standardized warm-up)",
                    "1) 3x30 m standing start  2) 2x flying 30 m (30 m build + 30 m timed)  "
                    "3) 3x standing long jump  4) 3x CMJ  5) Log bodyweight. "
                    "Log every value with timing method (video240 recommended).",
                ),
                ("Gym contrast", "Skip -- testing day."),
            ],
        },
        "S2": {"session_types": ["BIKE-Z"], "items": [("Easy bike", _S2_DELOAD)]},
        "S3": _s3(
            0.65,
            "3x3",
            6,
            "Hip thrust (deload) 2x8, light, RPE 5-6.",
            _UPPER_EVEN,
            _CALF_TIB_DELOAD,
        ),
        "S4": {
            "session_types": [],
            "items": [
                (
                    "Sprint",
                    "No separate S4 volume -- easy grass strides only if you want to "
                    "move, otherwise rest.",
                )
            ],
        },
        "S5": _s5(
            "Light box jumps only (deload): 3x3 @ 75 cm, speed-focus only.",
            "3x3 light, speed-focus only.",
            "Skip.",
            _S5_BIKE_DELOAD,
        ),
    },
    5: {
        "theme": "Resume, above wk3",
        "S1": _s1("ACC-1: 8x30 m, mixed starts", 0.75, "3x3 box jump"),
        "S2": {"session_types": ["BIKE-Z"], "items": [("Easy bike", _S2_NORMAL)]},
        "S3": _s3(
            0.80,
            "4x4",
            "7-8",
            "Weighted step-up 3x6-8/leg, knee-to-mid-thigh box, moderate DBs.",
            _UPPER_ODD,
            _CALF_TIB,
        ),
        "S4": _s4("ACC-S: 4x20 m light sled + 4x20 m free"),
        "S5": _s5(
            "Hurdle hops (~35-40 cm), 4x4.",
            "4x3 @ ~50 kg.",
            "Overhead MB throw 3x5.",
            _S5_BIKE_NORMAL,
        ),
    },
    6: {
        "theme": "Build",
        "S1": _s1(
            "ACC-1: 6x35 m -- first reps bridging toward Block B's longer accel work",
            0.78,
            "3x3 broad jump",
        ),
        "S2": {"session_types": ["BIKE-Z"], "items": [("Easy bike", _S2_NORMAL)]},
        "S3": _s3(
            0.85,
            "3x3",
            8,
            "RDL 3x8, progress ~5 kg from wk3 if quality holds.",
            _UPPER_EVEN,
            _CALF_TIB,
        ),
        "S4": _s4("ACC-H: 6x40 m hill"),
        "S5": _s5(
            "Broad jump emphasis, chase a real number: 3x3 max-effort broad jump.",
            "4x3 @ ~55 kg.",
            "Rotational MB throw 3x5.",
            _S5_BIKE_NORMAL,
        ),
    },
    7: {
        "theme": "Peak (block close)",
        "S1": _s1("ACC-1: 6x40 m, best quality of the block", 0.80, "3x3 box jump"),
        "S2": {"session_types": ["BIKE-Z"], "items": [("Easy bike", _S2_NORMAL)]},
        "S3": _s3(
            0.88,
            "3x2",
            8,
            "Nordic curl 3x6, lighter band than wk2 or partial ROM.",
            _UPPER_ODD,
            _CALF_TIB,
        ),
        "S4": _s4("ACC-H 4x40 m + 2x20 m free track accel"),
        "S5": _s5(
            "Hurdle hops + broad jump combo, 3x3 each.",
            "3x3 @ ~55 kg.",
            "Overhead MB throw 3x5.",
            _S5_BIKE_NORMAL,
        ),
    },
}


def block_a_week_number(
    sessions_df: pd.DataFrame, today: pd.Timestamp, fallback_start: Optional[str] = None
) -> Optional[int]:
    """
    Which Block A week (1-7) `today` falls in.

    Anchors week 1 to the Monday of the ISO week containing the earliest
    sessions.csv row logged with block == "A" -- the logged block is the
    authoritative source (see config.BLOCK_CALENDAR's docstring), so this
    self-corrects if Block A actually starts later/earlier than the rough
    calendar guess. Falls back to `fallback_start` (config.BLOCK_CALENDAR's
    "A" entry) only when no "A" session has been logged yet. Returns None if
    today is before the anchor week or beyond week 7.
    """
    a_dates = sessions_df.loc[sessions_df["block"] == "A", "date"].dropna()
    if not a_dates.empty:
        anchor = a_dates.min().normalize()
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
    return int(week) if week <= N_WEEKS else None


def todays_plan(
    sessions_df: pd.DataFrame,
    today: Optional[pd.Timestamp] = None,
    fallback_start: Optional[str] = None,
    e1rm_by_exercise: Optional[dict] = None,
) -> dict:
    """
    Assemble the Block A plan entry for `today` (defaults to now).

    Returns a dict always containing "in_block_a" and "date"; when
    in_block_a is True it also has "week", "is_deload", "slot" (None on a
    rest day) and, on a training day, "slot_name" and "plan". %1RM-anchored
    items in "plan" are resolved to concrete kg using `e1rm_by_exercise`
    (a {exercise: latest_e1rm_kg} lookup, e.g. built from
    ctx["strength_sections"]) -- omit it to get the raw %/doc-reference text.
    """
    today = pd.Timestamp(today or pd.Timestamp.now()).normalize()
    week = block_a_week_number(sessions_df, today, fallback_start)
    result: dict = {"in_block_a": week is not None, "date": today}
    if week is None:
        return result

    slot = WEEKDAY_SLOT[today.weekday()]
    result.update({"week": week, "is_deload": week == DELOAD_WEEK, "slot": slot})
    if slot is not None:
        session = WEEKS[week][slot]
        result["slot_name"] = SLOT_NAMES[slot]
        result["plan"] = {
            "session_types": session["session_types"],
            "items": _resolve_items(session["items"], e1rm_by_exercise or {}),
        }
    return result
