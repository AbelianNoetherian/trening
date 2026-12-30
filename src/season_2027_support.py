"""
Everything around the running in the 2027 season plan: warm-up, stop rules,
strength, hip flexion, lower-leg work, jumps and trunk, per phase.

Loads that track an e1RM are PctLift; the rest is text. The running itself
and the week structure live in season_2027_data.py.
"""

from dataclasses import dataclass

from block_plan import PctLift

WARMUP = (
    "About 15 min, no jogging or skipping rope (both load the shins too early): 4-5 min brisk "
    "walking, squats, glute bridges, short lunges -> band foot in/out/toe curls 12 each -> ankle "
    "rocks 10/leg -> bent-knee calf holds 3x45 s -> tibialis raises 2x15 -> marches, skips, "
    "dribbles -> 3-4 gradually faster runs. Short on time: drop the bands and ankle rocks first."
)
STOP_RULES = (
    "Hamstring tightness: stop, no 'one more rep'. Shin ache early on: one more round of calf "
    "holds; continue only if it clears fully, and stop for the day if it returns."
)
SHIN_RULES = (
    "Judge the session by the next morning. Shin 1: halve the jumps and skip spikes for one "
    "session. Shin 2+: no running or jumps until it is back to 0. One sharp sore spot, pain at "
    "rest or pain when hopping: get it examined before running."
)
TWO_SESSION_WEEK = {
    "P1": "Do the two running stages; add the lift wherever it fits.",
    "P2": "Thursday first, then Tuesday.",
    "P3": "Tuesday first, then Thursday.",
    "P4": "Thursday first, then Tuesday.",
    "P5": "Sunday first, then Thursday.",
    "P6": "Thursday first, then Tuesday.",
}
MISSED_WORK = (
    "Never add missed metres to a later session. After more than 10 days without fast running, "
    "restart at half the last fast session and take three sessions to get back."
)

TRUNK_SHORT = "5 min: tibialis raises 2x20, forefoot balance 2x30 s/leg, one trunk exercise."
TRUNK_HOME = (
    "Copenhagen side plank, dead bug and side plank row, 2-3 sets each. Progress only when every "
    "rep is clean. Log every set."
)
LOWER_LEG_CIRCUIT = [
    (
        "Single-leg heel raise",
        "2 sets, stop 2-3 short of failure. Straight knee one week, bent knee the next (calf_raise).",
    ),
    ("Tibialis raise", "2x15-20, back to a wall; add weight when easy (tibialis_raise)."),
    ("Band foot in, then out", "2x12 each way per leg."),
    ("Heel raise, towel under all toes", "2x10 slow, only if pain-free."),
    ("Forefoot balance", "2x30 s/leg, heel just off the floor."),
]
CALF_CHECK = (
    "Every 8 weeks: single-leg heel raises to fatigue, one per 2 s, full height. First goals: 35/leg "
    "straight knee, 25/leg bent knee, under 10% between legs."
)
NO_JUMPS = "None yet."
NO_SLED = "None yet: wait until 90% running is pain-free."
_SLED_BASE = "4x20 m at 18-26 kg (about 25-35% of bodyweight)"
_SLED_LIGHT = "3x20 m at 15-18 kg (about 20-25% of bodyweight)"
_SLED_HEAVY = "4-5x20 m at 26-37 kg (about 35-50% of bodyweight)"
SLED_RULE = (
    ", sled included. Stop at 20 m. Go lighter if the 20 m time is over about 35% slower than "
    "without the sled. Log as sled_sprint_light with the total weight in notes."
)
NO_THRUST = (0, 0, "")
P5_THRUST = (4, 5, "8")  # on the Friday gym day
LATERAL_LUNGE = (
    "2x6-8/side, light, up to about 16 kg (lateral_lunge). Only as deep as the hamstring allows "
    "without any pull."
)
LATERAL_LUNGE_START = "1x6/side, bodyweight and shallow (lateral_lunge). Skip if the hamstring pulls."

