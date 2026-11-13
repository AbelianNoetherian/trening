"""
Block B's week-by-week data, transcribed by hand from docs/block_b_plan.md
(Revision 2, 29 Sep 2026 -- updated after the Block A review: more MV
practice/measurement, a logged 3x/week trunk block, and eccentric Nordics
2x/week plus a weekly-progressed RDL). Engine (PctLift resolution, weekday
-> slot mapping, week-number/today's-plan logic) lives in block_plan.py --
this module only supplies the data.

Deviation from block_b_plan.md, by request (and the doc itself defers to
the app here): the doc alternates the S3 main lift trap bar deadlift (odd
weeks) / box-back squat (even weeks). For Block B that's changed to
back_squat on odd weeks, trap_bar_deadlift on even weeks (including the
week 4 deload) -- each week's sets/reps/%1RM/RPE are unchanged from the
doc, only which lift they're applied to is swapped.

S3 main lift and upper maintenance are %1RM against tracked e1RM (PctLift).
The S1 box-squat contrast, RDL and trunk work are prescribed in kg/reps
(the doc progresses them by kg with an RPE cap), so they're plain text.

Exercise codes introduced by this plan: copenhagen_plank, suitcase_carry,
cable_chop, dead_bug (strength), alt_leg_bounds and triple_jump (jump); the
week 4 test adds fly_20m, standing_long_jump and counter_movement_jump as
kpi_tests codes.

Change 13 Nov 2026 (docs/training_plan_update_blocks_C_D.md Section 2): from
week 6 the block uses the Gneist weekly layout (plan_common.GNEIST_LAYOUT)
-- Thursday group sprint session, Sunday strength + power, Monday upper +
posterior chain, optional Saturday starts. Loads and progressions are
unchanged; only where they happen moved:
- S1 MV sprint and S4 MV-2 become Thursday's Fallback A (the group program
  is the default). The S1 box-squat contrast and PAP primer are dropped.
- S3 main lift/RDL/accessory and S5 jumps/throws go to Sunday (jumps
  first); S1 trunk A goes to Sunday; the RDL note now cites Thursday.
- S1 Nordics (main dose), S3 upper/calf-tib/trunk B go to Monday; S5 light
  Nordics go to Saturday; the S5 bike becomes Friday's optional flush ride.
- Week 7 Sunday: jumps -> back squat 3x2 @89% -> RDL 2x5, no trap bar jump
  squat, throws or optional accessory (don't stack two peaks).
Weeks 1-5 are untouched.
"""

from typing import Optional

from block_plan import BlockPlan, Layout, PctLift
from plan_common import CALF_TIB as _CALF_TIB
from plan_common import CALF_TIB_DELOAD as _CALF_TIB_DELOAD
from plan_common import (
    GNEIST_LAYOUT,
    MONDAY_NOTE,
    NIGGLE_GATE,
    REP_CAP_EARLY,
    SUNDAY_LOGGING,
    group_session,
    optional_starts,
)
from plan_common import TRUNK_A_PHASES as _TRUNK_A_PHASES
from plan_common import TRUNK_B_PHASES as _TRUNK_B_PHASES
from plan_common import TRUNK_SUFFIX as _TRUNK_SUFFIX
from plan_common import nordic as _nordic

N_WEEKS = 7
DELOAD_WEEK = 4
GNEIST_FROM_WEEK = 6

SLOT_NAMES = {
    "S1": "S1 -- MaxV + gym contrast (Mon)",
    "S2": "S2 -- Easy bike (Tue)",
    "S3": "S3 -- Gym heavy (Thu)",
    "S4": "S4 -- Accel maintenance / MV-2 (Fri)",
    "S5": "S5 -- Explosive + bike (Sat)",
}

# --- Static building blocks -----------------------------------------------
# Trunk, calf/tib and Nordic text live in plan_common (reused by Blocks C/D).

_S2_NORMAL = (
    "40-50 min Z1-Z2, conversational pace. Protect this one -- it's the aerobic base "
    "going into Block C. Rate RPE for the ride itself, not the day."
)
_S2_DELOAD = "30 min Z1-Z2, conversational pace (deload week)."
_S5_BIKE_NORMAL = (
    "20-30 min Z1-Z2 flush ride after the jumps/throws/trunk -- short is fine. "
    "BIKE-P swap-in if a sprint session was missed."
)
_S5_BIKE_DELOAD = "~15 min Z1-Z2 easy spin (deload, shorter)."

