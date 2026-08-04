"""
Chart generation for the training log.

Every function takes already-computed data (usually the output of a
metrics.py function) and an optional exercise/label, draws one matplotlib
figure, saves it under output/figures/, and returns the saved path (or
None if there wasn't enough data to plot). Kept deliberately simple: one
function per chart, no shared plotting classes.
"""

import matplotlib

matplotlib.use("Agg")  # headless: we only ever save to file, never show interactively

import matplotlib.pyplot as plt
import pandas as pd

import config
import metrics

config.FIGURES_DIR.mkdir(parents=True, exist_ok=True)


def _shade_blocks(ax, start: pd.Timestamp, end: pd.Timestamp) -> None:
    """Lightly shade+label the approximate program blocks (config.BLOCK_CALENDAR) behind a time-series plot."""
    for name, block_start, block_end in config.BLOCK_CALENDAR:
        block_start, block_end = pd.Timestamp(block_start), pd.Timestamp(block_end)
        overlap_start, overlap_end = max(block_start, start), min(block_end, end)
        if overlap_start >= overlap_end:
            continue
        ax.axvspan(overlap_start, overlap_end, color="grey", alpha=0.08)
        ax.text(
            overlap_start + (overlap_end - overlap_start) / 2,
            ax.get_ylim()[1],
            name,
            ha="center",
            va="top",
            fontsize=7,
            color="grey",
        )


def _save(fig, filename: str) -> str:
    path = config.FIGURES_DIR / filename
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return str(path)


def _fix_single_point_xlim(ax, dates) -> None:
    """
    Matplotlib's date autoscale pads a zero-width range (a single data point)
    by a fraction of the underlying date-number, which is huge (~years) --
    give it a sane fixed +/-10 day window instead.
    """
    unique_dates = pd.to_datetime(pd.Series(dates)).dropna().unique()
    if len(unique_dates) == 1:
        center = pd.Timestamp(unique_dates[0])
        ax.set_xlim(center - pd.Timedelta(days=10), center + pd.Timedelta(days=10))


def plot_e1rm_trend(e1rm_df: pd.DataFrame, exercise: str):
    """Line plot of estimated 1RM over time for one strength exercise."""
    if e1rm_df.empty:
        return None
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(e1rm_df["date"], e1rm_df["e1rm"], marker="o")
    ax.set_title(f"Estimated 1RM trend: {exercise}")
    ax.set_ylabel("e1RM (kg)")
    ax.grid(alpha=0.3)
    _shade_blocks(ax, e1rm_df["date"].min(), e1rm_df["date"].max())
    _fix_single_point_xlim(ax, e1rm_df["date"])
    fig.autofmt_xdate()
    return _save(fig, f"e1rm_{exercise}.png")


def plot_xbw_trend(xbw_df: pd.DataFrame, exercise: str):
    """Line plot of estimated e1RM as a multiple of bodyweight (xBW) over time for one main lift."""
    if xbw_df.empty:
        return None
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(xbw_df["date"], xbw_df["xbw"], marker="o", color="darkgreen")
    ax.set_title(f"xBW trend: {exercise}")
    ax.set_ylabel("e1RM / bodyweight")
    ax.grid(alpha=0.3)
    _shade_blocks(ax, xbw_df["date"].min(), xbw_df["date"].max())
    _fix_single_point_xlim(ax, xbw_df["date"])
    fig.autofmt_xdate()
    return _save(fig, f"xbw_{exercise}.png")


def plot_volume_load(volume_df: pd.DataFrame, label: str):
    """Bar chart of weekly (or however bucketed) strength volume load."""
    if volume_df.empty:
        return None
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.bar(volume_df["date"], volume_df["volume"], width=5)
    ax.set_title(f"Strength volume load: {label}")
    ax.set_ylabel("Volume (kg x reps)")
    ax.grid(alpha=0.3, axis="y")
    _fix_single_point_xlim(ax, volume_df["date"])
    fig.autofmt_xdate()
    return _save(fig, f"volume_{label}.png")


