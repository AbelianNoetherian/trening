"""
Statistics, estimates and rule-based checks computed from the training log.

Every function takes plain pandas DataFrames (as produced by data.py) and
returns a DataFrame, dict, or scalar -- no classes, no hidden state. Most
functions guard against sparse/missing data by returning an empty result
(with an explanatory 'note') rather than raising, since the log will be
sparse for a while.
"""

from typing import Callable, Optional

import numpy as np
import pandas as pd

import config


# --- Strength: estimated 1RM & volume load ------------------------------


def _lookup_bodyweight(
    dates: pd.Series, daily_log_df: Optional[pd.DataFrame]
) -> pd.Series:
    """
    Bodyweight (kg) per row, matched to the nearest date with a logged
    daily_log.bodyweight_kg value. Falls back to config.DEFAULT_BODYWEIGHT_KG
    for rows with no nearby logged value (or no daily_log_df at all).
    """
    fallback = pd.Series(config.DEFAULT_BODYWEIGHT_KG, index=dates.index, dtype=float)
    if daily_log_df is None:
        return fallback

    bw_log = (
        daily_log_df[["date", "bodyweight_kg"]]
        .dropna(subset=["date", "bodyweight_kg"])
        .sort_values("date")
    )
    if bw_log.empty:
        return fallback

    left = pd.DataFrame({"date": dates}).reset_index().dropna(subset=["date"])
    matched = pd.merge_asof(
        left.sort_values("date"), bw_log, on="date", direction="nearest"
    )
    result = fallback.copy()
    result.loc[matched["index"]] = matched["bodyweight_kg"].to_numpy()
    return result


def add_e1rm_column(
    strength_df: pd.DataFrame, daily_log_df: Optional[pd.DataFrame] = None
) -> pd.DataFrame:
    """
    Add an 'e1rm' column estimating 1RM per set from load, reps and RPE.

    Uses an Epley formula adjusted for reps-in-reserve (RIR = 10 - RPE):
        e1RM = total_load * (1 + (reps + RIR) * 0.0333)
    where total_load is load_kg, except for config.BODYWEIGHT_LOADED_EXERCISES
    (weighted_pullup, weighted_stepup), where the lifter's own bodyweight also
    moves through the rep: total_load = load_kg + bodyweight, and bodyweight
    is subtracted back out of the result so 'e1rm' stays in "added weight for
    a 1-rep max" units. Applying the formula to load_kg alone for those
    exercises badly understates e1RM -- the RIR correction is a percentage of
    total_load, so shrinking the base to just the added plates (e.g. 10kg on
    a weighted pullup) shrinks the correction to near-nothing, even though
    the true 1RM headroom (on bodyweight-plus-load) is large. Bodyweight
    comes from daily_log.bodyweight_kg via _lookup_bodyweight.

    If RPE is missing, RIR is assumed 0 (i.e. the set is treated as maximal
    effort) -- this will under-estimate e1RM for missing-RPE submax sets, so
    logging RPE matters for this metric. This is a rough trend proxy, not a
    literal 1RM prediction -- treat it as directionally useful, not exact.

    Sets with a logged RPE below config.MIN_RPE_FOR_E1RM, or more reps than
    config.MAX_REPS_FOR_E1RM, get e1rm=NaN instead of a number -- e.g. a
    deload set (light load, low RPE) needs the RIR correction to do most of
    the work to recover a true 1RM, but that's exactly the regime where the
    linear Epley+RIR extrapolation is no longer reliable (see config.py's
    comment). Excluding those points leaves a gap in the e1RM trend rather
    than a misleading dip that reads as lost strength.
    """
    df = strength_df.copy()
    is_bw_loaded = df["exercise"].isin(config.BODYWEIGHT_LOADED_EXERCISES)
    bodyweight = _lookup_bodyweight(df["date"], daily_log_df)

    total_load = pd.Series(
        np.where(is_bw_loaded, df["load_kg"] + bodyweight, df["load_kg"]),
        index=df.index,
    )
    rir = (10 - df["rpe"]).clip(lower=0).fillna(0)
    e1rm_total = total_load * (1 + (df["reps"].fillna(0) + rir) * 0.0333)
    e1rm = pd.Series(
        np.where(is_bw_loaded, e1rm_total - bodyweight, e1rm_total), index=df.index
    )

    invalid = (
        df["load_kg"].isna()
        | df["reps"].isna()
        | (df["load_kg"] <= 0)
        | (df["reps"] <= 0)
        | (df["rpe"].notna() & (df["rpe"] < config.MIN_RPE_FOR_E1RM))
        | (df["reps"] > config.MAX_REPS_FOR_E1RM)
    )
    df["e1rm"] = e1rm.where(~invalid)
    return df


def e1rm_trend(
    strength_full: pd.DataFrame,
    exercise: str,
    daily_log_df: Optional[pd.DataFrame] = None,
) -> pd.DataFrame:
    """Best (max) estimated e1RM per session date, for one exercise, sorted by date."""
    df = strength_full if "e1rm" in strength_full else add_e1rm_column(strength_full, daily_log_df)
    df = df[(df["exercise"] == exercise) & df["e1rm"].notna() & df["date"].notna()]
    if df.empty:
        return pd.DataFrame(columns=["date", "e1rm"])
    return df.groupby("date", as_index=False)["e1rm"].max().sort_values("date")


def xbw_trend(
    strength_full: pd.DataFrame,
    exercise: str,
    daily_log_df: Optional[pd.DataFrame] = None,
) -> pd.DataFrame:
    """
    Best e1RM per session date expressed as a multiple of bodyweight (xBW),
    for one of config.MAIN_LIFTS. For config.BODYWEIGHT_LOADED_EXERCISES
    (weighted_pullup here), e1rm is added-weight-only (see add_e1rm_column),
    so the numerator is bodyweight + e1rm -- the total load actually being
    moved -- rather than e1rm alone; everything else uses e1rm directly.
    """
    e1rm_df = e1rm_trend(strength_full, exercise, daily_log_df)
    if e1rm_df.empty:
        return pd.DataFrame(columns=["date", "xbw"])
    bodyweight = _lookup_bodyweight(e1rm_df["date"], daily_log_df)
    is_bw_loaded = exercise in config.BODYWEIGHT_LOADED_EXERCISES
    total_load = e1rm_df["e1rm"] + bodyweight if is_bw_loaded else e1rm_df["e1rm"]
    df = e1rm_df.copy()
    df["xbw"] = total_load / bodyweight
    return df[["date", "xbw"]]


def strength_target_progress(
    strength_full: pd.DataFrame,
    exercise: str,
    daily_log_df: Optional[pd.DataFrame] = None,
    min_points: int = 3,
) -> dict:
    """
    Progress toward a long-term e1RM target (config.STRENGTH_TARGETS /
    config.STRENGTH_TARGET_DATE) for one exercise, using the same e1RM trend
    as the strength charts. Projects the date the linear trend would cross
    the target -- solving the fitted line for x given y=target -- rather
    than predicting a value at a fixed date, since what matters here is
    *when* you'd hit it at the current rate of progress, not where you'd be
    on some arbitrary date.

    Returns a dict with target_kg, current_kg, progress_pct,
    projected_hit_date, on_pace (bool, None if no projection could be made)
    and a note explaining any missing piece.
    """
    target_kg = config.STRENGTH_TARGETS.get(exercise)
    if target_kg is None:
        return {"note": f"No target configured for {exercise}."}

    base = {
        "exercise": exercise,
        "target_kg": target_kg,
        "target_date": pd.Timestamp(config.STRENGTH_TARGET_DATE),
        "current_kg": None,
        "progress_pct": None,
        "projected_hit_date": None,
        "on_pace": None,
        "n_points": 0,
    }

    e1rm_df = e1rm_trend(strength_full, exercise, daily_log_df)
    if e1rm_df.empty:
        return {**base, "note": "No e1RM data logged yet."}

    current_kg = float(e1rm_df["e1rm"].iloc[-1])
    base["current_kg"] = current_kg
    base["progress_pct"] = 100 * current_kg / target_kg
    base["n_points"] = len(e1rm_df)

    if current_kg >= target_kg:
        return {**base, "on_pace": True, "note": "Target already met."}

    if len(e1rm_df) < min_points:
        return {
            **base,
            "note": f"Need >= {min_points} logged e1RM points for a trend projection; have {len(e1rm_df)}.",
        }

    x = e1rm_df["date"].map(pd.Timestamp.toordinal).to_numpy(dtype=float)
    y = e1rm_df["e1rm"].to_numpy(dtype=float)
    if np.all(x == x[0]):
        return {**base, "note": "All logged points share a date -- can't fit a trend."}

    slope, intercept = np.polyfit(x, y, 1)
    if not np.isfinite(slope) or slope <= 0:
        return {
            **base,
            "on_pace": False,
            "note": "Flat or declining trend -- can't project a hit date.",
        }

    hit_ordinal = (target_kg - intercept) / slope
    horizon_ordinal = pd.Timestamp("2099-12-31").toordinal()
    if hit_ordinal > horizon_ordinal:
        return {
            **base,
            "on_pace": False,
            "note": "At the current rate, the projected hit date is beyond a reasonable horizon.",
        }

    projected_hit_date = pd.Timestamp.fromordinal(round(hit_ordinal))
    return {
        **base,
        "projected_hit_date": projected_hit_date,
        "on_pace": bool(projected_hit_date <= base["target_date"]),
        "note": f"Linear trend extrapolation from {len(e1rm_df)} points.",
    }