_UPPER_ODD = [PctLift("bench_press", 0.70, "3x6"), "weighted pull-up 3x5"]
_UPPER_EVEN = [PctLift("strict_press", 0.70, "3x6"), "row 3x8"]

_MV_RULES = (
    "Full recovery (4-6 min) between reps. Time every rep from native 240 fps "
    "(frames / 240, log to 0.01 s); log run_in_m and footwear on every rep, same "
    "build length every week (30-40 m). Stop the set when a rep is >3% slower than "
    "the session best, or the trunk check hits 2. Note the trunk check on the last "
    "rep (0 = fine, 1 = sides fatigued, 2 = stopped because of trunk)."
)
_READINESS = (
    "7-day HRV mean <110 ms, RHR >=44 two mornings running, or <6 h sleep the night "
    "before: cut MV reps by 1-2 and drop the heaviest S5 set, keep intensity and "
    "rest. Sprint before ~18:00 where possible."
)
_SHIN_GATE = (
    "The next-morning shin score decides: if it's >=1, Friday drops to trainers and "
    "hills, and no pogos or hurdle hops that week."
)

_POGOS = {2: "2x10", 3: "2x15", 4: "1x10", 5: "3x15", 6: "3x15", 7: "3x15"}


def _phase(week: int) -> str:
    if week <= 2:
        return "early"
    if week == 3:
        return "wk3"
    if week == 4:
        return "deload"
    return "late"


def _trunk_a(week: int) -> str:
    return _TRUNK_A_PHASES[_phase(week)] + _TRUNK_SUFFIX


def _trunk_b(week: int) -> str:
    text = _TRUNK_B_PHASES[_phase(week)] + _TRUNK_SUFFIX
    if week == 1:
        text += " Week 1: obliques still sore from 28 Sep -- 2 sets, easy."
    return text


def _warmup(week: int) -> str:
    text = "Full drill warm-up + arm action: 2x10 s fast arm swings (seated, then standing)."
    pogos = _POGOS.get(week)
    if pogos:
        text += (
            f" Pogos {pogos} before the first sprint (low amplitude, stiff ankles, fast "
            "contacts) -- skip if the next-morning shin score was >=1."
        )
    return text


def _s1(
    week: int,
    session_types: list,
    sprint: str,
    box_squat: str,
    jump: str,
    nordic_dose: str,
    primer: Optional[str] = None,
) -> dict:
    items = [("Warm-up", _warmup(week))]
    if primer:
        items.append(("PAP primer (n=1 check)", primer))
    items += [
        ("MaxV sprint", sprint),
        ("MV rules", _MV_RULES),
        ("Readiness", _READINESS),
        ("Gym contrast -- box squat", box_squat),
        ("Gym contrast -- jump", jump),
        ("Nordics (main dose)", _nordic(nordic_dose)),
        ("Trunk block A", _trunk_a(week)),
    ]
    return {"session_types": session_types, "items": items}


def _box_squat(kg: float, note: str = "") -> str:
    return (
        f"3x3 @ {kg:g} kg, cap RPE 6{note}. If the bar slows noticeably or RPE goes "
        "above 6, repeat the previous week's load."
    )


_PRIMER_ON = (
    "2x2 box squat @ ~RPE 5, about 8-10 min before the first fly rep. Compare best "
    "and mean fly times against the no-primer weeks (3 and 6); drop the primer if it "
    "shows no benefit."
)
_PRIMER_OFF = "No primer this week -- this is the comparison session for the primer weeks (2 and 5)."


def _s3(
    main_lift_exercise: str,
    main_lift_pct: float,
    sets_reps: str,
    rpe,
    rdl: str,
    second_accessory,
    upper,
    calf_tib: str,
    week: int,
    main_lift_note: Optional[str] = None,
) -> dict:
    label = (
        "Main lift -- back squat"
        if main_lift_exercise == "back_squat"
        else "Main lift -- trap bar deadlift"
    )
    items = [
        (
            label,
            PctLift(main_lift_exercise, main_lift_pct, sets_reps, rpe, main_lift_note),
        ),
        (
            "Posterior chain -- RDL",
            f"{rdl}. Keep RDLs at RPE 6-7, never grinding -- Friday is a sprint day.",
        ),
    ]
    if second_accessory:
        items.append(("Optional 2nd accessory (time permitting)", second_accessory))
    items += [
        ("Upper maintenance", upper),
        ("Calf/tib (constant, non-negotiable)", calf_tib),
        ("Trunk block B", _trunk_b(week)),
    ]
    return {"session_types": ["GYM-H"], "items": items}


