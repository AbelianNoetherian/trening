"""
Block D's week-by-week data -- intensification and power, front-squat
block, 7 weeks from 11 Jan 2027 (dates move with config.BLOCK_WEEK_REPEATS).
Block C/D content from training_plan_update_blocks_C_D.md, 13 Nov 2026
(Sections 3-7). Engine lives in block_plan.py; the Gneist layout,
guardrails, fallbacks and shared trunk/calf-tib/Nordic text live in
plan_common.py.

- Weekly layout: Gneist, as in Block C.
- Week 1 is deload + KPI test; week 5 is a deload with an optional indoor
  60 m race (config.BLOCK_D_INDOOR_RACE), or the KPI battery if there's no
  meet -- both weeks count as test weeks.
- Front squat replaces back squat as the squat pattern; trap bar deadlift
  stays as a fast secondary lift (bar speed, every rep fast). Front squat
  has no history, so its 1RM is seeded at 80% of back squat's e1RM
  (block_plan.SEEDED_1RM) and week 1 is a calibration session.
- Back squat isn't trained unless config.BLOCK_D_BACK_SQUAT_TOP_DOUBLE is
  set (one double @ RPE 7 before the front squats in weeks 2/4/6).
- Trunk: Block C's phases, with a single-arm overhead carry instead of the
  suitcase carry in weeks 2-4, long-lever Copenhagen planks with top-leg
  movement, and an ab-wheel rollout instead of the dead bug.
"""

import config
from block_plan import BlockPlan, PctLift
from plan_common import (
    CALF_TIB,
    CALF_TIB_DELOAD,
    FALLBACK_A_DELOAD,
    GNEIST_LAYOUT,
    MONDAY_NOTE,
    NIGGLE_GATE,
    REP_CAP_GENERAL,
    S2_WINTER,
    S2_WINTER_DELOAD,
    SUNDAY_LOGGING,
    TRUNK_A_PHASES,
    TRUNK_B_PHASES,
    TRUNK_SUFFIX,
    group_session,
    nordic,
    optional_starts,
)

N_WEEKS = 7
DELOAD_WEEKS = {1, 5}
TEST_WEEKS = {1, 5}

_POGOS = {2: "2x15", 3: "3x15", 4: "3x15", 6: "3x15", 7: "3x15"}

_FALLBACK_A_BUILD = (
    "4 block starts x 30 m (timed) -> 3x flying 20 m (30-40 m build) -> 2-3x60 m from "
    "blocks @ 95-98%, full rest (5-8 min)."
)

_CALF_TIB_D = CALF_TIB + (
    " Watch the right calf: drop to 2 sets if it's tender the next morning."
)
_UPPER_ODD = [PctLift("strict_press", 0.75, "3x5"), "weighted pull-up 3x5"]
_UPPER_EVEN = [PctLift("bench_press", 0.70, "3x6"), "row 3x8"]

_COPENHAGEN = "Copenhagen side plank, long lever with top-leg movement"
_TRUNK_A = {
    "deload": TRUNK_A_PHASES["deload"],
    "early": (
        f"Pallof press split stance, 2 s hold, 3x8/side; {_COPENHAGEN}, 3x20 s/side; "
        "single-arm overhead carry 2x20 m/side (overhead_carry)."
    ),
    "peak": (
        f"Pallof press 3x8/side, step-out or heavier; {_COPENHAGEN}, 3x20-30 s/side; "
        "single-arm overhead carry 2x20 m/side (overhead_carry)."
    ),
    "late": (
        f"Pallof press 3x8/side, step-out or heavier; {_COPENHAGEN}, 3x20-30 s/side; "
        "suitcase carry 3x20-30 m/side @ ~36-40 kg."
    ),
}
_TRUNK_B = {
    "deload": TRUNK_B_PHASES["deload"],
    "early": "Side plank row 3x8/side; cable chop 3x8/side; ab-wheel rollout 3x6-8 (ab_wheel).",
    "peak": (
        "Side plank row 3x10/side; cable chop 3x8/side, add load; ab-wheel rollout "
        "3x6-8 (ab_wheel)."
    ),
}
_TRUNK_B["late"] = _TRUNK_B["peak"]
_TRUNK_PHASE = {1: "deload", 2: "early", 3: "early", 4: "peak", 5: "deload", 6: "late", 7: "late"}

