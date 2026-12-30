"""
The 2027 season: six phases (P1-P6) from 4 Jan to 19 Dec 2027, peaking for a
60 m in December with 100 m races in June-August. Replaces the end of Block C
and all of Block D from 4 January.

The running is stored as Rep objects, not text, so each week's fast metres
(flat, 90%+ effort, including the run-in) can be summed and checked against
its cap -- see fast_metres() and tests/test_season_2027.py. Supporting work is
in season_2027_support.py; the engine is block_plan.py.

Weekly layout: Tue S1 (own programme at Gneist), Thu S2 (main speed day),
Sat S4 (home), Sun S3 (power + lift, two of three Sundays), Fri S5 (extra gym
day, P5 only). A repeated week pushes the rest of the season back.
"""

from dataclasses import dataclass

import season_2027_support as sup
from block_plan import BlockPlan, Layout, PctLift

SEASON_START = "2027-01-04"
FAST_PCT = 90

# --- Reps -------------------------------------------------------------------


@dataclass(frozen=True)
class Rep:
    """`n` reps of `metres` each (run-in included) at `pct` effort. Only flat reps can be fast."""

    label: str
    n: int
    metres: int
    pct: int = 100
    flat: bool = True
    shoe: str = ""  # overrides shoe_for()

    @property
    def fast_m(self) -> int:
        return self.n * self.metres if self.flat and self.pct >= FAST_PCT else 0


def blocks(n: int, metres: int) -> Rep:
    return Rep(f"Block starts {n}x{metres} m, 4-6 min rest", n, metres)


def fly(n: int, zone: int = 20) -> Rep:
    return Rep(f"Flying {zone} m x{n} (30 m run-in), 6-8 min rest", n, 30 + zone)


def sixty(n: int) -> Rep:
    return Rep(f"60 m from blocks x{n}, 8 min rest", n, 60)


def run(n: int, metres: int, pct: int) -> Rep:
    rest = "8-12 min rest" if pct >= FAST_PCT else "easy, full recovery"
    return Rep(f"{n}x{metres} m @ {pct}%, {rest}", n, metres, pct)


def hills(n: int) -> Rep:
    return Rep(f"Hill sprints {n}x30 m, walk back", n, 30, flat=False)


def sled(n: int) -> Rep:
    return Rep(f"Sled sprints {n}x20 m, 26-37 kg with the sled", n, 20, flat=False, shoe=sup.TRAINING_SPIKE)


def race(metres: int, warmup: tuple = ()) -> tuple:
    return (*warmup, Rep(f"RACE or time trial: {metres} m", 1, metres))


_RACE_WARMUP = (Rep("Warm-up runs 2x30 m", 2, 30),)
RACE_100 = race(100, _RACE_WARMUP)
RACE_60 = race(60)


@dataclass(frozen=True)
class Week:
    """One week's running. `flags` may hold "easy", "test", "taper" and "rest"."""

    cap: int
    tue: tuple
    thu: tuple
    weekend: tuple = ()
    flags: frozenset = frozenset()
    theme: str = ""

    def has(self, flag: str) -> bool:
        return flag in self.flags


def shoe_for(rep: Rep, race_day: bool = False) -> str:
    """Race spikes for tests and races, training spikes for fast flat reps, softer shoes below that."""
    if race_day and rep.fast_m:
        return sup.RACE_SPIKE
    if rep.shoe:
        return rep.shoe
    if rep.fast_m:
        return sup.TRAINING_SPIKE
    return sup.EVO if rep.pct <= 80 else sup.STREAK


def fast_metres(week: Week) -> int:
    return sum(rep.fast_m for rep in (*week.tue, *week.thu, *week.weekend))


def _w(cap, tue=(), thu=(), weekend=(), flags="", theme="") -> Week:
    return Week(cap, tuple(tue), tuple(thu), tuple(weekend), frozenset(flags.split()), theme)


def _starts(n: int, pct: int, style: str) -> Rep:
    return Rep(f"{style} starts {n}x10 m @ {pct}%", n, 10, pct)