def _s4(session_types: list, label: str, sprint: str, week: int, extra=()) -> dict:
    return {
        "session_types": session_types,
        "items": [("Warm-up", _warmup(week)), (label, sprint), *extra, ("Shin gate", _SHIN_GATE)],
    }


def _s5(
    jump: str,
    jump_sets_reps: str,
    tbjs: str,
    throws: str,
    bike: str,
    week: int,
    nordic: bool = True,
) -> dict:
    jump_text = f"{jump}, {jump_sets_reps}."
    if "hop" in jump.lower():
        jump_text += " Skip hurdle hops if the next-morning shin score was >=1."
    items = [
        ("Jump progression", jump_text),
        ("Trap bar jump squat", tbjs + " Log in strength_sets with load_kg."),
        (
            "Throws",
            throws + " This is the trunk's power work -- keep it crisp, never tired."
            if throws != "Skip."
            else throws,
        ),
    ]
    if nordic:
        items.append(("Nordics (light dose)", _nordic("2x3") + " End of session."))
    items += [
        ("Trunk block A", "After the jumps/throws, before the bike. " + _trunk_a(week)),
        ("Bike", bike),
    ]
    return {"session_types": ["GYM-E"], "items": items}


_MV2_GATE = (
    "MV-2 gate",
    (
        "Only introduce MV-2 if wk 3's MV-1 session was completed without the trunk "
        "failing (all reps done, no visible twisting or oblique cramping). Otherwise "
        "run today as ACC-1 (6x30 m) and try MV-2 in wk 6."
    ),
)


# --- Weeks 6-7: Gneist layout (training_plan_update_blocks_C_D.md Section 2) --


def _gneist_thursday(week: int, mv: str, mv2: str) -> dict:
    return group_session(
        pogos=_POGOS[week],
        rep_cap=REP_CAP_EARLY,
        fallback_a=[
            ("MaxV sprint", mv),
            ("Or MaxV bridge (MV-2)", mv2),
            ("MV rules", _MV_RULES),
        ],
    )


def _gneist_sunday(week: int, power: list, main_lift: tuple, rdl: str, accessory=None) -> dict:
    items = [("Logging", SUNDAY_LOGGING), *power, main_lift, ("Posterior chain -- RDL", rdl)]
    if accessory:
        items.append(("Optional 2nd accessory (time permitting)", accessory))
    items += [("Trunk block A", _trunk_a(week)), ("Niggle gate", NIGGLE_GATE)]
    return {"session_types": ["GYM-E", "GYM-H"], "items": items}


def _gneist_monday(week: int, nordic_dose: str, upper) -> dict:
    return {
        "session_types": ["GYM-U"],
        "items": [
            ("Nordics (main dose)", _nordic(nordic_dose)),
            ("Upper maintenance", upper),
            ("Calf/tib (constant, non-negotiable)", _CALF_TIB),
            ("Trunk block B", _trunk_b(week)),
            ("Note", MONDAY_NOTE),
        ],
    }


_RDL_THURSDAY = "Keep RDLs at RPE 6-7, never grinding -- Thursday is the sprint day."

