"""
Block B's week-by-week data, transcribed by hand from docs/block_b_plan.md
(weight-room/jump/sprint prescriptions). Engine (PctLift resolution, weekday
-> slot mapping, week-number/today's-plan logic) lives in block_plan.py --
this module only supplies the data.

Deviation from block_b_plan.md, by request: the doc alternates the S3 main
lift trap bar deadlift (odd weeks) / box-back squat (even weeks) -- same
alternation as block_a_plan.md originally described before Block A's own
override. For Block B that's changed to a different fixed pairing instead:
back_squat on odd weeks, trap_bar_deadlift on even weeks (including the week
4 deload) -- each week's sets/reps/%1RM/RPE are unchanged from the doc, only
which lift they're applied to is swapped.

Gym loads are %1RM against tracked e1RM throughout (the doc's own framing --
"no more guessed kg like Block A"), same PctLift mechanism as Block A.

Two exercises this block introduces aren't in create_forms.gs's
JUMP_EXERCISES yet: "alternating-leg bounds" and "standing triple jump" --
add them there (and to the live Form's Exercise dropdown) before they can
actually be logged as sprint_reps rows; the plan text below doesn't depend
on that, only real-set logging does.
"""

from block_plan import BlockPlan, PctLift

N_WEEKS = 7
DELOAD_WEEK = 4

SLOT_NAMES = {
    "S1": "S1 -- MaxV + gym contrast (Mon)",
    "S2": "S2 -- Easy bike (Tue)",
    "S3": "S3 -- Gym heavy (Thu)",
    "S4": "S4 -- Accel maintenance / bridge (Fri)",
    "S5": "S5 -- Explosive + bike (Sat)",
}

# --- Static (non-%1RM) building blocks ------------------------------------
# Calf/tib, core and S2 text are unchanged from Block A -- duplicated here
# (not imported from block_a_data) so each block's data module stays
# independent of the others, only depending on block_plan.

_CALF_TIB = (
    "Straight-leg calf raise 3x6-8, soleus iso holds 3x30-45s, tibialis raises 3x15-20."
)
_CALF_TIB_DELOAD = _CALF_TIB + " Deload week: ~60% volume (2 sets instead of 3)."
_CORE = "Pallof press + side plank row, 2-3 sets."
_S2_NORMAL = "40-50 min Z1-Z2, conversational pace. Unchanged from Block A."
_S2_DELOAD = "30 min Z1-Z2, conversational pace (deload week)."
_S5_BIKE_NORMAL = "20-30 min Z1-Z2 easy spin after the jumps/throws. Same BIKE-P swap-in as Block A if a sprint session is missed."
_S5_BIKE_DELOAD = "~15 min Z1-Z2 easy spin (deload, shorter)."

# Upper maintenance -- Block B's own numbers (bench moves to 4x4, strict
# press to ~80%; not identical to Block A's).
_UPPER_ODD = [PctLift("bench_press", 0.80, "4x4"), "weighted pull-up 3x5"]
_UPPER_EVEN = [PctLift("strict_press", 0.80, "3x3"), "row 3x8"]


def _s3(
    main_lift_exercise: str,
    main_lift_pct: float,
    sets_reps: str,
    rpe,
    accessory: str,
    upper,
    calf_tib: str,
) -> dict:
    label = (
        "Main lift -- back squat"
        if main_lift_exercise == "back_squat"
        else "Main lift -- trap bar deadlift"
    )
    return {
        "session_types": ["GYM-H"],
        "items": [
            (label, PctLift(main_lift_exercise, main_lift_pct, sets_reps, rpe)),
            ("Posterior chain accessory", accessory),
            ("Upper maintenance", upper),
            ("Calf/tib (constant, non-negotiable)", calf_tib),
            ("Core", _CORE),
        ],
    }


def _s5(jump: str, jump_sets_reps: str, tbjs: str, throws: str, bike: str) -> dict:
    return {
        "session_types": ["GYM-E"],
        "items": [
            ("Jump progression", f"{jump}, {jump_sets_reps}."),
            ("Trap bar jump squat", tbjs),
            ("Throws", throws),
            ("Bike", bike),
        ],
    }