# Return-to-running stages: one step a session, at least 48 h apart.
STAGES = {
    1: (run(3, 40, 65),),
    2: (run(6, 50, 75),),
    3: (run(5, 50, 80), _starts(4, 80, "Standing")),
    4: (run(5, 50, 85), _starts(4, 85, "Three-point")),
    5: (Rep("4x40 m @ 90%, 8-12 min rest", 4, 40, 90, shoe=sup.STREAK), _starts(3, 85, "Three-point")),
    6: (Rep("Flying 20 m x3 @ 95% (30 m run-in), 6-8 min rest", 3, 50, 95,
           shoe="Streakfly; training spikes for the last one if the shins are at 0"),),
    7: (fly(3),),
}

# --- The season -------------------------------------------------------------

RUNNING = {
    "P1": [
        _w(0, thu=STAGES[1], theme="Return to speed: stage 1, once the shins are cleared"),
        _w(0, STAGES[2], STAGES[3], theme="Return to speed: stages 2-3"),
        _w(160, STAGES[4], STAGES[5], theme="Return to speed: stages 4-5"),
        _w(150, STAGES[4], STAGES[6], theme="Return to speed: stage 4 again, then 6"),
        _w(210, [blocks(3, 20)], STAGES[7], theme="Return to speed: blocks, stage 7"),
        _w(100, [run(3, 60, 80)], [fly(2)], flags="easy", theme="Easy week"),
    ],
    "P2": [
        _w(190, [run(3, 60, 80)], [blocks(3, 30), fly(2)], flags="test", theme="Baseline test"),
        _w(250, [blocks(5, 20), run(3, 80, 80)], [fly(3)], theme="Top speed"),
        _w(300, [blocks(5, 20), run(4, 80, 85)], [fly(4)], theme="Top speed"),
        _w(180, [blocks(4, 20), run(2, 80, 80)], [fly(2)], flags="easy", theme="Easy week"),
        _w(320, [blocks(4, 30), run(3, 100, 85)], [fly(4)], theme="Top speed; bend from now, 80% at most"),
        _w(350, [blocks(5, 30), run(3, 100, 85)], [fly(4)], theme="Top speed (Easter: check hall hours)"),
        _w(380, [blocks(5, 30), run(3, 100, 85)], [blocks(1, 30), fly(4)], theme="Top speed peak"),
        _w(220, [blocks(4, 20), run(2, 80, 80)], [blocks(2, 20), fly(2)], flags="easy", theme="Easy week"),
    ],
    "P3": [
        _w(310, [blocks(3, 20)], [blocks(3, 30), fly(2), sixty(1)], flags="test", theme="Test week"),
        _w(400, [run(2, 80, 90), blocks(3, 30)], [fly(3)], theme="Race prep"),
        _w(440, [run(2, 100, 90), blocks(2, 30)], [blocks(1, 30), fly(3)], theme="Race prep"),
        _w(260, [run(1, 80, 90), blocks(2, 30)], [blocks(1, 20), fly(2)], flags="easy", theme="Easy week"),
        _w(460, [run(2, 100, 92), blocks(2, 30)], [sixty(2), blocks(1, 30), fly(1)], theme="Race prep"),
        _w(470, [run(2, 120, 92), blocks(1, 30)], [fly(4)], theme="Race prep"),
        _w(500, [run(1, 120, 95), run(1, 100, 95), blocks(2, 30)], [sixty(2), fly(2)], theme="Race prep peak"),
        _w(300, [run(1, 100, 95), blocks(2, 30)], [blocks(2, 20), fly(2)], flags="easy", theme="Easy week"),
    ],
    "P4": [
        _w(350, [run(1, 80, 95), blocks(2, 30)], [blocks(3, 30), fly(2, 30)], flags="test", theme="Outdoor test"),
        _w(450, [run(1, 120, 95), run(1, 80, 95), blocks(2, 30)], [blocks(2, 20), fly(3)], theme="Race season"),
        _w(350, [blocks(3, 30), sixty(1)], [blocks(2, 20)], RACE_100, theme="100 m race or trial"),
        _w(440, [run(2, 100, 95), blocks(2, 30)], [sixty(2), blocks(2, 30)], theme="Race season"),
        _w(300, [blocks(3, 30), fly(1)], weekend=RACE_100, theme="100 m race or trial"),
        _w(220, [blocks(4, 30)], [fly(2)], flags="easy", theme="Easy week"),
        _w(350, [run(2, 80, 95), blocks(2, 30)], [blocks(1, 30), fly(2)], theme="Race season"),
        _w(420, [run(2, 100, 95), blocks(2, 30)], [sixty(2), blocks(2, 20)], theme="Race season"),
        _w(450, [run(1, 120, 95), run(1, 100, 95), blocks(1, 30)], [fly(4)], theme="Race season"),
        _w(300, [blocks(3, 30), fly(1)], weekend=RACE_100, theme="100 m race or trial"),
        _w(300, [blocks(3, 30), fly(1)], weekend=RACE_100, theme="100 m race or trial"),
        _w(0, flags="easy rest", theme="Reset"),
        _w(0, flags="easy rest", theme="Reset"),
    ],
    "P5": [
        _w(220, [hills(6)], [blocks(4, 30), fly(2)], theme="Power base"),
        _w(270, [hills(8)], [blocks(4, 30), fly(3)], theme="Power base"),
        _w(320, [blocks(4, 20), hills(6)], [blocks(3, 30), fly(3)], theme="Power base"),
        _w(190, [hills(5)], [blocks(3, 30), fly(2)], flags="easy", theme="Easy week"),
        _w(330, [blocks(5, 20), sled(4)], [blocks(1, 30), fly(4)], theme="Power base"),
        _w(360, [blocks(4, 20), run(1, 80, 90)], [fly(4)], theme="Power base"),
        _w(390, [run(2, 80, 90), blocks(1, 30)], [fly(4)], theme="Power base peak"),
        _w(220, [run(1, 80, 90), blocks(2, 20)], [fly(2)], flags="easy", theme="Easy week"),
    ],
    "P6": [
        _w(390, [run(1, 80, 95), blocks(3, 30)], [blocks(2, 30), fly(2), sixty(1)], flags="test", theme="Test week"),
        _w(440, [run(2, 100, 95), blocks(2, 30)], [blocks(1, 30), fly(3)], theme="Speed block"),
        _w(500, [run(1, 120, 95), run(1, 100, 95), blocks(2, 30)], [sixty(2), fly(2)], theme="Speed block peak"),
        _w(450, [run(2, 100, 95), blocks(1, 30)], [sixty(2), fly(2)], theme="Speed block"),
        _w(300, [run(1, 100, 95), blocks(2, 30)], [blocks(2, 20), fly(2)], flags="taper", theme="Taper"),
        _w(200, [blocks(3, 30), fly(1)], weekend=RACE_60, flags="taper", theme="Taper: 60 m race"),
        _w(190, [blocks(3, 30), fly(2)], flags="test taper", theme="Photocell test"),
    ],
}