def volume_load(
    strength_full: pd.DataFrame, exercise: Optional[str] = None, freq: str = "W-MON"
) -> pd.DataFrame:
    """
    Total volume load (load_kg * reps, summed) bucketed by date (weekly by
    default). If exercise is None, sums across all strength exercises.

    For the default weekly freq, label="left"/closed="left" makes the bucket
    Monday-Sunday and labels it with that Monday -- plain freq="W-MON" would
    bucket Tuesday-Monday instead (pandas' "W-MON" anchors a week to *end* on
    Monday, not start on it) and silently misalign this from the program's
    Mon-Sun weekly template (sprint_program.md Section 3).
    """
    df = strength_full.copy()
    if exercise is not None:
        df = df[df["exercise"] == exercise]
    df = df[df["date"].notna() & df["load_kg"].notna() & df["reps"].notna()]
    if df.empty:
        return pd.DataFrame(columns=["date", "volume"])
    df["volume"] = df["load_kg"] * df["reps"]
    grouped = (
        df.groupby(pd.Grouper(key="date", freq=freq, label="left", closed="left"))[
            "volume"
        ]
        .sum()
        .reset_index()
    )
    return grouped


# --- Sprint: PRs, velocity, fatigue, predictions ------------------------


def add_velocity_column(sprint_full: pd.DataFrame) -> pd.DataFrame:
    """Add a 'velocity_mps' column (distance_m / time_s) where both are valid."""
    df = sprint_full.copy()
    valid = (df["distance_m"] > 0) & (df["time_s"] > 0)
    df["velocity_mps"] = (df["distance_m"] / df["time_s"]).where(valid)
    return df


def sprint_pr_board(sprint_full: pd.DataFrame) -> pd.DataFrame:
    """
    Best (lowest) time per (exercise, distance_m, timing_method) -- mirrors
    the v_sprint_pr view in sprint_tracking_schema.sql. Never compare times
    across timing methods (hand timing runs ~0.2-0.3s fast).
    """
    df = sprint_full[(sprint_full["time_s"] > 0) & (sprint_full["distance_m"] > 0)]
    if df.empty:
        return pd.DataFrame(
            columns=[
                "exercise",
                "distance_m",
                "timing_method",
                "best_time_s",
                "n_reps",
                "last_date",
            ]
        )
    grouped = (
        df.groupby(["exercise", "distance_m", "timing_method"])
        .agg(
            best_time_s=("time_s", "min"),
            n_reps=("time_s", "count"),
            last_date=("date", "max"),
        )
        .reset_index()
    )
    return grouped.sort_values(["exercise", "distance_m"])


def session_fatigue_dropoff(sprint_full: pd.DataFrame) -> pd.DataFrame:
    """
    Within-session velocity drop-off: (best rep velocity - last rep velocity)
    / best rep velocity, per comparable rep group. Flags groups that likely should have
    ended earlier per the program's "stop if speed drops >5%" rule
    (Section 1, principle 1). Only considers timed sprint reps (excludes
    jumps, which have no distance_m/time_s).
    """
    df = add_velocity_column(sprint_full)
    df = df[df["velocity_mps"].notna()]
    group_cols = ["session_id", "exercise", "distance_m", "timing_method"]
    group_cols += [col for col in ("start_type", "run_in_m") if col in df]
    columns = group_cols + ["date", "n_reps", "dropoff_pct", "exceeded_threshold"]
    if df.empty:
        return pd.DataFrame(columns=columns)

    rows = []
    for keys, group in df.sort_values("rep_no").groupby(group_cols, dropna=False):
        velocities = group["velocity_mps"].to_numpy()
        if len(velocities) < 2:
            continue
        best_v = velocities.max()
        last_v = velocities[-1]
        dropoff = (best_v - last_v) / best_v if best_v > 0 else np.nan
        rows.append(
            {
                **dict(zip(group_cols, keys)),
                "date": group["date"].iloc[0],
                "n_reps": len(velocities),
                "dropoff_pct": dropoff,
                "exceeded_threshold": bool(
                    np.isfinite(dropoff) and dropoff > config.SESSION_FATIGUE_DROPOFF
                ),
            }
        )
    return pd.DataFrame(rows, columns=columns)


def _linear_fit_predict(x: np.ndarray, y: np.ndarray, x_target: float) -> dict:
    """Fit y = a*x + b via least squares, predict at x_target, return fit quality."""
    if len(x) < 2 or np.all(x == x[0]):
        return {"prediction": np.nan, "r_squared": np.nan, "n_points": len(x)}
    coeffs = np.polyfit(x, y, 1)
    predicted = np.polyval(coeffs, x_target)
    fitted = np.polyval(coeffs, x)
    ss_res = np.sum((y - fitted) ** 2)
    ss_tot = np.sum((y - np.mean(y)) ** 2)
    r_squared = 1 - ss_res / ss_tot if ss_tot > 0 else np.nan
    return {
        "prediction": float(predicted),
        "r_squared": float(r_squared),
        "n_points": len(x),
    }


def predict_time_via_trend(
    sprint_full: pd.DataFrame,
    exercise: str,
    distance_m: float,
    timing_method: str,
    target_date: Optional[pd.Timestamp] = None,
    min_points: int = 3,
) -> dict:
    """
    Rough "for fun" prediction of a future max-effort time for one
    (exercise, distance, timing_method), by linearly extrapolating past
    times against date. Only ever compares like-for-like timing methods.

    Returns a dict with 'prediction' (time_s), 'r_squared', 'n_points' and a
    'note' -- with n_points < min_points the prediction is np.nan and the
    note explains why (there just isn't enough data yet).
    """
    df = sprint_full[
        (sprint_full["exercise"] == exercise)
        & (sprint_full["distance_m"] == distance_m)
        & (sprint_full["timing_method"] == timing_method)
        & sprint_full["time_s"].notna()
        & sprint_full["date"].notna()
    ].sort_values("date")

    if len(df) < min_points:
        return {
            "prediction": np.nan,
            "r_squared": np.nan,
            "n_points": len(df),
            "note": f"Need >= {min_points} timed reps for this exercise/distance/method; have {len(df)}.",
        }

    if target_date is None:
        target_date = df["date"].max() + pd.Timedelta(days=28)

    x = df["date"].map(pd.Timestamp.toordinal).to_numpy(dtype=float)
    y = df["time_s"].to_numpy(dtype=float)
    result = _linear_fit_predict(x, y, float(pd.Timestamp(target_date).toordinal()))
    result["note"] = (
        f"Linear trend extrapolation to {pd.Timestamp(target_date).date()}."
    )
    result["target_date"] = pd.Timestamp(target_date)
    return result


def predict_time_via_intensity(
    sprint_full: pd.DataFrame, exercise: str, distance_m: float, min_points: int = 5,
    *, timing_method: Optional[str] = None,
) -> dict:
    """
    Alternative "for fun" prediction: regress velocity against logged
    intensity_pct across sub-max reps, extrapolate to 100% intensity, and
    convert back to a predicted time over the given distance. Independent
    of predict_time_via_trend -- useful as a second, cross-checking estimate.
    Note intensity_pct is a planned/subjective effort level, not a measured
    quantity, so treat this as an even rougher estimate than the trend one.
    """
    df = add_velocity_column(sprint_full)
    df = df[
        (df["exercise"] == exercise)
        & (df["distance_m"] == distance_m)
        & df["velocity_mps"].notna()
        & df["intensity_pct"].notna()
    ]
    if timing_method is not None:
        df = df[df["timing_method"] == timing_method]
    elif df["timing_method"].nunique(dropna=False) > 1:
        return {
            "prediction": np.nan, "r_squared": np.nan, "n_points": len(df),
            "note": "Choose one timing method; mixed-method intensity predictions are not comparable.",
        }

    if len(df) < min_points:
        return {
            "prediction": np.nan,
            "r_squared": np.nan,
            "n_points": len(df),
            "note": f"Need >= {min_points} reps with logged intensity_pct; have {len(df)}.",
        }

    x = df["intensity_pct"].to_numpy(dtype=float)
    y = df["velocity_mps"].to_numpy(dtype=float)
    fit = _linear_fit_predict(x, y, 100.0)
    predicted_velocity = fit["prediction"]
    predicted_time = (
        distance_m / predicted_velocity
        if predicted_velocity and predicted_velocity > 0
        else np.nan
    )
    return {
        "prediction": predicted_time,
        "r_squared": fit["r_squared"],
        "n_points": fit["n_points"],
        "note": "Velocity-vs-intensity_pct regression, extrapolated to 100% intensity.",
    }


# --- Sprint distance estimates: mechanical exponential accel model -------
#
# v(t) = v_max * (1 - exp(-t/tau)), calibrated from exactly two KPI-test
# bests (standing 30m + flying 30m -- see config.py's comment on why those
# two give an exact two-point calibration, not an approximation). This is
# deliberately NOT a statistical fit across many points -- with sparse data,
# a formula with clear assumptions is more honest than a regression dressed
# up as one.


def _exp_position(t: float, v_max: float, tau: float) -> float:
    """Position at time t under v(t) = v_max * (1 - exp(-t/tau))."""
    return v_max * (t - tau * (1 - np.exp(-t / tau)))