WEEKS = {
    1: {
        "theme": "MV skill acquisition, spikes intro (Mon only)",
        "S1": {
            "session_types": ["MV-1"],
            "items": [
                ("MaxV sprint", "MV-1: 4x flying 15m (25m build), spikes."),
                ("Gym contrast -- box squat", PctLift("box_squat", 0.72, "3x3", 7)),
                ("Gym contrast -- jump", "3x3 broad jump"),
            ],
        },
        "S2": {"session_types": ["BIKE-Z"], "items": [("Easy bike", _S2_NORMAL)]},
        "S3": _s3(
            "back_squat", 0.78, "4x5", 7, "Hip thrust 3x8.", _UPPER_ODD, _CALF_TIB
        ),
        "S4": {
            "session_types": ["ACC-1"],
            "items": [("Accel maintenance", "ACC-1: 6x30m, trainers.")],
        },
        "S5": _s5(
            "Hurdle hops (continue from Block A's ceiling)",
            "4x4",
            "4x3 @ ~20% DL est., max bar speed.",
            "Rotational MB throw, 4kg, 3x5.",
            _S5_BIKE_NORMAL,
        ),
    },
    2: {
        "theme": "Build, add wickets",
        "S1": {
            "session_types": ["MV-W"],
            "items": [
                ("MaxV sprint", "MV-W: 3x2 wicket runs + 3x flying 15m, spikes."),
                ("Gym contrast -- box squat", PctLift("box_squat", 0.74, "3x3", 7)),
                ("Gym contrast -- jump", "3x3 alternating-leg bounds (short series)"),
            ],
        },
        "S2": {"session_types": ["BIKE-Z"], "items": [("Easy bike", _S2_NORMAL)]},
        "S3": _s3(
            "trap_bar_deadlift",
            0.80,
            "4x4",
            "7-8",
            "Nordic curl 3x5-6.",
            _UPPER_EVEN,
            _CALF_TIB,
        ),
        "S4": {
            "session_types": ["ACC-H"],
            "items": [("Accel maintenance", "ACC-H: 6x30m hill, trainers.")],
        },
        "S5": _s5(
            "Add standing triple jump",
            "3x3",
            "4x3 @ ~20% DL est., max bar speed.",
            "Overhead MB throw, 5kg, 3x5.",
            _S5_BIKE_NORMAL,
        ),
    },
    3: {
        "theme": "Peak (pre-deload)",
        "S1": {
            "session_types": ["MV-1"],
            "items": [
                ("MaxV sprint", "MV-1: 5x flying 15-20m, spikes."),
                ("Gym contrast -- box squat", PctLift("box_squat", 0.77, "3x3", 7)),
                ("Gym contrast -- jump", "3x3 broad jump"),
            ],
        },
        "S2": {"session_types": ["BIKE-Z"], "items": [("Easy bike", _S2_NORMAL)]},
        "S3": _s3("back_squat", 0.83, "4x3", 8, "RDL 3x8.", _UPPER_ODD, _CALF_TIB),
        "S4": {
            "session_types": ["ACC-1"],
            "items": [("Accel maintenance", "ACC-1: 6x30m, trainers.")],
        },
        "S5": _s5(
            "Alternating-leg bounds, short series",
            "4x4 (per leg)",
            "4x3 @ ~22% DL est., max bar speed.",
            "Rotational MB throw, 4kg, 3x5.",
            _S5_BIKE_NORMAL,
        ),
    },
    4: {
        "theme": "Deload + test",
        "S1": {
            "session_types": ["TEST"],
            "items": [
                (
                    "KPI test (fresh, standardized warm-up)",
                    "1) 3x30m standing start (accel maintenance check)  2) 2x flying 30m "
                    "(the headline number this block)  3) 3x standing long jump  4) 3x CMJ  "
                    "5) Log bodyweight. Log footwear on every rep -- if spikes are in for "
                    "the flying 30 but weren't for Block A's baseline, note that plainly so "
                    "the comparison isn't misread as pure fitness gain later.",
                ),
                ("Gym contrast", "Skip -- testing day."),
            ],
        },
        "S2": {"session_types": ["BIKE-Z"], "items": [("Easy bike", _S2_DELOAD)]},
        "S3": _s3(
            "trap_bar_deadlift",
            0.65,
            "3x3",
            6,
            "Hip thrust (deload) 2x8, light.",
            _UPPER_EVEN,
            _CALF_TIB_DELOAD,
        ),
        "S4": {
            "session_types": [],
            "items": [("Sprint", "Light or rest.")],
        },
        "S5": _s5(
            "Light hurdle hops only (deload)",
            "3x3",
            "3x3, light, speed-focus only.",
            "Skip.",
            _S5_BIKE_DELOAD,
        ),
    },
    5: {
        "theme": "Resume, spikes both days from here",
        "S1": {
            "session_types": ["MV-W"],
            "items": [
                ("MaxV sprint", "MV-W: wickets, tighter spacing/quality, spikes."),
                ("Gym contrast -- box squat", PctLift("box_squat", 0.76, "3x3", 7)),
                ("Gym contrast -- jump", "3x3 bounds"),
            ],
        },
        "S2": {"session_types": ["BIKE-Z"], "items": [("Easy bike", _S2_NORMAL)]},
        "S3": _s3(
            "back_squat",
            0.82,
            "4x4",
            "7-8",
            "Weighted step-up 3x6-8/leg.",
            _UPPER_ODD,
            _CALF_TIB,
        ),
        "S4": {
            "session_types": ["MV-2"],
            "items": [
                ("MaxV bridge", "MV-2: 3x60m (30m build + 30m hold @98%), spikes.")
            ],
        },
        "S5": _s5(
            "Depth drops (new this block -- land-and-stick, not land-and-rejump)",
            "3x3",
            "4x3 @ ~22% DL est., max bar speed.",
            "Overhead MB throw, 5kg, 3x5.",
            _S5_BIKE_NORMAL,
        ),
    },
    6: {
        "theme": "Build",
        "S1": {
            "session_types": ["MV-1"],
            "items": [
                ("MaxV sprint", "MV-1: 6x flying 15-20m, best quality yet, spikes."),
                ("Gym contrast -- box squat", PctLift("box_squat", 0.80, "3x3", 7)),
                ("Gym contrast -- jump", "3x3 broad jump"),
            ],
        },
        "S2": {"session_types": ["BIKE-Z"], "items": [("Easy bike", _S2_NORMAL)]},
        "S3": _s3(
            "trap_bar_deadlift",
            0.85,
            "3x3",
            8,
            "RDL 3x8, small progression from wk3.",
            _UPPER_EVEN,
            _CALF_TIB,
        ),
        "S4": {
            "session_types": ["MV-2"],
            "items": [("MaxV bridge", "MV-2: 3-4x60m, spikes.")],
        },
        "S5": _s5(
            "Bounds, distance emphasis",
            "4x4",
            "4x3 @ ~25% DL est., max bar speed.",
            "Rotational MB throw, 4kg, 3x5.",
            _S5_BIKE_NORMAL,
        ),
    },
    7: {
        "theme": "Peak (block close)",
        "S1": {
            "session_types": ["MV-1", "MV-W"],
            "items": [
                ("MaxV sprint", "MV-1 or MV-W (whichever felt sharper wk6), spikes."),
                ("Gym contrast -- box squat", PctLift("box_squat", 0.82, "3x3", 7)),
                ("Gym contrast -- jump", "3x3 bounds, best quality"),
            ],
        },
        "S2": {"session_types": ["BIKE-Z"], "items": [("Easy bike", _S2_NORMAL)]},
        "S3": _s3(
            "back_squat", 0.89, "3x2", 8, "Nordic curl 3x6-7.", _UPPER_ODD, _CALF_TIB
        ),
        "S4": {
            "session_types": ["MV-2"],
            "items": [("MaxV bridge", "MV-2: 4x60m, block-closing quality, spikes.")],
        },
        "S5": _s5(
            "Best combo of the block (hops + bounds)",
            "3x3 each",
            "3x3 @ ~25% DL est., max bar speed.",
            "Overhead MB throw, 5kg, 3x5.",
            _S5_BIKE_NORMAL,
        ),
    },
}

BLOCK_B = BlockPlan(
    key="B",
    n_weeks=N_WEEKS,
    deload_week=DELOAD_WEEK,
    weeks=WEEKS,
    slot_names=SLOT_NAMES,
)
