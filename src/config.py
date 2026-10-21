"""
Configuration for the training log analysis program.

Holds: the Google Sheet data-source URLs, local cache paths, and constants
describing the training program itself (session-type taxonomy, volume
guidelines, block calendar, thresholds for shin/readiness rules, etc.)
pulled from sprint_program.md / block_a_plan.md.

Edit this file when: the Sheet URLs change, new session-type codes are
added to the program, or block date ranges need updating.
"""

from pathlib import Path

# Project root (this file lives in src/) -- CSV caches and generated outputs
# live under it, alongside src/, docs/, etc.
BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "output"
DATA_DIR = BASE_DIR / "data"

# Google Sheet "publish to web" CSV export URLs, one per tab (see docs/url_list.md).
# The Sheet is the source of truth for logging; these CSVs are a local
# cache/offline fallback, refreshed automatically after each successful fetch.
SHEET_URLS = {
    "sessions": "https://docs.google.com/spreadsheets/d/e/2PACX-1vSQItkIZfjc0wANNAZDVthUeuI691TDKLT_LXQ76m87hnYDrERb07ZSI-QrY61RwFrW623v8gxWCCG7/pub?gid=0&single=true&output=csv",
    "sprint_reps": "https://docs.google.com/spreadsheets/d/e/2PACX-1vSQItkIZfjc0wANNAZDVthUeuI691TDKLT_LXQ76m87hnYDrERb07ZSI-QrY61RwFrW623v8gxWCCG7/pub?gid=1071607062&single=true&output=csv",
    "strength_sets": "https://docs.google.com/spreadsheets/d/e/2PACX-1vSQItkIZfjc0wANNAZDVthUeuI691TDKLT_LXQ76m87hnYDrERb07ZSI-QrY61RwFrW623v8gxWCCG7/pub?gid=1221979307&single=true&output=csv",
    "bike_sessions": "https://docs.google.com/spreadsheets/d/e/2PACX-1vSQItkIZfjc0wANNAZDVthUeuI691TDKLT_LXQ76m87hnYDrERb07ZSI-QrY61RwFrW623v8gxWCCG7/pub?gid=1528795842&single=true&output=csv",
    "kpi_tests": "https://docs.google.com/spreadsheets/d/e/2PACX-1vSQItkIZfjc0wANNAZDVthUeuI691TDKLT_LXQ76m87hnYDrERb07ZSI-QrY61RwFrW623v8gxWCCG7/pub?gid=1740171573&single=true&output=csv",
    "daily_log": "https://docs.google.com/spreadsheets/d/e/2PACX-1vSQItkIZfjc0wANNAZDVthUeuI691TDKLT_LXQ76m87hnYDrERb07ZSI-QrY61RwFrW623v8gxWCCG7/pub?gid=1254810421&single=true&output=csv",
    "exercises": "https://docs.google.com/spreadsheets/d/e/2PACX-1vSQItkIZfjc0wANNAZDVthUeuI691TDKLT_LXQ76m87hnYDrERb07ZSI-QrY61RwFrW623v8gxWCCG7/pub?gid=1549232970&single=true&output=csv",
    "weekly_review": "https://docs.google.com/spreadsheets/d/e/2PACX-1vSQItkIZfjc0wANNAZDVthUeuI691TDKLT_LXQ76m87hnYDrERb07ZSI-QrY61RwFrW623v8gxWCCG7/pub?gid=1671952940&single=true&output=csv",
}

# Local cache CSV per table -- used when offline or when a fetch fails, and
# overwritten with fresh data after every successful live fetch.
LOCAL_CACHE = {name: DATA_DIR / f"{name}.csv" for name in SHEET_URLS}

# --- Program structure (from sprint_program.md / block_a_plan.md) ------

# Sprint/speed session-type codes that carry the 150-250 m high-intensity
# volume guideline (Section 4). Tempo, bike and gym sessions are excluded --
# they have their own volume regimes. TEST (KPI test days) is included too:
# the standing-30m/flying-30m reps logged there are genuine max-effort
# sprint distance, same tissue load as any other speed day -- excluding
# them just because the session_type differs was undercounting real volume.
# Jump-category reps logged on the same TEST day (cmj/slj/etc) still don't
# carry distance_m under the current form design (no "Distance (m)"
# question for that category -- see create_forms.gs's addRepDetailItems),
# so sprint_volume_check()'s existing distance_m.notna() filter already
# separates jump from sprint/drill reps without needing an exercise
# name whitelist here.
SPEED_SESSION_TYPES = {
    "ACC-1",
    "ACC-H",
    "ACC-S",
    "MV-1",
    "MV-W",
    "MV-2",
    "SE-1",
    "SE-2",
    "SPE-1",
    "SPE-2",
    "TEST",
}