# --- Session builders ---------------------------------------------------------

LAYOUT = Layout(
    slot_names={
        "S1": "S1 -- Tuesday, own programme (Gneist)",
        "S2": "S2 -- Thursday, main speed day (Gneist)",
        "S3": "S3 -- Sunday power + lift (Gneist, 2 of 3)",
        "S4": "S4 -- Home: trunk + lower-leg circuit",
        "S5": "S5 -- Extra gym day",
    },
    weekday_slots={0: None, 1: "S1", 2: None, 3: "S2", 4: None, 5: "S4", 6: "S3"},
    rest_days={
        0: "Rest or an easy walk.",
        2: "Rest. The hamstrings and calves need it before Thursday.",
        4: "Rest.",
    },
)
LAYOUT_P5 = Layout(
    slot_names=LAYOUT.slot_names,
    weekday_slots={**LAYOUT.weekday_slots, 4: "S5"},
    rest_days={day: note for day, note in LAYOUT.rest_days.items() if day != 4},
)

_TIMING = (
    "Wear the Freelap chip, units exactly on the marks: 30/40/50 m for flying reps, 10/30 m for "
    "starts. Use only the splits between units. Film 2-3 reps from opposite 45 m at 240 fps."
)
_LOGGING = (
    "Use the listed session type even at a group session (GRP-SS is for reps set by the coaches). "
    "Log every rep with distance, run-in, start type, time and timing method."
)
_TEST = (
    "Fresh, no heavy legs for 48 h. First CMJ x3 and standing long jump x3, then the reps below. Log "
    "every attempt to two decimals in kpi_tests with the timing method."
)
_SHIN_GATE = (
    "Do not start until the physio has looked at the shins. If the wait is long: only when the sore "
    "strip has been painless, or nearly so, for three mornings in a row and hopping is painless. "
    "Not ready? Repeat this week in the planner."
)
_STAGE_RULE = (
    "Straight only. Move up only with no pain during, that evening or the "
    "next morning. Before 90%, both legs should feel the same in a slow single-leg RDL."
)


