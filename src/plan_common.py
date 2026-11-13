"""
Building blocks shared by more than one block's data module:

- Trunk, calf/tib and Nordic text, first written for Block B (block_b_plan.md
  Revision 2) and reused unchanged by Blocks C and D.
- The Gneist weekly layout and its session builders, from
  training_plan_update_blocks_C_D.md (13 Nov 2026): Thursday group sprint
  session (S1) with personal guardrails and fallbacks, Sunday strength +
  power (S3), Monday upper + posterior chain (S5), Tuesday easy bike (S2),
  optional Saturday technical starts (S4). Used from Block B week 6 on.

Like the block data modules, this only depends on block_plan.
"""

from block_plan import Layout

# --- Trunk / calf-tib / Nordics (Block B text, reused by C and D) ----------

TRUNK_A_PHASES = {
    "early": (
        "Pallof press split stance, 2 s hold, 2x8/side; Copenhagen side plank, short "
        "lever (knee), 2x15 s/side; suitcase carry 2x20 m/side @ ~24-28 kg."
    ),
    "wk3": (
        "Pallof press split stance, 2 s hold, 3x8/side; Copenhagen side plank, short "
        "lever, 3x20 s/side; suitcase carry 3x20 m/side @ ~32 kg."
    ),
    "deload": (
        "Pallof press 2x6/side; Copenhagen side plank 2x15 s/side; suitcase carry "
        "2x20 m/side, light."
    ),
    "late": (
        "Pallof press 3x8/side, step-out or heavier; Copenhagen side plank, long lever "
        "(ankle), 3x20-30 s/side; suitcase carry 3x20-30 m/side @ ~36-40 kg."
    ),
}
TRUNK_B_PHASES = {
    "early": (
        "Side plank row 2x8/side; cable chop high-to-low 2x8/side (no twisting at the "
        "hips); dead bug, slow, 2x6/side."
    ),
    "wk3": "Side plank row 3x8/side; cable chop 3x8/side; dead bug 2x8/side.",
    "deload": "Side plank row 2x6/side; cable chop skipped; dead bug 2x6/side.",
    "late": (
        "Side plank row 3x10/side; cable chop 3x8/side, add load; dead bug 2x8/side "
        "with band or light weight."
    ),
}
TRUNK_SUFFIX = (
    " After sprinting/lifting, never before. Progress only when every rep is clean "
    "(no pelvis rotation, no breath-holding strain). Log every set."
)
TRUNK_A_LITE = (
    "1 set of each trunk A exercise (Pallof press, Copenhagen side plank, carry), easy."
)

CALF_TIB = (
    "Straight-leg calf raise 3x6-8, soleus iso holds 3x30-45s, tibialis raises 3x15-20. "
    "Log each as sets (calf_raise, soleus_iso_hold, tibialis_raise), not just the "
    "calf_routine checkbox."
)
CALF_TIB_DELOAD = CALF_TIB + " Deload week: ~60% volume (2 sets instead of 3)."


def nordic(dose: str) -> str:
    return (
        f"Nordic eccentric {dose}: lower as slowly as you can control (3-5 s), catch "
        "with your hands, push back up. Only as much band/hand assist as needed to keep "
        "the lowering controlled; reduce assist before adding reps. Log as nordic_curl."
    )


# --- Gneist layout (Section 1) ----------------------------------------------

GNEIST_LAYOUT = Layout(
    slot_names={
        "S1": "S1 -- Group short-sprint session (Thu, Gneist)",
        "S2": "S2 -- Easy bike (Tue)",
        "S3": "S3 -- Strength + power (Sun, Gneist)",
        "S4": "S4 -- Optional technical starts (Sat)",
        "S5": "S5 -- Upper + posterior chain (Mon)",
    },
    weekday_slots={0: "S5", 1: "S2", 2: None, 3: "S1", 4: None, 5: "S4", 6: "S3"},
    rest_days={
        2: "Rest. Optional 10 min trunk A-lite at home: " + TRUNK_A_LITE,
        4: "Rest, or an easy 20-30 min flush ride -- it's the day after the sprint session.",
    },
)

# Trunk phase per week for Blocks C and D (Section 7).
WINTER_TRUNK_PHASE = {1: "deload", 2: "wk3", 3: "wk3", 4: "late", 5: "deload", 6: "late", 7: "late"}

# --- Thursday group session (Section 4) -------------------------------------