def _fit_exp_sprint_model(
    t1: float, t2: float, d1: float = 30.0, d2: float = 30.0
) -> Optional[tuple]:
    """
    Solve for (v_max, tau) given a first segment covering d1 in t1 seconds,
    immediately followed by a second segment covering a further d2 in a
    further t2 seconds -- i.e. x(t1)=d1 and x(t1+t2)=d1+d2. For a fixed tau,
    the first equation is linear in v_max, which reduces the system to a
    single-variable root-find on tau (bisection) rather than a general 2D
    solve -- avoids pulling in scipy for something this simple. Returns None
    if the two times don't bracket a root in a physically sane tau range
    (0.05-20s), e.g. from a logging error (t2 >= t1 for two 30m segments
    would be a deceleration, not plausible for a 30m-60m flying split).
    """

    def residual(tau: float) -> tuple:
        bracket1 = t1 - tau * (1 - np.exp(-t1 / tau))
        v_max = d1 / bracket1
        predicted_total = _exp_position(t1 + t2, v_max, tau)
        return predicted_total - (d1 + d2), v_max

    lo, hi = 0.05, 20.0
    r_lo, _ = residual(lo)
    r_hi, _ = residual(hi)
    if (r_lo > 0) == (r_hi > 0):
        return None
    for _ in range(100):
        mid = (lo + hi) / 2
        r_mid, _ = residual(mid)
        if (r_lo > 0) == (r_mid > 0):
            lo, r_lo = mid, r_mid
        else:
            hi = mid
    tau = (lo + hi) / 2
    _, v_max = residual(tau)
    return float(v_max), float(tau)


def _time_for_distance(
    distance_m: float, v_max: float, tau: float, hi: float = 30.0
) -> float:
    """Invert x(t)=distance_m for t via bisection (x(t) is monotonically increasing in t for t>0)."""
    lo_t, hi_t = 0.0, hi
    for _ in range(100):
        mid = (lo_t + hi_t) / 2
        if _exp_position(mid, v_max, tau) < distance_m:
            lo_t = mid
        else:
            hi_t = mid
    return (lo_t + hi_t) / 2


def _sprint_estimate_curve(
    v_max: float,
    tau: float,
    t1: float,
    t2: float,
    max_distance: float,
    decay_pct: float,
    n: int = 80,
) -> pd.DataFrame:
    """Dense (distance_m, time_s) sample of the fitted/extrapolated curve, for plotting a smooth line rather than just the discrete config.SPRINT_ESTIMATE_DISTANCES_M points."""
    discounted_v = v_max * (1 - decay_pct)
    step = max_distance / n
    points = []
    for i in range(1, n + 1):
        d = step * i
        if d <= 60.0:
            t = _time_for_distance(d, v_max, tau)
        else:
            t = (t1 + t2) + (d - 60.0) / discounted_v
        points.append({"distance_m": d, "time_s": t})
    return pd.DataFrame(points)


# create_forms.gs's dropdown offers "fly_30m", but that breaks the
# distance-first pattern "30m_standing" itself uses -- a row typed directly
# into the sheet (bypassing the Form's dropdown, as any manual edit does)
# naturally tends to land on "30m_fly" instead. Both spellings are accepted
# and normalized to "fly_30m" internally so a typed row isn't silently
# ignored.
_FLY_30M_TEST_NAMES = {"fly_30m", "30m_fly"}


def sprint_distance_estimates(kpi_tests_df: pd.DataFrame) -> dict:
    """
    Mechanical (not statistical) sprint-time estimates for distances beyond
    what's actually been tested, from the standing-30m and flying-30m KPI
    tests only (config.KPI_TESTS' '30m_standing'/'fly_30m', or '30m_fly' --
    see _FLY_30M_TEST_NAMES -- not regular training sprint_reps, which mix
    in submax/fatigued efforts that would pollute a "how fast can you
    actually go" calibration).

    Fits v(t) = v_max*(1 - exp(-t/tau)) against the best logged time for
    each test (see _fit_exp_sprint_model), requiring both to share the same
    timing_method (config.TIMING_METHOD_PRIORITY breaks ties when more than
    one method has both) -- mixing methods would bake in hand-timing's
    ~0.2-0.3s bias. Returns estimates for config.SPRINT_ESTIMATE_DISTANCES_M:
    30m comes back as "measured", 60m as a combined calibration from two
    separate tests, distances under 60m as "interpolated" from the fitted curve,
    and distances over 60m (up to config.SPRINT_ESTIMATE_MAX_DISTANCE_M) as
    "extrapolated" with an explicit top-speed decay discount (config.
    SPRINT_ESTIMATE_TOPSPEED_DECAY_PCT) -- the pure model has no fatigue
    term and would otherwise assume top speed holds forever. Nothing past
    that max distance is offered; see config.py's comment on why.

    Returns {"available": False, "note": ...} when there isn't a same-method
    standing-30m + flying-30m pair yet.
    """
    df = kpi_tests_df[
        kpi_tests_df["test"].isin({"30m_standing"} | _FLY_30M_TEST_NAMES)
        & kpi_tests_df["value"].notna()
        & kpi_tests_df["timing_method"].notna()
    ].copy()
    if not df.empty:
        df["test"] = df["test"].replace(
            {name: "fly_30m" for name in _FLY_30M_TEST_NAMES}
        )
    if df.empty:
        return {
            "available": False,
            "note": "No 30m_standing/fly_30m KPI tests logged yet.",
        }

    bests = (
        df.sort_values("value")
        .groupby(["test", "timing_method"], as_index=False)
        .first()[["test", "timing_method", "value", "date"]]
    )
    standing = bests[bests["test"] == "30m_standing"].set_index("timing_method")
    flying = bests[bests["test"] == "fly_30m"].set_index("timing_method")
    shared_methods = [
        m
        for m in config.TIMING_METHOD_PRIORITY
        if m in standing.index and m in flying.index
    ]
    if not shared_methods:
        return {
            "available": False,
            "note": "Need a 30m_standing and a fly_30m KPI test logged with the same timing_method.",
        }

    method = shared_methods[0]
    t1 = float(standing.loc[method, "value"])
    t2 = float(flying.loc[method, "value"])
    fit = _fit_exp_sprint_model(t1, t2)
    if fit is None:
        return {
            "available": False,
            "note": f"Couldn't fit the model to the logged times (t1={t1}s, t2={t2}s look implausible for 30m+30m).",
        }
    v_max, tau = fit

    estimates = []
    for distance_m in config.SPRINT_ESTIMATE_DISTANCES_M:
        if distance_m > config.SPRINT_ESTIMATE_MAX_DISTANCE_M:
            continue
        if distance_m == 30.0:
            time_s, basis = t1, "measured"
        elif distance_m == 60.0:
            time_s, basis = t1 + t2, "combined calibration"
        elif distance_m < 60.0:
            time_s, basis = _time_for_distance(distance_m, v_max, tau), "interpolated"
        else:
            discounted_v = v_max * (1 - config.SPRINT_ESTIMATE_TOPSPEED_DECAY_PCT)
            time_s = (t1 + t2) + (distance_m - 60.0) / discounted_v
            basis = "extrapolated"
        estimates.append({"distance_m": distance_m, "time_s": time_s, "basis": basis})

    curve = _sprint_estimate_curve(
        v_max,
        tau,
        t1,
        t2,
        config.SPRINT_ESTIMATE_MAX_DISTANCE_M,
        config.SPRINT_ESTIMATE_TOPSPEED_DECAY_PCT,
    )

    return {
        "available": True,
        "v_max_mps": v_max,
        "tau_s": tau,
        "timing_method": method,
        "standing_30m_s": t1,
        "flying_30m_s": t2,
        "calibration_dates": {
            "30m_standing": standing.loc[method, "date"],
            "fly_30m": flying.loc[method, "date"],
        },
        "estimates": estimates,
        "curve": curve,
    }


# --- Training load: session-RPE load, ACWR, monotony/strain -------------


def training_load_daily(sessions_df: pd.DataFrame, through=None) -> pd.Series:
    """
    Daily training load using the session-RPE method (session_rpe *
    duration_min, summed across sessions per day). Missing RPE/duration on a
    given session contributes 0 for that session, not a dropped day.
    """
    df = sessions_df.copy()
    df["load"] = df["session_rpe"].fillna(0) * df["duration_min"].fillna(0)
    df = df[df["date"].notna()]
    if df.empty:
        return pd.Series(dtype=float, name="load")
    daily = df.groupby("date")["load"].sum().sort_index()
    end = max(daily.index.max(), pd.Timestamp(through)) if through is not None else daily.index.max()
    full_range = pd.date_range(daily.index.min(), end, freq="D")
    return daily.reindex(full_range, fill_value=0.0).rename("load")


def acwr(daily_load: pd.Series) -> pd.DataFrame:
    """
    Acute:chronic workload ratio -- rolling 7-day mean load / rolling 28-day
    mean load. Commonly cited injury-risk heuristic (evidence is mixed, but
    relevant given your shin/tissue-tolerance history) -- values well above
    ~1.5 suggest load rose faster than the body has adapted to recently.
    """
    if daily_load.empty:
        return pd.DataFrame(columns=["date", "acute", "chronic", "acwr"])
    acute = daily_load.rolling(f"{config.ACUTE_WINDOW_DAYS}D", min_periods=1).mean()
    chronic = daily_load.rolling(f"{config.CHRONIC_WINDOW_DAYS}D", min_periods=1).mean()
    ratio = acute / chronic.replace(0, np.nan)
    return pd.DataFrame(
        {
            "date": daily_load.index,
            "acute": acute.values,
            "chronic": chronic.values,
            "acwr": ratio.values,
        }
    )