def plot_sprint_pr_trend(
    sprint_full: pd.DataFrame, exercise: str, distance_m: float, timing_method: str
):
    """Scatter/line of times over date for one (exercise, distance, timing_method), with the running best."""
    df = sprint_full[
        (sprint_full["exercise"] == exercise)
        & (sprint_full["distance_m"] == distance_m)
        & (sprint_full["timing_method"] == timing_method)
        & sprint_full["time_s"].notna()
        & sprint_full["date"].notna()
    ].sort_values("date")
    if df.empty:
        return None
    running_best = df["time_s"].cummin()
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.scatter(df["date"], df["time_s"], alpha=0.5, label="reps")
    ax.plot(
        df["date"], running_best, color="firebrick", marker="o", label="running best"
    )
    ax.set_title(f"{exercise} {distance_m}m ({timing_method}) - time trend")
    ax.set_ylabel("time (s)")
    ax.invert_yaxis()  # faster = better = up
    ax.legend()
    ax.grid(alpha=0.3)
    _fix_single_point_xlim(ax, df["date"])
    fig.autofmt_xdate()
    return _save(fig, f"sprint_pr_{exercise}_{int(distance_m)}m_{timing_method}.png")


def plot_kpi_trend(kpi_df: pd.DataFrame, test: str):
    """Line plot of one KPI test's value over time, with block shading."""
    df = kpi_df[
        (kpi_df["test"] == test) & kpi_df["value"].notna() & kpi_df["date"].notna()
    ].sort_values("date")
    if df.empty:
        return None
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(df["date"], df["value"], marker="o")
    ax.set_title(f"KPI trend: {test}")
    ax.set_ylabel("value")
    ax.grid(alpha=0.3)
    _shade_blocks(ax, df["date"].min(), df["date"].max())
    _fix_single_point_xlim(ax, df["date"])
    fig.autofmt_xdate()
    return _save(fig, f"kpi_{test}.png")


def plot_shin_trend(shin_series: pd.Series):
    """Shin score over time, with rolling 7/28-day worst-of overlays."""
    if shin_series.empty:
        return None
    full_range = pd.date_range(
        shin_series.index.min(), shin_series.index.max(), freq="D"
    )
    daily = shin_series.reindex(full_range)
    rolling_7 = daily.rolling("7D", min_periods=1).max()
    rolling_28 = daily.rolling("28D", min_periods=1).max()

    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.scatter(
        shin_series.index,
        shin_series.values,
        color="black",
        zorder=3,
        label="logged score",
    )
    ax.plot(rolling_7.index, rolling_7.values, color="orange", label="7-day worst")
    ax.plot(
        rolling_28.index,
        rolling_28.values,
        color="firebrick",
        alpha=0.6,
        label="28-day worst",
    )
    ax.set_title("Shin score trend")
    ax.set_ylabel("shin score (0-3)")
    ax.set_yticks([0, 1, 2, 3])
    ax.legend()
    ax.grid(alpha=0.3)
    fig.autofmt_xdate()
    return _save(fig, "shin_trend.png")


def plot_readiness(readiness_df: pd.DataFrame):
    """Daily SLJ vs rolling 2-week best, flagged low-readiness days highlighted."""
    if readiness_df.empty:
        return None
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(
        readiness_df["date"], readiness_df["slj_best_m"], marker="o", label="SLJ best"
    )
    ax.plot(
        readiness_df["date"],
        readiness_df["rolling_best_m"],
        color="grey",
        linestyle="--",
        label="rolling 2-week best",
    )
    flagged = readiness_df[readiness_df["flag_low_day"]]
    if not flagged.empty:
        ax.scatter(
            flagged["date"],
            flagged["slj_best_m"],
            color="firebrick",
            zorder=3,
            label="low-readiness day",
        )
    ax.set_title("Daily readiness (standing long jump)")
    ax.set_ylabel("SLJ (m)")
    ax.legend()
    ax.grid(alpha=0.3)
    _fix_single_point_xlim(ax, readiness_df["date"])
    fig.autofmt_xdate()
    return _save(fig, "readiness.png")