_GROUP_MAIN = (
    "Follow the group program. Log reps, distances, start types and times "
    "(session type GRP-SS)."
)
_EFFORT_CEILING = (
    "60 m runs at ~95%. The last rep is never the max-effort rep -- being over-eager "
    "on the last rep is what caused the hamstring warning on 12 Nov."
)
REP_CAP_EARLY = (
    "Max ~6x60 m, or ~400 m of near-max running, plus 4-6 block starts. Cutting the "
    "coaches' rep count is always allowed; tell them."
)
REP_CAP_GENERAL = "Cutting the coaches' rep count is always allowed; tell them."
_STOP_RULE = (
    "Any hamstring or calf tightness, a 'pinch' during or right after a rep, or a rep "
    "clearly slower than the previous ones: sprinting is done for the day. Drills are fine."
)
_READINESS = (
    "7-day HRV mean under 110 ms, RHR 44 or higher two mornings running, or under 6 h "
    "sleep: cut 1-2 reps, keep intensity and rest."
)
_DELOAD_NOTE = "Attend, but run starts plus 2-3x60 m at ~90%, or the test battery."
NIGGLE_GATE = (
    "A next-morning score of 1+ on shin, calves, Achilles or hamstrings: no pogos, "
    "hurdle hops or depth work that week, Sunday plyos go to the light version, and "
    "Thursday stays at the guardrail minimum with a strict stop rule."
)
KPI_BATTERY = (
    "Test fresh (48 h+ after the last hard session, full warm-up). 1) 30 m from "
    "blocks x2 (30m_block).  2) 30 m standing start x1 (30m_standing).  3) Flying 30 m "
    "x2, 30 m build (fly_30m).  4) Optional: 60 m from blocks x1 (60m_block), only if "
    "fresh after 1-3.  5) Standing long jump x3, CMJ x3 (mat or 240 fps flight time), "
    "bodyweight. Log the timing method on every attempt; on 1-2 photocell reps also "
    "film at 240 fps to measure the video-to-photocell offset. Log the photocell start "
    "setup (first-movement trigger vs beam, distance behind the line) and block settings."
)
_TEST_PLACEMENT = (
    "Ask whether the coaches can time the battery within the group session. Otherwise "
    "run it on Sunday at Gneist instead of the strength session (light that week anyway)."
)
FALLBACK_A_DELOAD = "3 starts x 20 m + 2x60 m @ ~90%."
_FALLBACK_A_LOGGING = (
    "Log with the real session type (ACC-1, MV-1, SPR-60) and substituted = 1. Time "
    "every rep: photocells if available, otherwise 240 fps video; log timing_method."
)
_FALLBACK_B = [
    ("BIKE-P", "6-8x 6-8 s maximal seated-to-standing starts against heavy resistance, 2-3 min rest."),
    ("Or hill sprints", "4-6x 20-30 m, only if the surface is dry and safe."),
    ("Otherwise", "Wall drills + A-skips + 3x3 broad jumps indoors."),
]


def _warmup_addons(pogos) -> str:
    text = "If the group warm-up doesn't include them: arm-swing drill 2x10 s"
    if pogos:
        return text + f", pogos {pogos} (low amplitude, stiff ankles; skip if the niggle gate applies)."
    return text + ". No pogos this week."


def group_session(
    *,
    pogos,
    rep_cap: str,
    fallback_a: list,
    deload: bool = False,
    test: bool = False,
    fallback_b_first: bool = False,
    extra=(),
) -> dict:
    """
    The Thursday S1 dict: external (coach-run), guardrails as the items, and
    Fallback A (track available; `fallback_a` is its [(label, detail)] items)
    and Fallback B (no track) for days the group session can't be attended.
    """
    items = [("Group session", _GROUP_MAIN)]
    if test:
        items += [("KPI test battery", KPI_BATTERY), ("Test day placement", _TEST_PLACEMENT)]
    if deload:
        items.append(("Deload week", _DELOAD_NOTE))
    items += [
        ("Effort ceiling", _EFFORT_CEILING),
        ("Rep caps", rep_cap),
        ("Stop rule", _STOP_RULE),
        ("Readiness", _READINESS),
        ("Warm-up add-ons", _warmup_addons(pogos)),
        ("Niggle gate", NIGGLE_GATE),
        *extra,
    ]
    fallbacks = [
        (
            "Fallback A -- track or indoor straight available",
            [*fallback_a, ("Logging", _FALLBACK_A_LOGGING)],
        ),
        ("Fallback B -- no track (ice, closures, Christmas)", list(_FALLBACK_B)),
    ]
    if fallback_b_first:
        fallbacks.reverse()
    return {
        "session_types": ["GRP-SS"],
        "external": True,
        "items": items,
        "fallback": fallbacks,
    }


# --- Saturday optional technical starts (S4) ---------------------------------


def optional_starts(*, pogos, nordic_light: bool, note: str = "") -> dict:
    warmup = "Drill warm-up + arm swings 2x10 s."
    if pogos:
        warmup += f" Pogos {pogos} (low amplitude, stiff ankles; skip if the niggle gate applies)."
    items = [
        ("Warm-up", warmup),
        (
            "Technical starts",
            "4-6 block starts x 10-20 m at moderate effort, at Gneist if you have "
            "access, else skip. Skip if anything is sore or if Thursday was a big "
            "session." + (f" {note}" if note else ""),
        ),
    ]
    if nordic_light:
        items.append(("Nordics (light dose)", nordic("2x3")))
    items.append(("Trunk A-lite", TRUNK_A_LITE))
    return {"session_types": ["ACC-T"], "items": items}


# --- Tuesday, Sunday and Monday shared text ----------------------------------

S2_WINTER = (
    "40-50 min Z1-Z2, conversational pace. Skip Gneist's Tuesday speed-endurance "
    "group -- not the focus yet."
)
S2_WINTER_DELOAD = "30 min Z1-Z2, conversational pace (deload week)."

SUNDAY_LOGGING = (
    "Log as two sessions the same day: GYM-E for the jumps/throws, GYM-H for the "
    "lifts. Four days before Thursday -- the only heavy lower-body day of the week."
)
MONDAY_NOTE = "Three days before Thursday: keep it moderate, no grinding. Log as GYM-U."