def monotony_strain(daily_load: pd.Series) -> pd.DataFrame:
    """
    Weekly training monotony (mean/stdev of daily load) and strain
    (monotony * weekly total load) -- Foster's method. High monotony (very
    even daily loading, little variation) combined with high strain is
    associated with elevated overtraining/illness risk in the literature.
    """
    if daily_load.empty:
        return pd.DataFrame(columns=["week", "monotony", "strain"])
    # label="left"/closed="left" makes the bucket Monday-Sunday, labeled by
    # that Monday -- plain "W-MON" bucket Tuesday-Monday instead (pandas'
    # "W-MON" anchors a week to *end* on Monday), misaligning this from the
    # program's Mon-Sun weekly template.
    weekly_mean = daily_load.resample("W-MON", label="left", closed="left").mean()
    weekly_std = daily_load.resample("W-MON", label="left", closed="left").std()
    weekly_sum = daily_load.resample("W-MON", label="left", closed="left").sum()
    monotony = weekly_mean / weekly_std.replace(0, np.nan)
    strain = monotony * weekly_sum
    return pd.DataFrame(
        {
            "week": weekly_mean.index.strftime("%Y-%m-%d"),
            "monotony": monotony.values,
            "strain": strain.values,
        }
    )


# --- Shin / readiness ----------------------------------------------------


def daily_shin_series(
    daily_log_df: pd.DataFrame, sessions_df: pd.DataFrame
) -> pd.Series:
    """
    Combine daily_log.shin_score and sessions.shin_score_pre/post into one
    'worst score of the day' series, indexed by date.
    """
    from_daily = daily_log_df[["date", "shin_score"]].dropna(subset=["date"])

    sess = (
        sessions_df[["date", "shin_score_pre", "shin_score_post"]]
        .dropna(subset=["date"])
        .copy()
    )
    sess["shin_score"] = sess[["shin_score_pre", "shin_score_post"]].max(
        axis=1, skipna=True
    )
    from_sessions = sess[["date", "shin_score"]]

    combined = pd.concat([from_daily, from_sessions], ignore_index=True).dropna(
        subset=["shin_score"]
    )
    if combined.empty:
        return pd.Series(dtype=float, name="shin_score")
    return combined.groupby("date")["shin_score"].max().sort_index()


def niggle_gate(
    daily_log_df: pd.DataFrame, today: Optional[pd.Timestamp] = None
) -> dict:
    """
    The niggle gate (training_plan_update_blocks_C_D.md Section 6): any
    next-morning body-part score >= config.NIGGLE_GATE_SCORE logged this ISO
    week (Mon-today) means plyos go light and Thursday's stop rule is strict
    for the rest of the week. Covers whichever config.NIGGLE_SCORE_COLUMNS
    exist in daily_log (shin_score always does). Returns {"active",
    "flags": {body part: worst score this week}, "missing_columns"}.
    """
    today = pd.Timestamp(today if today is not None else config.today()).normalize()
    week_start = today - pd.Timedelta(days=today.weekday())
    present = [c for c in config.NIGGLE_SCORE_COLUMNS if c in daily_log_df.columns]
    week = daily_log_df[
        daily_log_df["date"].notna()
        & (daily_log_df["date"] >= week_start)
        & (daily_log_df["date"] <= today)
    ]
    flags = {}
    for col in present:
        worst = week[col].max()
        if pd.notna(worst) and worst >= config.NIGGLE_GATE_SCORE:
            flags[config.NIGGLE_SCORE_COLUMNS[col]] = int(worst)
    return {
        "active": bool(flags),
        "flags": flags,
        "missing_columns": [c for c in config.NIGGLE_SCORE_COLUMNS if c not in present],
    }


def green_streak_weeks(shin_series: pd.Series) -> int:
    """
    Count consecutive most-recent ISO weeks (ending at the latest logged
    week) where the worst shin score logged was 0 ("green"). A week with no
    data at all breaks the streak (conservative -- unknown != green).
    Feeds the program's rule: 4+ consecutive green weeks -> spikes 2x/week.
    """
    if shin_series.empty:
        return 0
    # label="left"/closed="left": Monday-Sunday buckets labeled by that
    # Monday -- see monotony_strain's comment on why plain "W-MON" is wrong.
    weekly_worst = shin_series.resample("W-MON", label="left", closed="left").max()
    streak = 0
    for value in weekly_worst.sort_index(ascending=False):
        if pd.isna(value) or value != 0:
            break
        streak += 1
    return streak


def spike_eligibility(green_streak: int) -> dict:
    """Translate a green-streak count into the program's spike-usage rule (Section 6)."""
    eligible_2x = green_streak >= config.GREEN_STREAK_FOR_SPIKES
    return {
        "green_streak_weeks": green_streak,
        "max_spike_sessions_per_week": 2 if eligible_2x else 1,
        "note": (
            f"{green_streak} consecutive green weeks -> "
            f"{'2x/week spikes eligible' if eligible_2x else '1x/week spikes only'}."
        ),
    }


_SHIN_TRAFFIC_LIGHT = {
    0: (
        "Green",
        "Nothing to flag -- proceed as planned.",
    ),
    1: (
        "Yellow",
        (
            "Awareness/tightness during or after, gone by next morning. Next sprint "
            "session -> ACC-H (hill) or grass; tempo -> grass or BIKE-Z. No spikes this week."
        ),
    ),
    2: (
        "Amber",
        (
            "Noticeable during running, lingers hours. 5-7 days no flat-ground running "
            "-- S1/S4 -> BIKE-P/BIKE-SE. Keep gym incl. full calf/tib block. Re-enter "
            "via grass strides -> hills -> track accel -> maxV."
        ),
    ),
    3: (
        "Red",
        (
            "Pain that alters gait or persists next day. 10-14 days no impact (bike + "
            "gym only), then the Amber re-entry ladder."
        ),
    ),
}


def shin_traffic_light(shin_series: pd.Series) -> dict:
    """
    Section 6's traffic-light protocol, applied to the most recently logged
    shin score (from daily_shin_series). No score logged yet -> color
    "unknown" rather than assuming green.
    """
    if shin_series.empty:
        return {
            "score": None,
            "color": "unknown",
            "date": None,
            "note": "No shin score logged yet.",
        }
    date = shin_series.index[-1]
    score = int(shin_series.iloc[-1])
    color, note = _SHIN_TRAFFIC_LIGHT.get(score, ("unknown", ""))
    return {"score": score, "color": color, "date": date, "note": note}


def readiness_flags(daily_log_df: pd.DataFrame) -> pd.DataFrame:
    """
    Daily readiness check (Section 7): flag days where SLJ best is more than
    READINESS_DROP_THRESHOLD below the rolling 2-week best -- the program's
    trigger to convert a HIGH day to LOW (tempo/bike/skills).
    """
    df = (
        daily_log_df[["date", "slj_best_m"]]
        .dropna(subset=["date", "slj_best_m"])
        .sort_values("date")
    )
    if df.empty:
        return pd.DataFrame(
            columns=[
                "date",
                "slj_best_m",
                "rolling_best_m",
                "pct_below_best",
                "flag_low_day",
            ]
        )
    df = df.set_index("date")
    rolling_best = (
        df["slj_best_m"]
        .rolling(f"{config.READINESS_ROLLING_DAYS}D", min_periods=1)
        .max()
    )
    pct_below = (rolling_best - df["slj_best_m"]) / rolling_best
    flag = pct_below > config.READINESS_DROP_THRESHOLD
    return pd.DataFrame(
        {
            "date": df.index,
            "slj_best_m": df["slj_best_m"].values,
            "rolling_best_m": rolling_best.values,
            "pct_below_best": pct_below.values,
            "flag_low_day": flag.values,
        }
    )


# --- Adherence & program-rule compliance --------------------------------


def weekly_adherence(
    sessions_df: pd.DataFrame,
    expected_categories: Optional[Callable[[pd.Timestamp], Optional[set]]] = None,
    today: Optional[pd.Timestamp] = None,
) -> pd.DataFrame:
    """
    For each ISO week, check that each expected weekly-template category
    (config.WEEKLY_TEMPLATE_CATEGORIES) was logged at least once, by
    session_type -- not by weekday, since real sessions move days and the
    same type code can satisfy more than one slot. Returns one row per week
    with the count logged, the expected and any missing category names, and
    'week_complete' (False for the still-in-progress current week, which will
    always look like it's "missing" categories that just haven't happened yet).

    `expected_categories(week_monday)` narrows a week to the categories its
    block plan actually prescribes (e.g. no block so far programs anything in
    "speed_secondary", and deload/test weeks drop the S4 sprint) -- returning
    None, or omitting the callable, falls back to the full template.
    """
    df = sessions_df.dropna(subset=["date"]).copy()
    if df.empty:
        return pd.DataFrame(
            columns=[
                "week",
                "sessions_logged",
                "expected_categories",
                "missing_categories",
                "week_complete",
            ]
        )
    # to_period("W-SUN") spans Monday-Sunday (pandas' period-freq anchor
    # letter is the *last* day of the period, so "W-SUN" is the Mon-Sun ISO
    # week -- "W-MON" would span Tuesday-Monday instead), matching the
    # program's Mon-Sun weekly template (sprint_program.md Section 3).
    df["week"] = df["date"].dt.to_period("W-SUN")
    today = pd.Timestamp(today if today is not None else config.today()).normalize()

    rows = []
    groups = dict(tuple(df.groupby("week")))
    for week in pd.period_range(df["week"].min(), today.to_period("W-SUN"), freq="W-SUN"):
        group = groups.get(week, df.iloc[:0])
        logged_types = set(group["session_type"].dropna())
        expected = expected_categories(week.start_time) if expected_categories else None
        if expected is None:
            expected = set(config.ADHERENCE_FALLBACK_CATEGORIES)
        expected = [c for c in config.WEEKLY_TEMPLATE_CATEGORIES if c in expected]
        missing = [
            category
            for category in expected
            if not (logged_types & config.WEEKLY_TEMPLATE_CATEGORIES[category])
        ]
        rows.append(
            {
                "week": str(week.start_time.date()),
                "sessions_logged": len(group),
                "expected_categories": expected,
                "missing_categories": missing,
                "week_complete": week.end_time.normalize() < today,
            }
        )
    return pd.DataFrame(rows)