def _reps(reps: tuple, race_day: bool = False) -> list:
    return [(f"Run {i}", f"{rep.label}. Shoes: {shoe_for(rep, race_day)}.") for i, rep in enumerate(reps, 1)]


def _running_items(phase: str, number: int, week: Week, reps: tuple, testing: bool = False) -> list:
    metres = sum(rep.fast_m for rep in reps)
    budget = f"{metres} m in this session; {week.cap} m is the cap for the week." if week.cap else "None this week."
    items = [("Warm-up", sup.WARMUP)]
    if phase == "P1":
        items.append(("Return rule", _STAGE_RULE))
        if number <= 2:
            items.insert(0, ("Before you start", _SHIN_GATE))
    items += _reps(reps, testing)
    items += [
        ("Footwear", sup.FOOTWEAR),
        ("Fast metres", budget),
        ("Stop rules", sup.STOP_RULES),
        ("Shins", sup.SHIN_RULES),
        ("Timing and film", _TIMING),
        ("Logging", _LOGGING),
    ]
    return items


def _tuesday_type(reps: tuple) -> str:
    if any(rep.metres >= 80 and rep.fast_m for rep in reps):
        return "SE-2"
    return "ACC-H" if any(not rep.flat for rep in reps) else "ACC-1"


def _rest_session(text: str) -> dict:
    return {"session_types": [], "items": [("Easy", text)]}


def _tuesday(phase: str, number: int, week: Week) -> dict:
    if not week.tue:
        text = "Strength only: the Sunday session's lift and upper body, light on the hamstring."
        return {"session_types": ["GYM-H"], "items": [("Strength", text)]}
    # A test week without Thursday running (the December photocell test) tests on Tuesday.
    testing = week.has("test") and not week.thu
    items = _running_items(phase, number, week, week.tue, testing)
    if testing:
        items.insert(0, ("Test day", _TEST + " Ask for photocells and an electronic start."))
    items.append(("Lower leg + trunk", sup.TRUNK_SHORT))
    if week.thu:
        items.append(("Two-session week", sup.TWO_SESSION_WEEK[phase]))
    return {"session_types": ["TEST" if testing else _tuesday_type(week.tue)], "items": items}


def _thursday(phase: str, number: int, week: Week) -> dict:
    if not week.thu:
        return _rest_session("Rest, or a 10-minute warm-up routine if a race is close.")
    testing = week.has("test")
    items = _running_items(phase, number, week, week.thu, testing)
    if phase in ("P3", "P4", "P6") and not (testing or week.has("easy")):
        items.append(("SP4", sup.SP4_PRACTICE))
    if testing:
        items.insert(0, ("Test day", _TEST))
    if not week.weekend:
        support = sup.support_for(phase, number, taper=week.has("taper"))
        easy = week.has("easy")
        hamstring = support.hamstring + (" Half the sets this week." if easy else "")
        items += [sup.calf_push(support, easy), ("Hamstrings, after the running", hamstring)]
    items.append(("Missed work", sup.MISSED_WORK))
    return {"session_types": ["TEST" if testing else "MV-1"], "items": items}


def _race_day(week: Week) -> dict:
    return {
        "session_types": ["TEST"],
        "items": [
            ("Race day", "Use a registered meet if you can. No heavy legs or calves in the 5 days before."),
            *_reps(week.weekend, race_day=True),
            ("Logging", "Log the time in kpi_tests or sprint_reps with the timing method and wind."),
        ],
    }


def _sled(support: sup.Support, week: Week) -> str:
    if any("Sled" in rep.label for rep in week.tue):
        return "Skip it: this week's sled work is on Tuesday."
    return support.sled + (" Half the reps this week." if week.has("easy") else "")