SPRINT_VOLUME_RANGE_M = (
    150,
    250,
)  # Section 4: total high-intensity distance per session

# Weekly template (Section 3), by session_type rather than weekday -- real
# sessions shift days for logistics/illness/prioritization, and the same
# type code can satisfy more than one slot (e.g. ACC-H covers either the
# Monday speed day or a Friday speed-endurance substitute), so a fixed
# weekday->slot mapping produced false "missing" flags. Adherence instead
# checks that each category below appears at least once per week.
WEEKLY_TEMPLATE_CATEGORIES = {
    "speed_primary": {"ACC-1", "ACC-H", "ACC-S", "MV-1", "MV-2", "MV-W"},
    "speed_secondary": {"SE-1", "SE-2", "SPE-1", "SPE-2", "TEMPO", "BIKE-P", "BIKE-SE"},
    "gym_heavy": {"GYM-H"},
    "gym_explosive": {"GYM-E"},
    "easy_aerobic": {"BIKE-Z"},
}

# Approximate block calendar (Section 2). Rough date ranges used only for
# chart shading / fallback block inference -- the `block` column logged per
# session (sessions.csv) is always the authoritative source when present.
BLOCK_CALENDAR = [
    ("INTRO", "2026-07-13", "2026-07-26"),
    ("A", "2026-07-27", "2026-09-13"),
    ("B", "2026-09-14", "2026-11-01"),
    ("C", "2026-11-02", "2026-12-20"),
    ("WINTER", "2026-12-21", "2027-03-15"),
    ("A2", "2027-03-16", "2027-04-30"),
    ("B2", "2027-05-01", "2027-05-31"),
    ("C2", "2027-06-01", "2027-06-30"),
    ("TIME_TRIALS", "2027-07-01", "2027-07-21"),
]

# Manually-recorded week repeats, per block key -- for when a week gets
# disrupted enough (travel, illness, weather) that the plan should repeat it
# rather than march on: {block_key: [{"date": "YYYY-MM-DD", "reason": "..."}]}.
# `date` is any date that falls inside the disrupted week; block_plan.py's
# locate_plan_week() shifts every later week back by one for each entry,
# so the ISO week *after* the one containing `date` gets the same plan-week
# number again instead of advancing, and the block simply runs a week longer
# (a not-yet-logged next block's start is pushed back to match). Logging is
# unaffected -- sessions.csv keeps whatever real dates/session types get
# logged.
# Add an entry here when it happens; entries can stay forever, they're inert
# once their block is in the past.
BLOCK_WEEK_REPEATS = {
    "A": [
        {
            "date": "2026-09-15",
            "reason": "Travel shifted training days around and weather cancelled "
            "the S1 track session -- week 7 repeats, block continues one week "
            "longer than planned.",
        },
    ],

    "B": [
            {
                "date": "2026-10-12",
                "reason": "Sick kids and busy schedule "
                "the S1 track session -- week 3 repeats, block continues one week "
                "longer than planned.",
            },
        ],
}

# Readiness check (Section 7): convert a HIGH day to LOW if today's SLJ is
# this fraction below the rolling 2-week best.
READINESS_DROP_THRESHOLD = 0.06  # 6%, midpoint of the program's 5-7% guideline
READINESS_ROLLING_DAYS = 14

# Shin traffic light (Section 6): consecutive fully-green weeks needed before
# spike usage can increase to 2x/week.
GREEN_STREAK_FOR_SPIKES = 4

# Within-session sprint fatigue cutoff (Section 1, principle 1): stop the
# session if speed drops more than this fraction from the best rep.
SESSION_FATIGUE_DROPOFF = 0.05  # 5%

# ACWR / monotony rolling windows (days)
ACUTE_WINDOW_DAYS = 7
CHRONIC_WINDOW_DAYS = 28

# How long a just-completed block/year recap stays surfaced on the Overview
# tab, counting from the date of the first session logged for the block/year
# that follows it (the trigger -- see metrics.block_recap/year_recap).
RECAP_WINDOW_DAYS = 7

