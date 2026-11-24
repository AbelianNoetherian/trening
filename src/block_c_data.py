"""
Block C's week-by-week data -- strength accumulation, hinge emphasis, 7
weeks from 23 Nov 2026 (dates move with config.BLOCK_WEEK_REPEATS).
Block C/D content from training_plan_update_blocks_C_D.md, 13 Nov 2026
(Sections 3-7). Engine lives in block_plan.py; the Gneist layout,
guardrails, fallbacks and the reused Block B trunk/calf-tib/Nordic text
live in plan_common.py.

- Weekly layout: Gneist (Thu group sprint session = S1, Sun strength +
  power = S3, Mon upper + posterior chain = S5, Tue bike = S2, optional Sat
  starts = S4). The Thursday session is external: the app shows the
  personal guardrails plus Fallback A/B instead of a sprint prescription.
- Week 1 is deload + KPI test (the test Block B never got); week 5 is the
  Christmas deload, with home/fallback versions.
- Trap bar deadlift is the primary lift, back squat a lower-volume
  secondary; both %1RM against tracked e1RM (PctLift), as are strict press
  and bench. Rear-foot-elevated split squat and back extension are new and
  start with a calibration session (plain text, no %).
- Box squat contrast and the PAP primer are retired for the winter.
- Christmas-week fallback order follows config.GNEIST_TRACK_ACCESS_OVER_CHRISTMAS.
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
    REP_CAP_EARLY,
    REP_CAP_GENERAL,
    S2_WINTER,
    S2_WINTER_DELOAD,
    SUNDAY_LOGGING,
    TRUNK_A_PHASES,
    TRUNK_B_PHASES,
    TRUNK_SUFFIX,
    WINTER_TRUNK_PHASE,
    group_session,
    nordic,
    optional_starts,
)

N_WEEKS = 7
DELOAD_WEEKS = {1, 5}
TEST_WEEKS = {1}

_POGOS = {2: "2x10", 3: "2x15", 4: "3x15", 6: "3x15", 7: "3x15"}

_FALLBACK_A_BUILD = (
    "4-6 block or 3-point starts x 20 m (~90%, 2-3 min rest) -> 4-5x60 m from a ~2 m "
    "rolling start @ ~95%, 4-5 min rest. If 5 reps: sets of 3 + 2 with 8 min between "
    "sets."
)

_CALF_TIB_C = CALF_TIB + (
    " Watch the right calf (tightness in Nov): drop to 2 sets if it's tender the next "
    "morning."
)
_UPPER_ODD = [PctLift("btn_push_press", 0.75, "3x3"), "weighted pull-up 3x5"]
_UPPER_EVEN = [PctLift("bench_press", 0.70, "3x6"), "row 3x8"]
_CONTRAST = "2 broad jumps ~60-90 s after each trap bar set."
_SUNDAY_NOTES = (
    "Order: jumps -> throws -> trap bar DL (with contrast jumps) -> back squat -> RFE "
    "split squat -> optional hip thrust -> trunk A. Ground-contact budget <= ~50 "
    "contacts (Thursday already brings a lot). No separate RDL this block: the trap "
    "bar plus Monday's back extensions cover the hinge."
)


def _trunk_a(week: int) -> str:
    return TRUNK_A_PHASES[WINTER_TRUNK_PHASE[week]] + TRUNK_SUFFIX


def _trunk_b(week: int) -> str:
    return TRUNK_B_PHASES[WINTER_TRUNK_PHASE[week]] + TRUNK_SUFFIX


def _thursday(week: int) -> dict:
    christmas = week in (5, 6)
    fallback_b_first = christmas and config.GNEIST_TRACK_ACCESS_OVER_CHRISTMAS is False
    extra = []
    if christmas and config.GNEIST_TRACK_ACCESS_OVER_CHRISTMAS is None:
        extra.append(
            (
                "Christmas hours",
                "Check Gneist's Christmas/New Year hours and whether the indoor straight "
                "is open to members, then set config.GNEIST_TRACK_ACCESS_OVER_CHRISTMAS.",
            )
        )
    return group_session(
        pogos=_POGOS.get(week),
        rep_cap=REP_CAP_EARLY if week <= 4 else REP_CAP_GENERAL,
        fallback_a=[
            (
                "Sprint",
                FALLBACK_A_DELOAD if week in DELOAD_WEEKS else _FALLBACK_A_BUILD,
            )
        ],
        deload=week in DELOAD_WEEKS,
        test=week in TEST_WEEKS,
        fallback_b_first=fallback_b_first,
        extra=extra,
    )


def _sunday(
    week: int,
    *,
    jumps: str,
    tbjs: str,
    throws: str,
    tbdl: PctLift,
    back_squat,
    rfe: str,
    hip_thrust: bool = False,
    session_types=("GYM-E", "GYM-H"),
    extra=(),
) -> dict:
    items = [
        ("Logging", SUNDAY_LOGGING),
        *extra,
        ("Jumps", jumps),
        ("Trap bar jump squat", tbjs),
        ("Throws", throws),
        ("Trap bar deadlift (primary)", tbdl),
    ]
    if week not in DELOAD_WEEKS:
        items.append(("Contrast", _CONTRAST))
    items += [
        ("Back squat (secondary)", back_squat),
        ("RFE split squat", rfe),
    ]
    if hip_thrust:
        items.append(("Optional hip thrust (time permitting)", "2x8"))
    items += [
        ("Trunk block A", _trunk_a(week)),
        ("Session notes", _SUNDAY_NOTES),
        ("Niggle gate", NIGGLE_GATE),
    ]
    return {"session_types": list(session_types), "items": items}


def _monday(week: int, *, nordic_dose: str, back_ext: str, upper) -> dict:
    deload = week in DELOAD_WEEKS
    return {
        "session_types": ["GYM-U"],
        "items": [
            ("Nordics (main dose)", nordic(nordic_dose)),
            ("Single-leg 45deg back extension", back_ext),
            ("Upper", upper),
            (
                "Calf/tib (constant, non-negotiable)",
                CALF_TIB_DELOAD if deload else _CALF_TIB_C,
            ),
            ("Trunk block B", _trunk_b(week)),
            ("Note", MONDAY_NOTE),
        ],
    }


def _tuesday(week: int) -> dict:
    text = S2_WINTER_DELOAD if week in DELOAD_WEEKS else S2_WINTER
    return {"session_types": ["BIKE-Z"], "items": [("Easy bike", text)]}


WEEKS = {
    1: {
        "theme": "Deload + KPI test (photocells at Gneist)",
        "S1": _thursday(1),
        "S2": _tuesday(1),
        "S3": _sunday(
            1,
            extra=[
                (
                    "Test fallback",
                    "If the battery wasn't timed on Thursday, run it here instead of this "
                    "session (see Thursday's KPI test battery).",
                )
            ],
            jumps="Broad jump 2x3, light.",
            tbjs="2x3 light, speed only.",
            throws="Skip.",
            tbdl=PctLift("trap_bar_deadlift", 0.65, "3x3", 5),
            back_squat=PctLift("back_squat", 0.65, "2x3"),
            rfe="Skip this week.",
        ),
        "S4": optional_starts(
            pogos=None,
            nordic_light=False,
            note="Test week: if the battery moved to Sunday, skip this so you're fresh.",
        ),
        "S5": _monday(1, nordic_dose="2x3", back_ext="2x8/leg, bodyweight -- calibration session.", upper=_UPPER_ODD),
    },
    2: {
        "theme": "Build",
        "S1": _thursday(2),
        "S2": _tuesday(2),
        "S3": _sunday(
            2,
            jumps="Broad jump 3x3 + hurdle hops 3x4.",
            tbjs="4x3 @ ~20-25% trap bar DL 1RM (55 kg cap if it's still a launch). Log in strength_sets with load_kg.",
            throws="Rotational MB throw, 5 kg, 3x5/side.",
            tbdl=PctLift("trap_bar_deadlift", 0.75, "4x5", 7),
            back_squat=PctLift("back_squat", 0.72, "3x4", "<=7"),
            rfe="3x6/leg -- calibration: first session, work up to ~RPE 7 and log it (rfe_split_squat).",
            hip_thrust=True,
        ),
        "S4": optional_starts(pogos=_POGOS[2], nordic_light=True),
        "S5": _monday(2, nordic_dose="3x4", back_ext="3x8/leg.", upper=_UPPER_EVEN),
    },
    3: {
        "theme": "Build",
        "S1": _thursday(3),
        "S2": _tuesday(3),
        "S3": _sunday(
            3,
            jumps="Standing triple jump 3x3 + hurdle hops 3x4.",
            tbjs="4x3 @ ~22-25% trap bar DL 1RM. Log in strength_sets with load_kg.",
            throws="Overhead MB throw, 5 kg, 3x5.",
            tbdl=PctLift("trap_bar_deadlift", 0.79, "4x4", "7-8"),
            back_squat=PctLift("back_squat", 0.75, "3x4", "<=7"),
            rfe="3x6/leg, +load.",
        ),
        "S4": optional_starts(pogos=_POGOS[3], nordic_light=True),
        "S5": _monday(3, nordic_dose="3x5", back_ext="3x8/leg, +plate.", upper=_UPPER_ODD),
    },
    4: {
        "theme": "Peak",
        "S1": _thursday(4),
        "S2": _tuesday(4),
        "S3": _sunday(
            4,
            jumps="Alternating-leg bounds 4x4/leg.",
            tbjs="4x3 @ ~25% trap bar DL 1RM. Log in strength_sets with load_kg.",
            throws="Rotational MB throw, 5 kg, 3x5/side.",
            tbdl=PctLift("trap_bar_deadlift", 0.83, "4x3", 8),
            back_squat=PctLift("back_squat", 0.78, "3x3", "<=7"),
            rfe="3x5/leg.",
            hip_thrust=True,
        ),
        "S4": optional_starts(pogos=_POGOS[4], nordic_light=True),
        "S5": _monday(4, nordic_dose="3x5, less assist", back_ext="3x6/leg, +load.", upper=_UPPER_EVEN),
    },
    5: {
        "theme": "Deload (Christmas) -- facility likely closed, home/fallback versions",
        "S1": _thursday(5),
        "S2": _tuesday(5),
        "S3": _sunday(
            5,
            session_types=(),
            jumps="Skip (or 2x3 broad jumps at home).",
            tbjs="Skip.",
            throws="Skip.",
            tbdl=PctLift(
                "trap_bar_deadlift", 0.65, "3x3", note="only if a gym is available, else skip"
            ),
            back_squat="Skip.",
            rfe="Home: bodyweight split squat 2x10/leg.",
        ),
        "S4": {
            "session_types": [],
            "items": [("Saturday", "Gneist is likely closed: skip, or trunk A-lite at home.")],
        },
        "S5": _monday(
            5,
            nordic_dose="2x3 (at home, if possible)",
            back_ext="Skip.",
            upper="Home push-ups and pull-ups.",
        ),
    },
    6: {
        "theme": "Build -- Gneist hours may be reduced",
        "S1": _thursday(6),
        "S2": _tuesday(6),
        "S3": _sunday(
            6,
            jumps="Depth drops (20-30 cm, stick) 3x3 + broad jump 3x3.",
            tbjs="4x3 @ ~25% trap bar DL 1RM. Log in strength_sets with load_kg.",
            throws="Overhead MB throw, 5 kg, 3x5.",
            tbdl=PctLift("trap_bar_deadlift", 0.80, "4x4", "7-8"),
            back_squat=PctLift("back_squat", 0.78, "3x3"),
            rfe="3x5/leg, +load.",
            hip_thrust=True,
        ),
        "S4": optional_starts(pogos=_POGOS[6], nordic_light=True),
        "S5": _monday(6, nordic_dose="3x5, least assist yet", back_ext="3x6/leg.", upper=_UPPER_ODD),
    },
    7: {
        "theme": "Peak (block close)",
        "S1": _thursday(7),
        "S2": _tuesday(7),
        "S3": _sunday(
            7,
            jumps="Best combo: standing triple jump 3x3 + bounds 3x4.",
            tbjs="3x3 @ ~25% trap bar DL 1RM. Log in strength_sets with load_kg.",
            throws="Rotational MB throw, 5 kg, 3x5/side.",
            tbdl=PctLift("trap_bar_deadlift", 0.86, "3x3", 8),
            back_squat=PctLift("back_squat", 0.80, "3x2", "<=7"),
            rfe="2x5/leg.",
        ),
        "S4": optional_starts(pogos=_POGOS[7], nordic_light=True),
        "S5": _monday(7, nordic_dose="2x5", back_ext="2x6/leg.", upper=_UPPER_EVEN),
    },
}

BLOCK_C = BlockPlan(
    key="C",
    n_weeks=N_WEEKS,
    weeks=WEEKS,
    layout=GNEIST_LAYOUT,
    deload_weeks=DELOAD_WEEKS,
    test_weeks=TEST_WEEKS,
)