_JUMPS_EARLY = (
    "Depth jumps from 30 cm 3x3 -- only if the next-morning shin score was 0 throughout "
    "Block C; otherwise depth drops (20-30 cm, stick) 3x3. Then single-leg hops "
    "3x4/leg (single_leg_hop) + speed bounds 3x20 m (speed_bound)."
)
_JUMPS_LATE = "Single-leg hops 3x4/leg (single_leg_hop) + speed bounds 3x20 m (speed_bound)."
_TBJS = "4x3 @ ~25-30% trap bar DL 1RM, max intent. Log in strength_sets with load_kg."
_THROWS = (
    "Lighter and faster, 3-4 kg: rotational scoop toss 3x5/side (scoop_toss) + "
    "overhead throw 3x5."
)
_TRAP_BAR_RULE = "Every rep fast. If a rep slows visibly, end the set."
_SUNDAY_NOTES = (
    "Order: jumps -> throws -> front squat -> trap bar DL (fast) -> RDL -> trunk A."
)
_NORDIC_BUILD = (
    "3x3-5 with minimal assist (once 3 unassisted reps are controlled, switch to full "
    "Nordics 2x3)"
)


def _trunk_a(week: int) -> str:
    return _TRUNK_A[_TRUNK_PHASE[week]] + TRUNK_SUFFIX


def _trunk_b(week: int) -> str:
    return _TRUNK_B[_TRUNK_PHASE[week]] + TRUNK_SUFFIX


def _race_item() -> tuple:
    if config.BLOCK_D_INDOOR_RACE:
        return (
            "Indoor 60 m race",
            f"{config.BLOCK_D_INDOOR_RACE}. Race instead of the KPI battery; run the "
            "battery only if the race falls through.",
        )
    return (
        "Indoor 60 m race",
        "No local indoor meet set (config.BLOCK_D_INDOOR_RACE) -- run the KPI battery "
        "this week instead. Ask the coaches about February meets.",
    )


def _thursday(week: int) -> dict:
    deload = week in DELOAD_WEEKS
    return group_session(
        pogos=_POGOS.get(week),
        rep_cap=REP_CAP_GENERAL,
        fallback_a=[("Sprint", FALLBACK_A_DELOAD if deload else _FALLBACK_A_BUILD)],
        deload=deload,
        test=week in TEST_WEEKS,
        extra=[_race_item()] if week == 5 else (),
    )


def _sunday(week: int, *, front_squat: PctLift, tbdl: PctLift, rdl: str) -> dict:
    deload = week in DELOAD_WEEKS
    items = [("Logging", SUNDAY_LOGGING)]
    if week == 1:
        items.append(
            (
                "Test fallback",
                "If the battery wasn't timed on Thursday, run it here instead of this "
                "session (see Thursday's KPI test battery).",
            )
        )
    items += [
        ("Jumps", "Light hops only." if deload else (_JUMPS_EARLY if week <= 4 else _JUMPS_LATE)),
        ("Trap bar jump squat", "Skip." if deload else _TBJS),
        ("Throws", "Skip." if deload else _THROWS),
    ]
    if config.BLOCK_D_BACK_SQUAT_TOP_DOUBLE and week in (2, 4, 6):
        items.append(
            ("Back squat (top double)", "Work up to one double @ RPE 7 before the front squats.")
        )
    items += [
        ("Front squat (primary)", front_squat),
        ("Trap bar deadlift (secondary, bar speed)", tbdl),
        ("Trap bar rule", _TRAP_BAR_RULE),
        ("RDL", rdl),
        ("Trunk block A", _trunk_a(week)),
        ("Session notes", _SUNDAY_NOTES),
        ("Niggle gate", NIGGLE_GATE),
    ]
    if week == 2 and not config.BLOCK_D_BACK_SQUAT_TOP_DOUBLE:
        items.append(
            (
                "Back squat",
                "Not trained this block -- it returns in Block E. Setting "
                "config.BLOCK_D_BACK_SQUAT_TOP_DOUBLE adds a top double in weeks 2/4/6.",
            )
        )
    return {"session_types": ["GYM-E", "GYM-H"], "items": items}