WEEKS = {
    1: {
        "theme": "MV skill acquisition, spikes intro (Mon only)",
        "S1": _s1(
            1,
            ["MV-1"],
            "MV-1: 4x flying 15-20 m (30-40 m build), spikes. Done 28 Sep: 3x fly 20 "
            "(50 m run-in), 2.2 / 2.1 / untimed, stopped on obliques.",
            _box_squat(140, " (done 28 Sep, RPE 5)"),
            "3x3 broad jump",
            "2x3",
        ),
        "S2": {"session_types": ["BIKE-Z"], "items": [("Easy bike", _S2_NORMAL)]},
        "S3": _s3(
            "back_squat",
            0.78,
            "4x5",
            7,
            "RDL 3x8 @ ~100 kg, RPE 6",
            "Hip thrust 2x8",
            _UPPER_ODD,
            _CALF_TIB,
            1,
        ),
        "S4": _s4(
            ["ACC-1"],
            "Accel maintenance",
            "ACC-1: 6x30 m, Streakflys. 3-point starts, plus one rep from a push-up start.",
            1,
        ),
        "S5": _s5(
            "Hurdle hops (continue from Block A's ceiling)",
            "4x4",
            "4x3 @ ~20% trap bar DL 1RM, max bar speed. In Block A you went up to 55 kg "
            "(~35-40%): film one set first. If 55 kg is still a genuine launch, cap it "
            "there; if it looks like a grind, drop to the plan's %.",
            "Rotational MB throw, 4 kg, 3x5.",
            _S5_BIKE_NORMAL,
            1,
            nordic=False,
        ),
    },
    2: {
        "theme": "Build, add wickets",
        "S1": _s1(
            2,
            ["MV-W"],
            "MV-W: 3x2 wicket runs + 3x flying 15 m, spikes.",
            _box_squat(142.5),
            "3x3 alternating-leg bounds (short series)",
            "3x3",
            primer=_PRIMER_ON,
        ),
        "S2": {"session_types": ["BIKE-Z"], "items": [("Easy bike", _S2_NORMAL)]},
        "S3": _s3(
            "trap_bar_deadlift",
            0.80,
            "4x4",
            "7-8",
            "RDL 3x8, +2.5-5 kg from wk 1",
            "Weighted step-up 2x6/leg",
            _UPPER_EVEN,
            _CALF_TIB,
            2,
            main_lift_note=(
                "first trap bar session since 30 Jul, so the e1RM is stale: treat it as "
                "calibration, work up to the prescribed RPE and log it"
            ),
        ),
        "S4": _s4(
            ["ACC-H"],
            "Accel maintenance",
            "ACC-H: 6x30 m hill, Streakflys.",
            2,
        ),
        "S5": _s5(
            "Add standing triple jump",
            "3x3",
            "4x3 @ ~20% trap bar DL 1RM, max bar speed.",
            "Overhead MB throw, 5 kg, 3x5.",
            _S5_BIKE_NORMAL,
            2,
        ),
    },
    3: {
        "theme": "Peak (pre-deload)",
        "S1": _s1(
            3,
            ["MV-1"],
            "MV-1: 5x flying 15-20 m, spikes. Finishing this without the trunk failing "
            "is what unlocks MV-2 in wk 5.",
            _box_squat(145),
            "3x3 broad jump",
            "3x4",
            primer=_PRIMER_OFF,
        ),
        "S2": {"session_types": ["BIKE-Z"], "items": [("Easy bike", _S2_NORMAL)]},
        "S3": _s3(
            "back_squat",
            0.83,
            "4x3",
            8,
            "RDL 3x6, +2.5-5 kg from wk 2",
            "Hip thrust 2x8",
            _UPPER_ODD,
            _CALF_TIB,
            3,
        ),
        "S4": _s4(
            ["ACC-1"],
            "Accel maintenance",
            "ACC-1: 6x30 m, Streakflys. One rep from a push-up start.",
            3,
        ),
        "S5": _s5(
            "Alternating-leg bounds, short series",
            "4x4 (per leg)",
            "4x3 @ ~22% trap bar DL 1RM, max bar speed.",
            "Rotational MB throw, 4 kg, 3x5.",
            _S5_BIKE_NORMAL,
            3,
        ),
    },
    4: {
        "theme": "Deload + test",
        "S1": {
            "session_types": ["TEST"],
            "items": [
                (
                    "KPI test (fresh, earlier in the day, usual warm-up, no pogos)",
                    (
                        "1) 30 m standing start x3: rep 1 in Streakflys (vs 24 Aug's "
                        "4.1 s), reps 2-3 in spikes.  2) Flying 30 m x2 in spikes, plus "
                        "one in Streakflys if still fresh -- same geometry as 24 Aug "
                        "(30 m build, fly zone 30-60 m).  3) Flying 20 m x1 with the "
                        "standard Block B build.  4) Standing long jump x3.  5) CMJ x3, "
                        "from 240 fps flight time.  6) Bodyweight. Log every attempt in "
                        "kpi_tests with footwear and timing method."
                    ),
                ),
                ("Gym contrast", "Skip -- testing day."),
                ("Nordics", _nordic("2x3") + " After the test, easy."),
                ("Trunk block A", _trunk_a(4)),
            ],
        },
        "S2": {"session_types": ["BIKE-Z"], "items": [("Easy bike", _S2_DELOAD)]},
        "S3": _s3(
            "trap_bar_deadlift",
            0.65,
            "3x3",
            6,
            "RDL 2x6, light (deload)",
            None,
            _UPPER_EVEN,
            _CALF_TIB_DELOAD,
            4,
        ),
        "S4": _s4([], "Sprint", "Light or rest.", 4),
        "S5": _s5(
            "Light hurdle hops only (deload)",
            "3x3",
            "3x3, light, speed-focus only.",
            "Skip.",
            _S5_BIKE_DELOAD,
            4,
            nordic=False,
        ),
    },
    5: {
        "theme": "Resume, spikes both days if shin Green",
        "S1": _s1(
            5,
            ["MV-W"],
            "MV-W: wickets, tighter spacing/quality, spikes.",
            _box_squat(145),
            "3x3 bounds",
            "3x4",
            primer=_PRIMER_ON,
        ),
        "S2": {"session_types": ["BIKE-Z"], "items": [("Easy bike", _S2_NORMAL)]},
        "S3": _s3(
            "back_squat",
            0.82,
            "4x4",
            "7-8",
            "RDL 3x6, back to the wk 3 load",
            "Weighted step-up 2x6/leg",
            _UPPER_ODD,
            _CALF_TIB,
            5,
        ),
        "S4": _s4(
            ["MV-2", "ACC-1"],
            "MaxV bridge",
            "MV-2: 3x60 m (30 m build + 30 m hold @98%), spikes if shin Green.",
            5,
            extra=[_MV2_GATE, ("MV rules", _MV_RULES)],
        ),
        "S5": _s5(
            "Depth drops (step off ~20-30 cm, land and absorb, no rebound)",
            "3x3",
            "4x3 @ ~22% trap bar DL 1RM, max bar speed.",
            "Overhead MB throw, 5 kg, 3x5.",
            _S5_BIKE_NORMAL,
            5,
        ),
    },
    6: {
        "theme": "Build -- Gneist weekly layout from this week",
        "S1": _gneist_thursday(
            6,
            "MV-1: 6x flying 15-20 m, best quality yet, spikes.",
            "MV-2: 3-4x60 m, spikes.",
        ),
        "S2": {"session_types": ["BIKE-Z"], "items": [("Easy bike", _S2_NORMAL)]},
        "S3": _gneist_sunday(
            6,
            power=[
                ("Jump progression", "Bounds, distance emphasis, 4x4."),
                (
                    "Trap bar jump squat",
                    (
                        "4x3 @ ~25% trap bar DL 1RM, max bar speed. Log in strength_sets "
                        "with load_kg."
                    ),
                ),
                (
                    "Throws",
                    (
                        "Rotational MB throw, 4 kg, 3x5. This is the trunk's power work "
                        "-- keep it crisp, never tired."
                    ),
                ),
            ],
            main_lift=(
                "Main lift -- trap bar deadlift",
                PctLift("trap_bar_deadlift", 0.85, "3x3", 8),
            ),
            rdl=f"RDL 3x6, +2.5-5 kg from wk 5. {_RDL_THURSDAY}",
            accessory="Hip thrust 2x8",
        ),
        "S4": optional_starts(pogos=_POGOS[6], nordic_light=True),
        "S5": _gneist_monday(6, "3x5", _UPPER_EVEN),
    },
    7: {
        "theme": "Peak (block close) -- last loaded week before Block C's deload",
        "S1": _gneist_thursday(
            7,
            "MV-1 or MV-W (whichever felt sharper in wk 6), spikes.",
            "MV-2: 4x60 m, block-closing quality, spikes.",
        ),
        "S2": {"session_types": ["BIKE-Z"], "items": [("Easy bike", _S2_NORMAL)]},
        "S3": _gneist_sunday(
            7,
            power=[
                (
                    "Jump progression",
                    (
                        "Best combo of the block (hurdle hops + bounds), 3x3 each, best "
                        "quality. Skip hurdle hops if the next-morning shin score was >=1."
                    ),
                ),
                (
                    "Trap bar jump squat / throws",
                    "Skip this week -- don't stack two peaks on Sunday.",
                ),
            ],
            main_lift=(
                "Main lift -- back squat",
                PctLift("back_squat", 0.89, "3x2", 8),
            ),
            rdl=f"RDL 2x5. {_RDL_THURSDAY}",
        ),
        "S4": optional_starts(pogos=_POGOS[7], nordic_light=True),
        "S5": _gneist_monday(7, "2x4", _UPPER_ODD),
    },
}

BLOCK_B = BlockPlan(
    key="B",
    n_weeks=N_WEEKS,
    weeks=WEEKS,
    layout=Layout(SLOT_NAMES),
    deload_weeks=DELOAD_WEEK,
    test_weeks=DELOAD_WEEK,
    layout_from_week={GNEIST_FROM_WEEK: GNEIST_LAYOUT},
)