# --- Weekly summary (Overview tab) ---------------------------------------


def _run_distance_m(df: pd.DataFrame) -> pd.Series:
    """
    Metres actually run per rep, for volume: the timed distance_m plus any
    untimed build-up logged as run_in_m (e.g. a 20 m fly after a 30 m run-in
    counts as 50 m). Speed metrics keep using distance_m alone.
    """
    run_in = df["run_in_m"].fillna(0) if "run_in_m" in df.columns else 0
    return df["distance_m"] + run_in


def _is_group_session(df: pd.DataFrame) -> pd.Series:
    """Coach-run sessions: config.GROUP_SESSION_TYPES, or sessions.external == 1."""
    group = df["session_type"].isin(config.GROUP_SESSION_TYPES)
    if "external" in df.columns:
        group = group | df["external"].eq(1)
    return group


def _high_intensity_split(range_sprint: pd.DataFrame) -> dict:
    """
    High-intensity sprint metres (config.SPEED_SESSION_TYPES, incl. run-in)
    split into own-program vs group (coach-run) sessions.
    """
    df = range_sprint[
        range_sprint["session_type"].isin(config.SPEED_SESSION_TYPES)
        & range_sprint["distance_m"].notna()
    ]
    metres = _run_distance_m(df)
    group = _is_group_session(df)
    return {
        "high_intensity_m_own": float(metres[~group].sum(skipna=True)),
        "high_intensity_m_group": float(metres[group].sum(skipna=True)),
    }


def _range_totals(
    sessions_df: pd.DataFrame,
    sprint_full: pd.DataFrame,
    bike_full: pd.DataFrame,
    strength_full: pd.DataFrame,
    start: pd.Timestamp,
    end: pd.Timestamp,
) -> dict:
    """
    Shared rollup (session count, execution score, sprint distance, bike
    distance/duration, strength volume load incl. by-main-lift breakdown)
    over an arbitrary inclusive [start, end] date range. Factored out of
    weekly_summary() so block_recap()/year_recap() get the same totals logic
    over a block/year span instead of one ISO week.
    """

    def _in_range(df: pd.DataFrame) -> pd.DataFrame:
        df = df.dropna(subset=["date"])
        return df[(df["date"] >= start) & (df["date"] <= end)]

    range_sessions = _in_range(sessions_df)
    range_sprint = _in_range(sprint_full)
    range_bike = _in_range(bike_full)
    range_strength = _in_range(strength_full)

    exec_scores = range_sessions["execution_score"].dropna()

    volume = range_strength["load_kg"] * range_strength["reps"]
    volume_by_exercise = (
        pd.DataFrame({"exercise": range_strength["exercise"], "volume": volume})
        .dropna(subset=["volume"])
        .groupby("exercise")["volume"]
        .sum()
    )
    volume_by_main_lift = {
        exercise: float(volume_by_exercise[exercise])
        for exercise in config.MAIN_LIFTS
        if exercise in volume_by_exercise.index
    }

    return {
        "n_sessions": len(range_sessions),
        "avg_execution_score": float(exec_scores.mean())
        if not exec_scores.empty
        else None,
        "total_sprint_distance_m": float(_run_distance_m(range_sprint).sum(skipna=True)),
        **_high_intensity_split(range_sprint),
        "total_bike_distance_km": float(range_bike["distance_km"].sum(skipna=True)),
        "total_bike_duration_min": float(range_bike["duration_min"].sum(skipna=True)),
        "total_volume_kg": float(volume.sum(skipna=True)),
        "volume_by_main_lift": volume_by_main_lift,
    }


def weekly_summary(
    sessions_df: pd.DataFrame,
    sprint_full: pd.DataFrame,
    bike_full: pd.DataFrame,
    strength_full: pd.DataFrame,
    weekly_review_df: pd.DataFrame,
    today: Optional[pd.Timestamp] = None,
) -> dict:
    """
    Roll up the ISO week (Mon-Sun) containing `today` into basic totals for
    the Overview tab: session count, average execution score, total sprint
    distance (every logged sprint_reps distance -- drills/tempo/hills/track
    alike, not just config.SPEED_SESSION_TYPES' narrower high-intensity
    definition used by sprint_volume_check), bike distance/duration, total
    strength volume load (kg x reps, summed across every logged set) with a
    breakdown for config.MAIN_LIFTS, and the logged subjective weekly-review
    score if this week has one yet. An in-progress current week is expected
    and fine here -- this is a running total, not the completeness check
    weekly_adherence does.
    """
    today = pd.Timestamp(today if today is not None else config.today()).normalize()
    # Monday-Sunday, computed directly rather than via to_period("W-MON") --
    # that pandas alias anchors weeks to *end* on Monday (Tue-Mon), not start
    # on it, which would silently misalign this from the program's Mon-Sun
    # weekly template (sprint_program.md Section 3).
    week_start = today - pd.Timedelta(days=today.weekday())
    week_end = week_start + pd.Timedelta(days=6)

    totals = _range_totals(
        sessions_df, sprint_full, bike_full, strength_full, week_start, min(today, week_end)
    )

    review_row = (
        weekly_review_df[weekly_review_df["week_start"] == week_start]
        if not weekly_review_df.empty
        else weekly_review_df
    )
    subjective_score = (
        float(review_row["score"].iloc[0]) if not review_row.empty else None
    )

    return {
        "week_start": week_start,
        "week_end": week_end,
        "subjective_score": subjective_score,
        **totals,
    }


# --- Block / year recaps (Overview tab) -----------------------------------


def _ordered_spans(sessions_df: pd.DataFrame, key_col: str) -> Optional[pd.DataFrame]:
    """
    Group sessions_df by `key_col` ("block" or a year-derived column) into
    (min, max) logged-date spans, ordered by each group's earliest logged
    date -- not by a fixed calendar/config ordering, since the `block`
    column logged per session is the authoritative source (config's
    BLOCK_CALENDAR is only an approximate fallback -- see infer_block).
    """
    df = sessions_df.dropna(subset=["date", key_col])
    df = df[df[key_col].astype(str).str.len() > 0]
    if df.empty:
        return None
    return df.groupby(key_col)["date"].agg(["min", "max"]).sort_values("min")


def _completed_and_next_span(sessions_df: pd.DataFrame, key_col: str) -> Optional[dict]:
    """
    The most recently *completed* key (block/year) and the one after it (the
    recap trigger), plus the key before the completed one, if any -- used for
    the block-over-block/year-over-year PB comparison in _pb_progress(),
    which only makes sense once a *prior* completed span also exists (i.e.
    two full blocks/years logged, not just one). Returns None if fewer than
    two distinct keys have been logged yet.
    """
    spans = _ordered_spans(sessions_df, key_col)
    if spans is None or len(spans) < 2:
        return None
    completed_key = spans.index[-2]
    next_key = spans.index[-1]
    previous_key = spans.index[-3] if len(spans) >= 3 else None
    return {
        "completed_key": completed_key,
        "start": spans.loc[completed_key, "min"],
        "end": spans.loc[completed_key, "max"],
        "next_key": next_key,
        "trigger_date": spans.loc[next_key, "min"],
        "previous_key": previous_key,
        "previous_start": spans.loc[previous_key, "min"]
        if previous_key is not None
        else None,
        "previous_end": spans.loc[previous_key, "max"]
        if previous_key is not None
        else None,
    }


def _adherence_in_range(
    sessions_df: pd.DataFrame,
    start: pd.Timestamp,
    end: pd.Timestamp,
    expected_categories: Optional[Callable[[pd.Timestamp], Optional[set]]] = None,
) -> dict:
    """
    Completed vs. planned session-slots over [start, end], derived from
    weekly_adherence()'s per-week coverage of each week's expected template
    categories rather than a raw session count -- two sessions logged under
    the same category (or an unfilled auto-stub) shouldn't inflate/deflate
    the score. A week is counted if any part of it overlaps [start, end] (its
    full quota still counts, matching weekly_adherence() treating in-progress
    weeks the same as complete ones).
    """
    adherence_df = weekly_adherence(sessions_df, expected_categories)
    if adherence_df.empty:
        return {"completed": 0, "planned": 0, "pct": None}
    week_start = pd.to_datetime(adherence_df["week"])
    week_end = week_start + pd.Timedelta(days=6)
    in_range = adherence_df[(week_end >= start) & (week_start <= end)]
    if in_range.empty:
        return {"completed": 0, "planned": 0, "pct": None}
    planned = sum(len(expected) for expected in in_range["expected_categories"])
    completed = planned - sum(len(missing) for missing in in_range["missing_categories"])
    return {
        "completed": completed,
        "planned": planned,
        "pct": 100.0 * completed / planned if planned else None,
    }