def _monday(week: int) -> dict:
    deload = week in DELOAD_WEEKS
    return {
        "session_types": ["GYM-U"],
        "items": [
            ("Nordics (main dose)", nordic("2x3" if deload else _NORDIC_BUILD)),
            (
                "Single-leg 45deg back extension",
                "2x6/leg, light." if deload else "3x6/leg, loaded.",
            ),
            ("Upper", _UPPER_ODD if week % 2 else _UPPER_EVEN),
            ("Calf/tib (constant, non-negotiable)", CALF_TIB_DELOAD if deload else _CALF_TIB_D),
            ("Trunk block B", _trunk_b(week)),
            ("Note", MONDAY_NOTE),
        ],
    }


def _tuesday(week: int) -> dict:
    text = S2_WINTER_DELOAD if week in DELOAD_WEEKS else S2_WINTER
    return {"session_types": ["BIKE-Z"], "items": [("Easy bike", text)]}


def _saturday(week: int) -> dict:
    note = {
        1: "Test week: if the battery moved to Sunday, skip this so you're fresh.",
        5: "Race/test week: skip if the race or test is this weekend.",
    }.get(week, "")
    return optional_starts(
        pogos=_POGOS.get(week), nordic_light=week not in DELOAD_WEEKS, note=note
    )


def _week(week: int, theme: str, front_squat: PctLift, tbdl: PctLift, rdl: str) -> dict:
    return {
        "theme": theme,
        "S1": _thursday(week),
        "S2": _tuesday(week),
        "S3": _sunday(week, front_squat=front_squat, tbdl=tbdl, rdl=rdl),
        "S4": _saturday(week),
        "S5": _monday(week),
    }


WEEKS = {
    1: _week(
        1,
        "Deload + KPI test",
        PctLift(
            "front_squat",
            0.80,
            "1x3",
            6,
            note=(
                "calibration: a starting estimate -- work up to a true triple @ RPE 6, "
                "then 2x3 at that load; the e1RM re-seeds from what you log"
            ),
        ),
        PctLift("trap_bar_deadlift", 0.65, "3x2"),
        "2x6, light.",
    ),
    2: _week(
        2,
        "Build",
        PctLift("front_squat", 0.75, "4x4", 7),
        PctLift("trap_bar_deadlift", 0.70, "4x2", note="max speed"),
        "3x6, RPE 6.",
    ),
    3: _week(
        3,
        "Build",
        PctLift("front_squat", 0.80, "4x3", "7-8"),
        PctLift("trap_bar_deadlift", 0.72, "4x2"),
        "3x6, +2.5-5 kg.",
    ),
    4: _week(
        4,
        "Peak",
        PctLift("front_squat", 0.83, "4x3", 8),
        PctLift("trap_bar_deadlift", 0.75, "4x2"),
        "3x5, +2.5 kg.",
    ),
    5: _week(
        5,
        "Deload / optional indoor 60 m race",
        PctLift("front_squat", 0.70, "3x2", note="or skip in race week"),
        PctLift("trap_bar_deadlift", 0.65, "3x2"),
        "Skip.",
    ),
    6: _week(
        6,
        "Build",
        PctLift("front_squat", 0.86, "4x2", 8),
        PctLift("trap_bar_deadlift", 0.75, "3x2"),
        "3x5.",
    ),
    7: _week(
        7,
        "Peak (block close) -- Block E opens with a test",
        PctLift("front_squat", 0.89, "3x2", 8, note="88-90%"),
        PctLift("trap_bar_deadlift", 0.75, "3x2"),
        "2x5, RPE <=7.",
    ),
}

BLOCK_D = BlockPlan(
    key="D",
    n_weeks=N_WEEKS,
    weeks=WEEKS,
    layout=GNEIST_LAYOUT,
    deload_weeks=DELOAD_WEEKS,
    test_weeks=TEST_WEEKS,
)