def plot_training_load(daily_load, acwr_df: pd.DataFrame):
    """Two-panel figure: daily training load bars, and ACWR line with a reference band."""
    if daily_load.empty or acwr_df.empty:
        return None
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9, 7), sharex=True)
    ax1.bar(daily_load.index, daily_load.values, width=1, color="steelblue")
    ax1.set_title("Daily training load (session RPE x duration)")
    ax1.set_ylabel("load (a.u.)")
    ax1.grid(alpha=0.3, axis="y")

    ax2.plot(acwr_df["date"], acwr_df["acwr"], color="darkorange")
    ax2.axhspan(0.8, 1.3, color="green", alpha=0.1, label="typical 'safer' band")
    ax2.set_title("Acute:Chronic Workload Ratio (7d / 28d)")
    ax2.set_ylabel("ACWR")
    ax2.legend()
    ax2.grid(alpha=0.3)
    fig.autofmt_xdate()
    return _save(fig, "training_load.png")


def plot_bodyweight_trend(bodyweight_df: pd.DataFrame):
    """Logged bodyweight vs. the rate-driven target trajectory (metrics.bodyweight_vs_goal)."""
    if bodyweight_df.empty:
        return None
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(
        bodyweight_df["date"],
        bodyweight_df["bodyweight_kg"],
        marker="o",
        label="logged",
    )
    ax.plot(
        bodyweight_df["date"],
        bodyweight_df["target_kg"],
        color="grey",
        linestyle="--",
        label=f"target ({config.BODYWEIGHT_TARGET_KG_PER_WEEK * 1000:.0f} g/week)",
    )
    ax.set_title("Bodyweight vs. target")
    ax.set_ylabel("kg")
    ax.legend()
    ax.grid(alpha=0.3)
    _fix_single_point_xlim(ax, bodyweight_df["date"])
    fig.autofmt_xdate()
    return _save(fig, "bodyweight_trend.png")


def plot_sleep_debt(sleep_df: pd.DataFrame):
    """Two-panel figure: nightly sleep hours vs. goal, and rolling accumulated sleep debt."""
    if sleep_df.empty:
        return None
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9, 7), sharex=True)

    colors = sleep_df["single_night_flag"].map({True: "firebrick", False: "steelblue"})
    ax1.bar(sleep_df["date"], sleep_df["sleep_h"], color=colors, width=0.8)
    ax1.axhline(config.SLEEP_GOAL_HOURS, color="grey", linestyle="--", label="goal")
    ax1.set_title("Nightly sleep")
    ax1.set_ylabel("hours")
    ax1.legend()
    ax1.grid(alpha=0.3, axis="y")

    ax2.plot(sleep_df["date"], sleep_df["rolling_debt_h"], color="darkorange")
    ax2.axhline(
        config.SLEEP_DEBT_THRESHOLD_H,
        color="firebrick",
        linestyle="--",
        label="debt threshold",
    )
    ax2.set_title(f"Rolling {config.SLEEP_DEBT_WINDOW_DAYS}-day accumulated sleep debt")
    ax2.set_ylabel("hours")
    ax2.legend()
    ax2.grid(alpha=0.3)
    fig.autofmt_xdate()
    return _save(fig, "sleep_debt.png")