EVO, STREAK = "Evo SL", "Streakfly"
TRAINING_SPIKE, RACE_SPIKE = "training spikes", "SP4"
FOOTWEAR = (
    "Shoes are listed per run. Warm-up and drills in Evo SL; change after the last fast rep. Go one "
    "step softer (SP4 -> training spikes -> Streakfly -> Evo SL) when the shins or calves feel off, "
    "never one step harder. No training spikes yet: Streakfly, or SP4 for at most half the fast reps. "
    "New spikes: only 2-3 fast reps in each of the first two sessions. First two weeks outdoors: Evo SL "
    "or Streakfly once a week on the home track. "
    "Log the shoe used for the fastest reps and note any change."
)
SP4_PRACTICE = "Shoe practice: run the last fast rep in SP4 if the shins are at 0, so they are not new on race day."
RIGHT_CALF = " Right calf tender the next morning: 2 sets on both legs until it settles."


@dataclass(frozen=True)
class Support:
    """One phase-week's supporting work. A zero set count means skip it."""

    lift_pct: float
    lift_sets: int
    lift_reps: int
    lift_rpe: str
    hamstring: str
    hip_flexion: str
    calf_push_sets: int
    calf_push_effort: str
    soleus: str
    jumps: str
    sled: str
    hip_thrust: tuple  # (sets, reps, RPE); zero sets means none on Sunday
    upper: str = "Weighted pull-up x2 sets, a press x2 sets."


_HAM_RETURN = (
    "Nordics 3x4 with band help. RDL 3x6 with slow negatives: add about 10 kg a session only if the "
    "sensation stays at 2/10 or less and is normal the next morning. Stay under about 100 kg until "
    "you have run at 90% without trouble."
)
_HAM_BUILD = "Nordics 3x4, then single-leg back extension holds or RDL 3x6 @ RPE 6-7."
_HAM_KEEP = "Nordics 2x4, then RDL or single-leg back extension 2x6 @ RPE 6."
_HAM_EASY = "Nordics 2x3, easy. Nothing else."
_HIP = "Cable knee drive 3x6-8/leg, fast up, slow down (cable_hip_flexion)"
_HIP_HOLDS = _HIP + ", plus 2x5 s hard holds at the top."
_HIP_LIGHT = "Cable knee drive 2x6/leg, fast up (cable_hip_flexion)."