def _e1rm_progress_in_range(
    strength_full: pd.DataFrame,
    daily_log_df: pd.DataFrame,
    start: pd.Timestamp,
    end: pd.Timestamp,
) -> dict:
    """
    e1RM change per config.MAIN_LIFTS across [start, end]: first vs. last
    logged e1RM within the span (whichever dates actually have logged sets --
    not literally week 1 vs. the final week, since training doesn't always
    land neatly on the block's first/last calendar week). Lifts with fewer
    than two logged sets in the span are omitted -- nothing to diff.
    """
    progress = {}
    for exercise in config.MAIN_LIFTS:
        e1rm_df = e1rm_trend(strength_full, exercise, daily_log_df)
        e1rm_df = e1rm_df[(e1rm_df["date"] >= start) & (e1rm_df["date"] <= end)]
        if len(e1rm_df) < 2:
            continue
        first_kg = float(e1rm_df["e1rm"].iloc[0])
        last_kg = float(e1rm_df["e1rm"].iloc[-1])
        progress[exercise] = {
            "first_date": e1rm_df["date"].iloc[0],
            "first_kg": first_kg,
            "last_date": e1rm_df["date"].iloc[-1],
            "last_kg": last_kg,
            "delta_kg": last_kg - first_kg,
        }
    return progress


def _pb_progress(
    sprint_full: pd.DataFrame,
    previous_start: pd.Timestamp,
    previous_end: pd.Timestamp,
    current_start: pd.Timestamp,
    current_end: pd.Timestamp,
) -> dict:
    """
    Sprint-time and jump PBs set during the just-completed span vs. the span
    before it -- matched by (exercise, distance_m, timing_method) for
    sprints and by exercise for jumps, and only where a PB exists in *both*
    spans (an exercise only attempted in one of the two has nothing to diff
    against). delta_s is negative for a faster/improved time; delta_m is
    positive for a longer/higher jump.
    """

    def _slice(
        df: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp
    ) -> pd.DataFrame:
        d = df.dropna(subset=["date"])
        return d[(d["date"] >= start) & (d["date"] <= end)]

    previous_sprint = _slice(sprint_full, previous_start, previous_end)
    current_sprint = _slice(sprint_full, current_start, current_end)

    previous_board = sprint_pr_board(previous_sprint).set_index(
        ["exercise", "distance_m", "timing_method"]
    )
    current_board = sprint_pr_board(current_sprint).set_index(
        ["exercise", "distance_m", "timing_method"]
    )
    sprint_progress = [
        {
            "exercise": exercise,
            "distance_m": distance_m,
            "timing_method": timing_method,
            "previous_best_s": float(previous_board.loc[key, "best_time_s"]),
            "current_best_s": float(current_board.loc[key, "best_time_s"]),
            "delta_s": float(
                current_board.loc[key, "best_time_s"]
                - previous_board.loc[key, "best_time_s"]
            ),
        }
        for key in current_board.index.intersection(previous_board.index)
        for exercise, distance_m, timing_method in [key]
    ]

    previous_jump = jump_pr_board(previous_sprint).set_index("exercise")
    current_jump = jump_pr_board(current_sprint).set_index("exercise")
    jump_progress = [
        {
            "exercise": exercise,
            "previous_best_m": float(previous_jump.loc[exercise, "best_jump_m"]),
            "current_best_m": float(current_jump.loc[exercise, "best_jump_m"]),
            "delta_m": float(
                current_jump.loc[exercise, "best_jump_m"]
                - previous_jump.loc[exercise, "best_jump_m"]
            ),
        }
        for exercise in current_jump.index.intersection(previous_jump.index)
    ]

    return {"sprint": sprint_progress, "jump": jump_progress}


def _recap_stats(
    sessions_df: pd.DataFrame,
    sprint_full: pd.DataFrame,
    bike_full: pd.DataFrame,
    strength_full: pd.DataFrame,
    weekly_review_df: pd.DataFrame,
    daily_log_df: pd.DataFrame,
    start: pd.Timestamp,
    end: pd.Timestamp,
    expected_categories: Optional[Callable[[pd.Timestamp], Optional[set]]] = None,
) -> dict:
    """
    _range_totals() plus the extra fields a recap (as opposed to the live
    "this week" panel) wants: average subjective/sleep score across the
    whole span, the worst shin score logged, sprint/jump PR boards computed
    only from reps logged in [start, end] (bests actually set during that
    block/year, not lifetime bests), adherence to the weekly template, and
    e1RM progress for the main lifts across the span.
    """
    totals = _range_totals(
        sessions_df, sprint_full, bike_full, strength_full, start, end
    )

    review_scores = (
        weekly_review_df[
            (weekly_review_df["week_start"] >= start)
            & (weekly_review_df["week_start"] <= end)
        ]["score"].dropna()
        if not weekly_review_df.empty
        else pd.Series(dtype=float)
    )

    sleep_scores = (
        daily_log_df[
            daily_log_df["date"].notna()
            & (daily_log_df["date"] >= start)
            & (daily_log_df["date"] <= end)
        ]["sleep_score"].dropna()
        if daily_log_df is not None and not daily_log_df.empty
        else pd.Series(dtype=float)
    )

    shin_series = daily_shin_series(daily_log_df, sessions_df)
    # An empty shin_series still has a usable dtype but a plain RangeIndex
    # rather than a DatetimeIndex (see daily_shin_series), which isn't
    # comparable to Timestamps -- skip the range filter rather than raising
    # when no shin score has ever been logged.
    period_shin = (
        shin_series[(shin_series.index >= start) & (shin_series.index <= end)]
        if not shin_series.empty
        else shin_series
    )

    range_sprint = sprint_full.dropna(subset=["date"])
    range_sprint = range_sprint[
        (range_sprint["date"] >= start) & (range_sprint["date"] <= end)
    ]

    return {
        **totals,
        "avg_subjective_score": float(review_scores.mean())
        if not review_scores.empty
        else None,
        "avg_sleep_score": float(sleep_scores.mean())
        if not sleep_scores.empty
        else None,
        "worst_shin_score": int(period_shin.max()) if not period_shin.empty else None,
        "sprint_pr_board": sprint_pr_board(range_sprint),
        "jump_pr_board": jump_pr_board(range_sprint),
        "adherence": _adherence_in_range(sessions_df, start, end, expected_categories),
        "e1rm_progress": _e1rm_progress_in_range(
            strength_full, daily_log_df, start, end
        ),
    }


def block_recap(
    sessions_df: pd.DataFrame,
    sprint_full: pd.DataFrame,
    bike_full: pd.DataFrame,
    strength_full: pd.DataFrame,
    weekly_review_df: pd.DataFrame,
    daily_log_df: pd.DataFrame,
    today: Optional[pd.Timestamp] = None,
    expected_categories: Optional[Callable[[pd.Timestamp], Optional[set]]] = None,
) -> Optional[dict]:
    """
    Recap of the most recently completed program block (by sessions.block),
    surfaced for config.RECAP_WINDOW_DAYS after the first session of the
    *next* block is logged -- that first next-block session is the trigger,
    not a fixed calendar date, since block transitions are self-reported and
    don't happen on a schedule. Returns None if fewer than two blocks have
    been logged yet, or the window has passed. "pb_progress" is None until a
    *third* block has been logged (i.e. two full blocks completed) -- there's
    nothing to compare the just-completed block's PBs against otherwise.
    """
    today = pd.Timestamp(today or pd.Timestamp.now()).normalize()
    span = _completed_and_next_span(sessions_df, "block")
    if span is None:
        return None
    age_days = (today - span["trigger_date"]).days
    if age_days < 0 or age_days > config.RECAP_WINDOW_DAYS:
        return None

    stats = _recap_stats(
        sessions_df,
        sprint_full,
        bike_full,
        strength_full,
        weekly_review_df,
        daily_log_df,
        span["start"],
        span["end"],
        expected_categories,
    )
    pb_progress = (
        _pb_progress(
            sprint_full,
            span["previous_start"],
            span["previous_end"],
            span["start"],
            span["end"],
        )
        if span["previous_key"] is not None
        else None
    )
    return {
        "kind": "block",
        "label": str(span["completed_key"]),
        "triggered_by": str(span["next_key"]),
        "previous_label": str(span["previous_key"])
        if span["previous_key"] is not None
        else None,
        "start": span["start"],
        "end": span["end"],
        "pb_progress": pb_progress,
        **stats,
    }


