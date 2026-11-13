"""
Block A's week-by-week data, transcribed by hand from docs/block_a_plan.md
(weight-room/jump/sprint prescriptions). Engine (PctLift resolution, weekday
-> slot mapping, week-number/today's-plan logic) lives in block_plan.py --
this module only supplies the data.

Deviation from block_a_plan.md, by request: the doc alternates the S3 main
lift between trap bar deadlift (odd weeks) and box/back squat (even weeks),
with the S1 gym-contrast lift being "whichever lift you didn't do Thursday".
For this block that's overridden to a fixed split instead: S1 gym contrast
is always box_squat, S3 main lift is always back_squat, every week --
trap bar deadlift isn't programmed in Block A under this override.
"""

from block_plan import BlockPlan, Layout, PctLift

N_WEEKS = 7
DELOAD_WEEK = 4

SLOT_NAMES = {
    "S1": "S1 -- Speed + gym contrast (Mon)",
    "S2": "S2 -- Easy bike (Tue)",
    "S3": "S3 -- Gym heavy (Thu)",
    "S4": "S4 -- Speed / speed-endurance (Fri)",
    "S5": "S5 -- Explosive + bike (Sat)",
}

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
        "S4": _s4(
            "ACC-S: 5-6x10 m heavy sled march (full turf length, heavy load) + "
            "ACC-H: 4x20 m hill (swapped in for the light-sled/free portion -- "
            "the gym's turf is only 10m, not enough room for those)"
        ),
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
            "session_types": ["TEST"],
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
        "S4": _s4(
            "ACC-H: 4x20 m hill + 3x20 m track accel (swapped in for the light-sled/"
            "free session -- the gym's turf is only 10m, not enough room for those)"
        ),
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

BLOCK_A = BlockPlan(
    key="A",
    n_weeks=N_WEEKS,
    weeks=WEEKS,
    layout=Layout(SLOT_NAMES),
    deload_weeks=DELOAD_WEEK,
    test_weeks=DELOAD_WEEK,
)