def plot_recovery_trend(recovery_df: pd.DataFrame):
    """Three-panel figure: daily RHR, HRV and Garmin sleep score, each with a 7-day rolling average overlay."""
    if recovery_df.empty:
        return None
    panels = [
        (
            "rhr",
            "rhr_7d_avg",
            "Resting heart rate",
            "bpm",
            config.RHR_CHART_PAD_BPM,
            0,
            None,
        ),
        ("hrv", "hrv_7d_avg", "HRV", "ms", config.HRV_CHART_PAD_MS, 0, None),
        (
            "sleep_score",
            "sleep_score_7d_avg",
            "Garmin sleep score",
            "score",
            config.SLEEP_SCORE_CHART_PAD,
            config.SLEEP_SCORE_MIN,
            config.SLEEP_SCORE_MAX,
        ),
    ]
    fig, axes = plt.subplots(len(panels), 1, figsize=(9, 10), sharex=True)
    for ax, (col, avg_col, title, ylabel, pad, floor, ceiling) in zip(axes, panels):
        daily = recovery_df.dropna(subset=[col])
        if not daily.empty:
            ax.scatter(
                daily["date"], daily[col], color="steelblue", alpha=0.6, label="daily"
            )
        avg = recovery_df.dropna(subset=[avg_col])
        if not avg.empty:
            ax.plot(avg["date"], avg[avg_col], color="darkorange", label="7-day avg")

        bounds = metrics.axis_bounds(
            pd.concat([recovery_df[col], recovery_df[avg_col]]), pad, floor, ceiling
        )
        ax.set_ylim(*bounds)

        ax.set_title(title)
        ax.set_ylabel(ylabel)
        ax.legend()
        ax.grid(alpha=0.3)
    fig.autofmt_xdate()
    return _save(fig, "recovery_trend.png")


def plot_execution_score_trend(df: pd.DataFrame):
    """Per-session execution score (0-3) over time, with a 7-day rolling average."""
    if df.empty:
        return None
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.scatter(
        df["date"], df["execution_score"], color="steelblue", alpha=0.6, label="session"
    )
    ax.plot(
        df["date"], df["execution_score_7d_avg"], color="darkorange", label="7-day avg"
    )
    ax.set_title("Session execution score")
    ax.set_ylabel("execution score (0-3)")
    ax.set_yticks([0, 1, 2, 3])
    ax.legend()
    ax.grid(alpha=0.3)
    fig.autofmt_xdate()
    return _save(fig, "execution_score.png")


def plot_weekly_review_trend(df: pd.DataFrame):
    """Subjective weekly score (1-10) over time, with a 4-week rolling average."""
    if df.empty:
        return None
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.bar(
        df["week_start"],
        df["score"],
        color="steelblue",
        width=5,
        alpha=0.6,
        label="week",
    )
    ax.plot(
        df["week_start"],
        df["score_4wk_avg"],
        color="darkorange",
        marker="o",
        label="4-week avg",
    )
    ax.set_title("Weekly subjective score")
    ax.set_ylabel("score (1-10)")
    ax.set_ylim(0, 10)
    ax.legend()
    ax.grid(alpha=0.3, axis="y")
    fig.autofmt_xdate()
    return _save(fig, "weekly_review.png")


def plot_jump_trend(jump_trend_df: pd.DataFrame, exercise: str):
    """Line plot of best jump_m per session date for one jump exercise."""
    if jump_trend_df.empty:
        return None
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(jump_trend_df["date"], jump_trend_df["jump_m"], marker="o")
    ax.set_title(f"Jump trend: {exercise}")
    ax.set_ylabel("distance/height (m)")
    ax.grid(alpha=0.3)
    _shade_blocks(ax, jump_trend_df["date"].min(), jump_trend_df["date"].max())
    _fix_single_point_xlim(ax, jump_trend_df["date"])
    fig.autofmt_xdate()
    return _save(fig, f"jump_{exercise}.png")


def plot_weekly_sprint_volume(volume_check_df: pd.DataFrame):
    """Per-session high-intensity sprint distance vs. the 150-250m guideline band."""
    if volume_check_df.empty:
        return None
    low, high = config.SPRINT_VOLUME_RANGE_M
    fig, ax = plt.subplots(figsize=(9, 4.5))
    colors = volume_check_df["in_range"].map({True: "steelblue", False: "firebrick"})
    ax.bar(
        volume_check_df["date"],
        volume_check_df["total_distance_m"],
        color=colors,
        width=1.5,
    )
    ax.axhspan(low, high, color="green", alpha=0.1, label=f"guideline ({low}-{high}m)")
    ax.set_title("Sprint high-intensity volume per session")
    ax.set_ylabel("distance (m)")
    ax.legend()
    ax.grid(alpha=0.3, axis="y")
    fig.autofmt_xdate()
    return _save(fig, "sprint_volume.png")