def year_recap(
    sessions_df: pd.DataFrame,
    sprint_full: pd.DataFrame,
    bike_full: pd.DataFrame,
    strength_full: pd.DataFrame,
    weekly_review_df: pd.DataFrame,
    daily_log_df: pd.DataFrame,
    today: Optional[pd.Timestamp] = None,
    expected_categories: Optional[Callable[[pd.Timestamp], Optional[set]]] = None,
) -> Optional[dict]:
    """Same idea as block_recap(), keyed by calendar year instead of the block column."""
    today = pd.Timestamp(today or pd.Timestamp.now()).normalize()
    df = sessions_df.dropna(subset=["date"]).copy()
    if df.empty:
        return None
    df["year"] = df["date"].dt.year
    span = _completed_and_next_span(df, "year")
    if span is None:
        return None
    age_days = (today - span["trigger_date"]).days
    if age_days < 0 or age_days > config.RECAP_WINDOW_DAYS:
        return None

    year_start = pd.Timestamp(f"{span['completed_key']}-01-01")
    year_end = pd.Timestamp(f"{span['completed_key']}-12-31")
    previous_year_start = (
        pd.Timestamp(f"{span['previous_key']}-01-01")
        if span["previous_key"] is not None
        else None
    )
    previous_year_end = (
        pd.Timestamp(f"{span['previous_key']}-12-31")
        if span["previous_key"] is not None
        else None
    )
    stats = _recap_stats(
        sessions_df,
        sprint_full,
        bike_full,
        strength_full,
        weekly_review_df,
        daily_log_df,
        year_start,
        year_end,
        expected_categories,
    )
    pb_progress = (
        _pb_progress(
            sprint_full, previous_year_start, previous_year_end, year_start, year_end
        )
        if span["previous_key"] is not None
        else None
    )
    return {
        "kind": "year",
        "label": str(int(span["completed_key"])),
        "triggered_by": str(int(span["next_key"])),
        "previous_label": str(int(span["previous_key"]))
        if span["previous_key"] is not None
        else None,
        "start": span["start"],
        "end": span["end"],
        "pb_progress": pb_progress,
        **stats,
    }


def sprint_volume_check(sprint_full: pd.DataFrame) -> pd.DataFrame:
    """
    Total high-intensity sprint distance per day (for SPEED_SESSION_TYPES
    only), flagged against the program's 150-250m per-day ceiling (Section
    4). Grouped by date rather than session_id: a single physical session
    occasionally gets logged as two rows under different session_type codes
    (e.g. accels finished off with hill accels, logged as ACC-1 + ACC-H) --
    the guideline is a per-day volume target, so those need to be summed
    together rather than each judged as its own under-volume session. Jump
    entries (no distance_m) are naturally excluded.
    """
    df = sprint_full[sprint_full["session_type"].isin(config.SPEED_SESSION_TYPES)]
    df = df[df["distance_m"].notna()].assign(run_distance_m=_run_distance_m)
    if df.empty:
        return pd.DataFrame(
            columns=[
                "date",
                "session_type",
                "total_distance_m",
                "in_range",
            ]
        )
    grouped = df.groupby("date", as_index=False).agg(
        total_distance_m=("run_distance_m", "sum"),
        session_type=("session_type", lambda s: "+".join(sorted(set(s)))),
    )
    low, high = config.SPRINT_VOLUME_RANGE_M
    grouped["in_range"] = grouped["total_distance_m"].between(low, high)
    return grouped.sort_values("date")


def surface_rotation_check(sessions_df: pd.DataFrame) -> pd.DataFrame:
    """
    Flag consecutive sprint (SPEED_SESSION_TYPES) sessions run on the same
    surface -- most relevant early in a block per Section 6's structural
    rule ("never two consecutive sprint sessions on the same surface").
    """
    df = sessions_df[sessions_df["session_type"].isin(config.SPEED_SESSION_TYPES)]
    df = df.dropna(subset=["date"]).sort_values("date").copy()
    if len(df) < 2:
        return pd.DataFrame(
            columns=[
                "date",
                "session_type",
                "surface",
                "previous_date",
                "previous_surface",
            ]
        )
    df["previous_surface"] = df["surface"].shift(1)
    df["previous_date"] = df["date"].shift(1)
    repeats = df[df["surface"] == df["previous_surface"]]
    return repeats[
        ["date", "session_type", "surface", "previous_date", "previous_surface"]
    ]


# --- Bodyweight goal -----------------------------------------------------


def bodyweight_vs_goal(daily_log_df: pd.DataFrame) -> pd.DataFrame:
    """
    Logged bodyweight vs. the config.BODYWEIGHT_TARGET_RANGE_KG band.
    'avg_kg' is the mean of the readings in the trailing
    config.BODYWEIGHT_AVG_DAYS calendar days (just the reading itself when
    logging is sparse), and 'status' ("below" / "in range" / "above") is
    judged on that average, not the single reading.
    """
    df = (
        daily_log_df[["date", "bodyweight_kg"]]
        .dropna(subset=["date", "bodyweight_kg"])
        .sort_values("date")
        .reset_index(drop=True)
    )
    if df.empty:
        return pd.DataFrame(columns=["date", "bodyweight_kg", "avg_kg", "status"])

    low, high = config.BODYWEIGHT_TARGET_RANGE_KG
    df["avg_kg"] = (
        df.set_index("date")["bodyweight_kg"]
        .rolling(f"{config.BODYWEIGHT_AVG_DAYS}D")
        .mean()
        .to_numpy()
    )
    df["status"] = np.select(
        [df["avg_kg"] < low, df["avg_kg"] > high], ["below", "above"], "in range"
    )
    return df


# --- Sleep -----------------------------------------------------------------


def sleep_flags(daily_log_df: pd.DataFrame) -> pd.DataFrame:
    """
    Daily sleep vs. config.SLEEP_GOAL_HOURS: per-night deficit (clipped at 0
    -- oversleeping doesn't bank negative debt), a single-night flag when the
    deficit exceeds SLEEP_SINGLE_NIGHT_DEFICIT_H, and a rolling
    SLEEP_DEBT_WINDOW_DAYS-day cumulative deficit flagged when it exceeds
    SLEEP_DEBT_THRESHOLD_H -- catches accumulated deprivation across several
    just-a-bit-short nights, not only single bad ones.
    """
    df = (
        daily_log_df[["date", "sleep_h"]]
        .dropna(subset=["date", "sleep_h"])
        .sort_values("date")
        .set_index("date")
    )
    if df.empty or df["sleep_h"].isna().all():
        return pd.DataFrame(
            columns=[
                "date",
                "sleep_h",
                "deficit_h",
                "single_night_flag",
                "rolling_debt_h",
                "debt_flag",
            ]
        )

    df["deficit_h"] = (config.SLEEP_GOAL_HOURS - df["sleep_h"]).clip(lower=0)
    df["single_night_flag"] = df["deficit_h"] > config.SLEEP_SINGLE_NIGHT_DEFICIT_H
    df["rolling_debt_h"] = (
        df["deficit_h"]
        .rolling(f"{config.SLEEP_DEBT_WINDOW_DAYS}D", min_periods=1)
        .sum()
    )
    df["debt_flag"] = df["rolling_debt_h"] > config.SLEEP_DEBT_THRESHOLD_H
    return df.reset_index()


def execution_score_trend(sessions_df: pd.DataFrame) -> pd.DataFrame:
    """
    Per-session execution score (0-3, how well the session matched what was
    planned) over time, with a 7-day rolling average. Sessions without a
    score yet (including auto-stub sessions -- see flag_stub_sessions --
    which haven't had a chance to be scored) are excluded.

    The rolling average is computed from one point per *day* (mean of that
    day's sessions), not per row -- a date with two+ sessions (e.g. Monday's
    sprint + gym contrast) would otherwise give pandas' time-based
    .rolling() duplicate-timestamp rows to walk across, producing a visible
    zigzag in the average right at that date before it re-settles. Every
    original per-session row still gets a value (each row on a given day
    maps to that day's single smoothed average), so the raw scatter is
    unaffected -- only the average line is smoothed.
    """
    cols = ["date", "execution_score"]
    df = sessions_df[cols].dropna(subset=cols).sort_values("date")
    if df.empty:
        return pd.DataFrame(columns=cols + ["execution_score_7d_avg"])
    daily = df.groupby("date")["execution_score"].mean()
    rolling = daily.rolling("7D", min_periods=1).mean()
    df["execution_score_7d_avg"] = df["date"].map(rolling)
    return df.reset_index(drop=True)


def weekly_review_trend(weekly_review_df: pd.DataFrame) -> pd.DataFrame:
    """
    Subjective weekly score (1-10, how the week felt overall) sorted by
    week_start, with a trailing 4-week rolling average for smoothing --
    deliberately not compared against any objective metric, this is just a
    gut-feel log to track over time (see conversation: too little history
    yet to ground an automatic composite score in anything real).
    """
    cols = ["week_start", "score"]
    df = weekly_review_df[cols].dropna(subset=cols).sort_values("week_start")
    if df.empty:
        return pd.DataFrame(columns=cols + ["score_4wk_avg"])
    df = df.set_index("week_start")
    df["score_4wk_avg"] = df["score"].rolling("28D", min_periods=1).mean()
    return df.reset_index()


def flag_stub_sessions(sessions_df: pd.DataFrame) -> pd.DataFrame:
    """
    Sessions auto-created by submit_handler.gs's ensureSessionStub() when a
    strength/sprint/bike-session form was submitted before its parent
    Session form -- these are missing block/duration/RPE (and possibly
    surface/footwear) until manually filled in on the Sheet.
    """
    cols = ["session_id", "date", "session_type"]
    if sessions_df.empty or "notes" not in sessions_df.columns:
        return pd.DataFrame(columns=cols)
    stubs = sessions_df[
        sessions_df["notes"].astype(str).str.contains("AUTO-STUB", na=False)
    ]
    return stubs[cols].sort_values("date")


# --- Shared chart helpers ---------------------------------------------------


def axis_bounds(
    values: pd.Series,
    pad: float,
    floor: Optional[float] = None,
    ceiling: Optional[float] = None,
) -> tuple[float, float]:
    """Min/max of `values` padded by `pad` on each side, clipped to [floor, ceiling] where given."""
    valid = values.dropna()
    if valid.empty:
        return (0.0, 1.0)
    low, high = valid.min() - pad, valid.max() + pad
    if floor is not None:
        low = max(low, floor)
    if ceiling is not None:
        high = min(high, ceiling)
    return (low, high)