# e1RM reliability floor/ceiling (metrics.add_e1rm_column). The Epley+RIR
# correction is roughly linear in (reps + RIR), and that linear extrapolation
# is only trustworthy over a modest total -- both RPE-based %1RM charts
# (RTS/Tuchscherer) and rep-max formulas generally stop being meaningful
# past these ranges. A deload set (e.g. 65% load) needs the RIR correction to
# do most of the work to recover a true 1RM, but at that point the correction
# itself is operating in the range these two floors/ceilings rule out -- so
# rather than trying to model that (no formula fixes unreliable input), sets
# outside these bounds get e1rm=NaN, same treatment as missing load/reps.
# Missing RPE is unaffected by MIN_RPE_FOR_E1RM -- that's a separate, already
# -documented fallback (assumed maximal effort), not "known to be low".
MIN_RPE_FOR_E1RM = 6
MAX_REPS_FOR_E1RM = 10

# Exercises where the lifter's own bodyweight moves through the rep in
# addition to any external load (unlike squat/deadlift/bench, where 1RM
# convention tracks bar weight only). e1RM for these adds bodyweight to
# load_kg before applying the RIR formula, then subtracts it back out so
# the reported number stays in "added weight for a 1-rep max" units.
BODYWEIGHT_LOADED_EXERCISES = {"weighted_pullup", "weighted_stepup"}

# Lifts tracked as a multiple of bodyweight (xBW = e1RM / bodyweight, or
# (e1RM + bodyweight) / bodyweight for BODYWEIGHT_LOADED_EXERCISES) -- the
# ones where relative strength is the meaningful number, as opposed to
# accessory/unilateral work.
MAIN_LIFTS = {"back_squat", "bench_press", "trap_bar_deadlift", "weighted_pullup"}

# Long-term e1RM targets (kg), all on the same target date -- edit values or
# the date here as goals evolve. weighted_pullup's target is in the same
# added-weight-only units as its e1rm column (see add_e1rm_column), not
# total load. Progress tracking: metrics.strength_target_progress().
STRENGTH_TARGETS = {
    "back_squat": 180.0,
    "box_squat": 220.0,
    "trap_bar_deadlift": 220.0,
    "bench_press": 140.0,
    "weighted_pullup": 60.0,
}
STRENGTH_TARGET_DATE = "2027-12-31"

# Fallback bodyweight (kg) for the above when daily_log.bodyweight_kg has no
# value logged yet near a given date. Logged values always take priority
# (matched to the nearest date) once bodyweight starts being recorded.
DEFAULT_BODYWEIGHT_KG = 76.0

# --- Bodyweight goal -----------------------------------------------------

# Target loss rate (midpoint of the 250-300 g/week goal). The target
# trajectory is rate-driven from the first logged bodyweight, not pinned to
# hit an exact total -- at this rate from mid-July it comfortably clears the
# "4-5kg by end of year" goal, so the rate is treated as the authoritative
# number and the total/date as a rough expectation, not a hard constraint.
BODYWEIGHT_TARGET_KG_PER_WEEK = 0.275
BODYWEIGHT_GOAL_DATE = "2026-12-31"

# --- Sleep -----------------------------------------------------------------

SLEEP_GOAL_HOURS = 7.5
# Flag an individual night this far below goal (e.g. 6h or less).
SLEEP_SINGLE_NIGHT_DEFICIT_H = 1.5
# Rolling window (days) for accumulated sleep debt (vs. one bad night).
SLEEP_DEBT_WINDOW_DAYS = 4
# Flag accumulated debt over that window above this many hours.
SLEEP_DEBT_THRESHOLD_H = 4.0

# --- Recovery (RHR / HRV / Garmin sleep score) ---------------------------

# Y-axis padding for the recovery charts -- keeps each panel zoomed to a
# sensible band around the logged range rather than an autoscaled range
# that exaggerates day-to-day noise. Sleep score is hard-clipped to its
# defined 0-100 scale; RHR/HRV are clipped at 0 (can't go negative) with no
# upper ceiling, since a spike (illness, hard training) shouldn't get
# clipped out of view.
RHR_CHART_PAD_BPM = 6
HRV_CHART_PAD_MS = 10
SLEEP_SCORE_CHART_PAD = 6
SLEEP_SCORE_MIN = 0
SLEEP_SCORE_MAX = 100