def _sunday(phase: str, number: int, week: Week) -> dict:
    if week.weekend:
        return _race_day(week)
    support = sup.support_for(phase, number, taper=week.has("taper"))
    easy = week.has("easy")
    lift = [
        sup.heavy_lift(support, number, easy),
        *sup.hip_thrust(support.hip_thrust, easy),
        sup.soleus(support, easy),
        ("Hip flexion", support.hip_flexion),
        ("Upper body", support.upper),
    ]
    power = [
        ("Drills, med ball", "With the group, in Evo SL."),
        ("Sled, in training spikes", _sled(support, week)),
        ("Jumps, in Evo SL", support.jumps + (" Half of it this week." if easy else "")),
        ("Hamstring rule", "No heavy or long-range hamstring work today: Tuesday's running is 48 h away."),
    ]
    has_jumps = support.jumps != sup.NO_JUMPS
    off_day = [*([("Jumps", "3 sets of the jumps above. Gym sled pushes 4x15 m can replace them.")] if has_jumps else []), *lift]
    return {
        "session_types": ["GYM-E", "GYM-H"],
        "items": [*power, *lift],
        "fallback": [("Sunday off -- 40 min in any gym", off_day)],
    }


def _home(phase: str, number: int, week: Week) -> dict:
    if week.weekend:
        return _rest_session("Day before a race: rest, or a 10-minute warm-up routine. No calf or trunk work.")
    items = [("Trunk", sup.TRUNK_HOME), *sup.LOWER_LEG_CIRCUIT, ("Hip flexor", "Band march holds 2x20 s/leg.")]
    if not week.has("taper"):
        first = phase == "P1" and number <= 2
        items.insert(1, ("Side-stepping lunges", sup.LATERAL_LUNGE_START if first else sup.LATERAL_LUNGE))
    if week.has("easy") or week.has("taper"):
        items.insert(0, ("Dose", "One set of each this week."))
    if week.has("test"):
        items.append(("Calf check", sup.CALF_CHECK))
    return {"session_types": ["OTHER"], "items": items}


def _extra_gym(number: int, week: Week) -> dict:
    exercise = "trap_bar_deadlift" if number % 2 else "back_squat"  # the lift Sunday doesn't use
    sets = 2 if week.has("easy") else 3
    items = [
        ("Second heavy lift", PctLift(exercise, 0.77, f"{sets}x5", "7-8")),
        *sup.hip_thrust(sup.P5_THRUST, week.has("easy")),
        ("Single-leg standing calf raise", f"{2 if week.has('easy') else 3}x6-8/leg, heavy (calf_raise)."),
        ("Upper body", "Bench or press 2 sets, pull-up or row 2 sets."),
        ("Hamstrings", "Light only. The main dose is Thursday."),
    ]
    return {"session_types": ["GYM-H"], "items": items}


def _reset_week(week: Week, slots: tuple) -> dict:
    text = "Reset: rest, bike, walking or easy strength. No running or jumps."
    return {"theme": week.theme, **{slot: _rest_session(text) for slot in slots}}


def _build_week(phase: str, number: int, week: Week) -> dict:
    if week.has("rest"):
        return _reset_week(week, ("S1", "S2", "S3", "S4"))
    sessions = {
        "theme": week.theme,
        "S1": _tuesday(phase, number, week),
        "S2": _thursday(phase, number, week),
        "S3": _sunday(phase, number, week),
        "S4": _home(phase, number, week),
    }
    if phase == "P5":
        sessions["S5"] = _extra_gym(number, week)
    return sessions


def _flagged(weeks: list, *flags: str) -> set:
    return {n for n, week in enumerate(weeks, 1) if any(week.has(flag) for flag in flags)}


def _build_phase(phase: str) -> BlockPlan:
    weeks = RUNNING[phase]
    return BlockPlan(
        key=phase,
        n_weeks=len(weeks),
        weeks={n: _build_week(phase, n, week) for n, week in enumerate(weeks, 1)},
        layout=LAYOUT_P5 if phase == "P5" else LAYOUT,
        deload_weeks=_flagged(weeks, "easy", "taper"),
        test_weeks=_flagged(weeks, "test"),
        start_date=SEASON_START if phase == "P1" else None,
    )


SEASON_2027 = tuple(_build_phase(phase) for phase in RUNNING)