# --- Recovery (RHR / HRV / Garmin sleep score) -----------------------------


def recovery_trend(daily_log_df: pd.DataFrame) -> pd.DataFrame:
    """
    Daily resting heart rate, HRV and Garmin sleep score, each with:
      - a 7-day rolling "current" average (arithmetic for RHR/sleep score;
        HRV is log-transformed first -- see below -- so its "_7d_avg" is a
        geometric mean, usually a touch below the equivalent arithmetic one)
      - a config.RECOVERY_BASELINE_WINDOW_DAYS (28d) rolling baseline mean
        + SD, computed with flagged days (daily_log.health_status != "none")
        excluded from the *baseline* input -- a sick/injured day's abnormal
        reading shouldn't drag the "normal" reference range toward it and
        dull future sensitivity. The current 7-day average still includes
        flagged days: that's the window the deviation is supposed to show
        up in, excluding it there would hide the exact thing being detected.
      - a z-score (current vs. baseline, in SDs) and a direction-aware flag:
        RHR flags high (elevated = possible illness/overreaching/fatigue),
        HRV and sleep score flag low. Below config.RECOVERY_BASELINE_MIN_DAYS
        clean points in the window, the baseline (and so the z-score/flag)
        is NaN/False rather than a wild estimate off a handful of points.

    HRV (RMSSD) is log-transformed before any mean/SD is taken (raw ms is
    right-skewed) -- '_baseline_sd' for hrv stays in log-space (not
    meaningfully convertible back to a "+/- ms" figure), everything else
    (the displayed averages) is converted back to ms/score/bpm units.

    Individual flags are combined into a simple count (see flag_count/
    combined_flag) rather than blended into one fabricated composite score
    -- config.RECOVERY_FLAG_COMBINED_THRESHOLD (2+) is treated as a real
    signal, one flagged metric alone is treated as noise.

    Each metric keeps its own NaNs rather than requiring all three per row
    -- they were added to the form partway through logging, so early rows
    only have a subset. health_status defaults to "none" (data.py) even for
    an older cached CSV that predates the column existing at all.
    """
    cols = ["date", "rhr", "hrv", "sleep_score"]
    metric_cols = ["rhr", "hrv", "sleep_score"]
    df = (
        daily_log_df[cols]
        .dropna(subset=["date"])
        .dropna(subset=metric_cols, how="all")
        .sort_values("date")
        .copy()
    )
    flag_cols = [f"{c}_flag" for c in metric_cols]
    if df.empty:
        empty_cols = (
            cols
            + [f"{c}_7d_avg" for c in metric_cols]
            + [f"{c}_baseline_mean" for c in metric_cols]
            + [f"{c}_baseline_sd" for c in metric_cols]
            + [f"{c}_z" for c in metric_cols]
            + flag_cols
            + ["flag_count", "combined_flag", "health_status"]
        )
        return pd.DataFrame(columns=empty_cols)

    if "health_status" in daily_log_df.columns:
        df["health_status"] = (
            daily_log_df.loc[df.index, "health_status"]
            .fillna(config.HEALTH_STATUS_NONE)
            .values
        )
    else:
        df["health_status"] = config.HEALTH_STATUS_NONE

    df = df.set_index("date")
    is_clean = df["health_status"] == config.HEALTH_STATUS_NONE

    window = f"{config.RECOVERY_BASELINE_WINDOW_DAYS}D"
    min_periods = config.RECOVERY_BASELINE_MIN_DAYS
    threshold = config.RECOVERY_FLAG_SD_THRESHOLD
    # +1: flag when current is above baseline (RHR). -1: flag when current
    # is below baseline (HRV, sleep score).
    directions = {"rhr": 1, "hrv": -1, "sleep_score": -1}
    log_space = {"rhr": False, "hrv": True, "sleep_score": False}

    for col in metric_cols:
        raw = df[col]
        space = np.log(raw.where(raw > 0)) if log_space[col] else raw

        current = space.rolling("7D", min_periods=1).mean()
        baseline_input = space.where(is_clean)
        baseline_mean = baseline_input.rolling(window, min_periods=min_periods).mean()
        baseline_sd = baseline_input.rolling(window, min_periods=min_periods).std()

        df[f"{col}_7d_avg"] = np.exp(current) if log_space[col] else current
        df[f"{col}_baseline_mean"] = (
            np.exp(baseline_mean) if log_space[col] else baseline_mean
        )
        df[f"{col}_baseline_sd"] = baseline_sd

        z = (current - baseline_mean) / baseline_sd.replace(0, np.nan)
        df[f"{col}_z"] = z
        df[f"{col}_flag"] = (directions[col] * z) >= threshold

    df["flag_count"] = df[flag_cols].sum(axis=1)
    df["combined_flag"] = df["flag_count"] >= config.RECOVERY_FLAG_COMBINED_THRESHOLD
    return df.reset_index()


def recovery_flag_status(recovery_df: pd.DataFrame) -> dict:
    """
    Most recently logged day's combined recovery-flag status, for a
    dashboard indicator -- which individual metrics are flagged (if any)
    and whether config.RECOVERY_FLAG_COMBINED_THRESHOLD (2+) are active at
    once, the "real signal" case rather than one noisy metric alone.
    """
    if recovery_df.empty:
        return {"available": False}
    latest = recovery_df.iloc[-1]
    labels = {
        "rhr_flag": "RHR high",
        "hrv_flag": "HRV low",
        "sleep_score_flag": "sleep score low",
    }
    flagged = [label for col, label in labels.items() if bool(latest.get(col))]
    return {
        "available": True,
        "date": latest["date"],
        "flag_count": int(latest["flag_count"]),
        "combined_flag": bool(latest["combined_flag"]),
        "flagged_metrics": flagged,
        "health_status": latest.get("health_status", config.HEALTH_STATUS_NONE),
    }


def flagged_date_ranges(daily_log_df: pd.DataFrame, status: str) -> list:
    """
    Contiguous [start, end] date ranges where daily_log.health_status ==
    `status` -- collapses consecutive flagged days into one range each, so a
    multi-day illness/injury renders as one background band (plotting.py's
    charts, dashboard.py's Altair recovery charts) instead of one per day.
    """
    if "health_status" not in daily_log_df.columns:
        return []
    df = (
        daily_log_df[["date", "health_status"]]
        .dropna(subset=["date"])
        .sort_values("date")
    )
    flagged = df[df["health_status"] == status].copy()
    if flagged.empty:
        return []
    gap_days = flagged["date"].diff().dt.days
    new_range = gap_days.isna() | (gap_days > 1)
    flagged["_group"] = new_range.cumsum()
    return [
        (group["date"].min(), group["date"].max())
        for _, group in flagged.groupby("_group")
    ]


def sleep_score_status(value: Optional[float]) -> dict:
    """
    Classify a Garmin sleep score (meant for the 7-day rolling average, not
    a single night -- one bad night shouldn't flip the status) against
    config.SLEEP_SCORE_TARGET: below SLEEP_SCORE_WARNING_BELOW -> "warning",
    above SLEEP_SCORE_EXCELLENT_ABOVE -> "excellent", otherwise "on target".
    """
    if value is None or pd.isna(value):
        return {"value": None, "level": "unknown", "label": "no data"}
    if value < config.SLEEP_SCORE_WARNING_BELOW:
        level, label = "warning", "warning -- below target"
    elif value > config.SLEEP_SCORE_EXCELLENT_ABOVE:
        level, label = "excellent", "excellent"
    else:
        level, label = "ok", "on target"
    return {"value": float(value), "level": level, "label": label}


# --- Jumps -----------------------------------------------------------------


def jump_pr_board(sprint_full: pd.DataFrame) -> pd.DataFrame:
    """
    Best (longest/highest) jump_m per exercise -- mirrors sprint_pr_board but
    for jump entries (box_jump, slj, cmj, ...), which have no distance_m/
    time_s of their own. Bigger is better here, unlike sprint times.
    """
    df = sprint_full[sprint_full["jump_m"].notna()]
    if df.empty:
        return pd.DataFrame(
            columns=["exercise", "best_jump_m", "n_attempts", "last_date"]
        )
    grouped = (
        df.groupby("exercise")
        .agg(
            best_jump_m=("jump_m", "max"),
            n_attempts=("jump_m", "count"),
            last_date=("date", "max"),
        )
        .reset_index()
    )
    return grouped.sort_values("exercise")


def jump_trend(sprint_full: pd.DataFrame, exercise: str) -> pd.DataFrame:
    """Best jump_m per session date, for one jump exercise, sorted by date (analogous to e1rm_trend)."""
    df = sprint_full[
        (sprint_full["exercise"] == exercise)
        & sprint_full["jump_m"].notna()
        & sprint_full["date"].notna()
    ]
    if df.empty:
        return pd.DataFrame(columns=["date", "jump_m"])
    return df.groupby("date", as_index=False)["jump_m"].max().sort_values("date")


def infer_block(date: pd.Timestamp) -> Optional[str]:
    """Look up the approximate program block for a date, from config.BLOCK_CALENDAR."""
    for name, start, end in config.BLOCK_CALENDAR:
        if pd.Timestamp(start) <= date <= pd.Timestamp(end):
            return name
    return None