# Garmin sleep score status bands, applied to the 7-day rolling average
# (not single nights -- one bad night shouldn't flip the status).
SLEEP_SCORE_TARGET = 85
SLEEP_SCORE_WARNING_BELOW = 80
SLEEP_SCORE_EXCELLENT_ABOVE = 88

# --- Health status (sickness/injury) & recovery baseline flags -------------
#
# daily_log.health_status: one of these per calendar day, defaulting to
# "none" when blank (data._DEFAULT_VALUES). Drives two things:
#   1. Which days get excluded from the RHR/HRV/sleep-score 28-day baseline
#      window (metrics.recovery_trend) -- a sick/injured day's abnormal
#      reading shouldn't drag the "normal" reference range toward it and
#      dull future sensitivity.
#   2. Which chart gets a red background band (plotting._shade_flagged_days/
#      dashboard's Altair equivalent): "sickness" bands RHR/HRV/sleep score
#      (the metrics it plausibly disturbs), "injury" bands shin score and
#      training load (same reasoning, different system).
HEALTH_STATUS_VALUES = ["none", "sickness", "injury"]
HEALTH_STATUS_NONE = "none"

# Baseline window (days) for the RHR/HRV/sleep-score deviation check -- much
# longer than the existing 7-day "current" trend average, used as the
# reference range that current value is compared against in SDs. One shared
# window for all three rather than per-metric tuning -- simpler to reason
# about, and 28d sits inside the acceptable range for all three.
RECOVERY_BASELINE_WINDOW_DAYS = 28

# Minimum number of non-flagged days required inside the baseline window
# before its mean/SD are considered meaningful enough to compute a z-score
# from -- otherwise a handful of points produces a wild, meaningless SD
# early in the log (or right after a long flagged stretch).
RECOVERY_BASELINE_MIN_DAYS = 10

# How many SDs the current (7-day) value must deviate from the baseline
# mean, in the "bad" direction, to count as an individual flag. 1.0 SD is
# the common threshold in HRV-guided-training literature/apps -- treat as a
# starting point, tune once you have a feel for how often it fires.
RECOVERY_FLAG_SD_THRESHOLD = 1.0

# 2+ simultaneous individual flags (RHR high / HRV low / sleep score low)
# counts as a real combined signal, rather than blending the three into one
# fabricated composite score.
RECOVERY_FLAG_COMBINED_THRESHOLD = 2

# --- Sprint distance estimates (mechanical exponential accel model) --------
#
# v(t) = v_max * (1 - exp(-t/tau)), calibrated from exactly two KPI-test
# bests: the standing 30m test (covers 0-30m) and the flying 30m test, which
# block_a_plan.md's protocol defines as "30m build + 30m timed" -- i.e. its
# timed window covers 30-60m of the *same* continuous run. That gives two
# points on one position-vs-time curve (x(T1)=30, x(T1+T2)=60), enough to
# solve for v_max/tau exactly (metrics._fit_exp_sprint_model) with no
# statistical fitting involved.

# Timing methods, most -> least precise (mirrors create_forms.gs's
# TIMING_METHODS). Used to pick which method to calibrate from when a
# standing-30m and fly-30m best both exist for more than one method --
# never mix methods for the two calibration inputs (hand timing runs
# ~0.2-0.3s fast, per sprint_pr_board's docstring).
TIMING_METHOD_PRIORITY = ["video240", "video60", "freelap", "garmin", "hand", "none"]

# Distances to show an estimate for. 30/60 are the calibration inputs
# themselves (shown as "measured", not modeled); values under 60 are
# interpolated from the fitted curve; values over 60 are extrapolated (see
# SPRINT_ESTIMATE_TOPSPEED_DECAY_PCT).
SPRINT_ESTIMATE_DISTANCES_M = [10, 20, 30, 40, 50, 60, 80, 100]

# Nothing past this is offered. The model has no fatigue/decay term, so
# there's nothing constraining how a longer run falls off top speed --
# past this it would just be a guess wearing a formula. Once 150m_test/
# 300m_test KPI data exists, a second (decaying) exponential segment could
# extend this -- not implemented yet.
SPRINT_ESTIMATE_MAX_DISTANCE_M = 100.0

# Velocity discount applied for the 60m-100m stretch only, since the pure
# accel model would otherwise assume top speed holds forever. A placeholder
# assumption, not fitted -- tune once real times beyond 60m exist to check
# it against.
SPRINT_ESTIMATE_TOPSPEED_DECAY_PCT = 0.02