_P1_START = Support(
    0.70, 3, 3, "5-6", _HAM_RETURN, _HIP + ".", 3, "70%", "3x10 @ RPE 6", NO_JUMPS,
    NO_SLED, (3, 8, "6-7"),
)
_P1_MID = Support(
    0.75, 3, 3, "6", _HAM_RETURN, _HIP + ".", 3, "80%", "3x8 @ RPE 7",
    "Two-leg pogos 2x10, only if the shins are at 0.", NO_SLED, (3, 8, "6-7"),
)
_P1_LATE = Support(
    0.78, 3, 3, "6-7", _HAM_RETURN, _HIP + ".", 3, "90%", "3x8 @ RPE 7",
    "Two-leg pogos 3x12, only if the shins are at 0.",
    "Only after stage 6 went well: " + _SLED_BASE + SLED_RULE, (3, 8, "7"),
)
_P2 = Support(
    0.83, 3, 3, "7", _HAM_BUILD, _HIP_HOLDS, 4, "90%", "4x6-8 @ RPE 8",
    "60-100 contacts: pogos and low hurdle hops, then higher hops and bounds, drop jumps 30-40 cm "
    "from March. Stop a set when contacts get slow or loud.",
    _SLED_BASE + SLED_RULE, (3, 6, "7-8"),
)
_P3 = Support(
    0.83, 3, 3, "7", _HAM_BUILD, _HIP_HOLDS, 4, "90%", "4x6-8 @ RPE 8",
    "60-100 contacts: single-leg hops, bounds, drop jumps 30-40 cm. Short, stiff contacts.",
    _SLED_BASE + SLED_RULE, (3, 6, "7-8"),
)
_P4 = Support(
    0.83, 2, 3, "7", _HAM_KEEP, _HIP_LIGHT, 3, "90%", "2x6 @ RPE 7",
    "About 40 contacts, fast and low.",
    "Optional: " + _SLED_LIGHT + SLED_RULE, (2, 5, "7"), "Pull-up and press, 3 sets in total.",
)
_P5 = Support(
    0.80, 4, 4, "7-8", _HAM_BUILD, _HIP_HOLDS, 4, "90%", "4x8 @ RPE 8",
    "100-120 contacts: bounds, hurdle hops, drop jumps, standing long jumps.",
    _SLED_HEAVY + SLED_RULE, NO_THRUST,
)
_P6 = Support(
    0.85, 3, 2, "7", _HAM_KEEP, _HIP_LIGHT, 3, "90%, as fast as possible", "3x5 @ RPE 7",
    "About 60 contacts, very fast.",
    _SLED_LIGHT + SLED_RULE, (2, 5, "7"), "Pull-up and press, 3 sets in total.",
)
_TAPER = Support(
    0.80, 2, 2, "6", _HAM_EASY, _HIP_LIGHT, 2, "90%, as fast as possible", "",
    "About 30 contacts, very fast.", "None in the taper.", NO_THRUST,
    "Optional, 2 easy sets.",
)
_PHASE = {"P2": _P2, "P3": _P3, "P4": _P4, "P5": _P5, "P6": _P6}


def support_for(phase: str, week: int, *, taper: bool = False) -> Support:
    if taper:
        return _TAPER
    if phase == "P1":
        return (_P1_START, _P1_MID, _P1_LATE)[(week - 1) // 2]
    return _PHASE[phase]


def _halved(sets: int, easy: bool) -> int:
    """Half the sets in an easy week, rounded up."""
    return (sets + 1) // 2 if easy else sets


def heavy_lift(support: Support, week: int, easy: bool) -> tuple:
    """Back squat in odd weeks, trap bar in even ones; half the sets in easy weeks."""
    exercise = "back_squat" if week % 2 else "trap_bar_deadlift"
    sets = _halved(support.lift_sets, easy)
    return (
        f"Heavy lift -- {exercise.replace('_', ' ')}",
        PctLift(exercise, support.lift_pct, f"{sets}x{support.lift_reps}", support.lift_rpe),
    )


def hip_thrust(dose: tuple, easy: bool) -> list:
    """The barbell hip thrust item, or nothing when the phase has no sets here."""
    sets, reps, rpe = dose
    if not sets:
        return []
    return [(
        "Barbell hip thrust",
        f"{_halved(sets, easy)}x{reps} @ RPE {rpe}, 1 s pause at the top, ribs down. Find the weight by "
        "feel, then add 5 kg when every set is at RPE 7 or below. Log as hip_thrust.",
    )]


def calf_push(support: Support, easy: bool) -> tuple:
    sets = _halved(support.calf_push_sets, easy)
    return (
        "Heavy calf push, straight knee",
        f"{sets} sets/leg of 4 pushes x 3 s at {support.calf_push_effort}, 3 s relaxed between. One "
        "leg, locked bar, ball of the foot on a low plate, ankle near 90 degrees. Before the "
        "Nordics. Log as calf_iso_push with reps = pushes." + RIGHT_CALF,
    )


def soleus(support: Support, easy: bool) -> tuple:
    dose = "Skip this week." if not support.soleus else support.soleus + " per leg"
    if support.soleus and easy:
        dose += ", half the sets"
    if support.soleus:
        dose += ". Seated, bent knee, 3 s down, 1 s pause (soleus_raise)."
    return ("Heavy soleus, bent knee", dose)
