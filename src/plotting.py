"""
Chart generation for the training log -- Plotly, returned as Figure objects
for dashboard.py's st.plotly_chart(), not saved to disk. Only the chart
types the dashboard actually displays via st.image used to live here
(shin trend, readiness, training load, execution score, KPI, sprint volume,
sprint PR) -- the rest (recovery, bodyweight, sleep, weekly review, strength
e1RM/xBW/volume, jump trend) were dropped since dashboard.py builds its own
native Altair charts for those and the markdown report no longer embeds
chart images (see report.py).

Kept deliberately simple: one function per chart, no shared plotting
classes.
"""

from typing import Optional

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

import config

_HEIGHT = 420
_HEIGHT_TALL = 750


def _shade_blocks(
    fig: go.Figure, start: pd.Timestamp, end: pd.Timestamp, row: Optional[int] = None
) -> None:
    """Lightly shade+label the approximate program blocks (config.BLOCK_CALENDAR) behind a time-series plot."""
    kwargs = {"row": row, "col": 1} if row is not None else {}
    for name, block_start, block_end in config.BLOCK_CALENDAR:
        block_start, block_end = pd.Timestamp(block_start), pd.Timestamp(block_end)
        overlap_start, overlap_end = max(block_start, start), min(block_end, end)
        if overlap_start >= overlap_end:
            continue
        fig.add_vrect(
            x0=overlap_start,
            x1=overlap_end,
            fillcolor="grey",
            opacity=0.08,
            line_width=0,
            annotation_text=name,
            annotation_position="top",
            annotation_font_color="grey",
            annotation_font_size=10,
            **kwargs,
        )


def _single_point_xrange(dates) -> Optional[tuple]:
    """
    Plotly's date autorange pads a single data point sensibly by default in
    most cases, but a fixed +/-10 day window is more predictable than
    relying on that, matching the old matplotlib behavior.
    """
    unique_dates = pd.to_datetime(pd.Series(dates)).dropna().unique()
    if len(unique_dates) == 1:
        center = pd.Timestamp(unique_dates[0])
        return (center - pd.Timedelta(days=10), center + pd.Timedelta(days=10))
    return None


def plot_shin_trend(shin_series: pd.Series) -> Optional[go.Figure]:
    """Shin score over time, with rolling 7/28-day worst-of overlays."""
    if shin_series.empty:
        return None
    full_range = pd.date_range(
        shin_series.index.min(), shin_series.index.max(), freq="D"
    )
    daily = shin_series.reindex(full_range)
    rolling_7 = daily.rolling("7D", min_periods=1).max()
    rolling_28 = daily.rolling("28D", min_periods=1).max()

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=shin_series.index,
            y=shin_series.values,
            mode="markers",
            marker=dict(color="black"),
            name="logged score",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=rolling_7.index,
            y=rolling_7.values,
            mode="lines",
            line=dict(color="orange"),
            name="7-day worst",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=rolling_28.index,
            y=rolling_28.values,
            mode="lines",
            line=dict(color="firebrick"),
            opacity=0.6,
            name="28-day worst",
        )
    )
    fig.update_layout(
        title="Shin score trend",
        yaxis=dict(title="shin score (0-3)", tickvals=[0, 1, 2, 3], range=[-0.2, 3.2]),
        height=_HEIGHT,
    )
    return fig


def plot_readiness(readiness_df: pd.DataFrame) -> Optional[go.Figure]:
    """Daily SLJ vs rolling 2-week best, flagged low-readiness days highlighted."""
    if readiness_df.empty:
        return None
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=readiness_df["date"],
            y=readiness_df["slj_best_m"],
            mode="lines+markers",
            name="SLJ best",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=readiness_df["date"],
            y=readiness_df["rolling_best_m"],
            mode="lines",
            line=dict(color="grey", dash="dash"),
            name="rolling 2-week best",
        )
    )
    flagged = readiness_df[readiness_df["flag_low_day"]]
    if not flagged.empty:
        fig.add_trace(
            go.Scatter(
                x=flagged["date"],
                y=flagged["slj_best_m"],
                mode="markers",
                marker=dict(color="firebrick", size=10),
                name="low-readiness day",
            )
        )
    fig.update_layout(
        title="Daily readiness (standing long jump)",
        yaxis_title="SLJ (m)",
        height=_HEIGHT,
    )
    xrange = _single_point_xrange(readiness_df["date"])
    if xrange:
        fig.update_xaxes(range=xrange)
    return fig


def plot_training_load(daily_load, acwr_df: pd.DataFrame) -> Optional[go.Figure]:
    """Two-panel figure: daily training load bars, and ACWR line with a reference band."""
    if daily_load.empty or acwr_df.empty:
        return None
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        subplot_titles=[
            "Daily training load (session RPE x duration)",
            "Acute:Chronic Workload Ratio (7d / 28d)",
        ],
        vertical_spacing=0.12,
    )
    fig.add_trace(
        go.Bar(
            x=daily_load.index,
            y=daily_load.values,
            marker_color="steelblue",
            name="load",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=acwr_df["date"],
            y=acwr_df["acwr"],
            mode="lines",
            line=dict(color="darkorange"),
            name="ACWR",
        ),
        row=2,
        col=1,
    )
    fig.add_hrect(
        y0=0.8,
        y1=1.3,
        fillcolor="green",
        opacity=0.1,
        line_width=0,
        row=2,
        col=1,
        annotation_text="typical 'safer' band",
        annotation_position="top left",
    )
    fig.update_yaxes(title_text="load (a.u.)", row=1, col=1)
    fig.update_yaxes(title_text="ACWR", row=2, col=1)
    fig.update_layout(height=_HEIGHT_TALL, showlegend=False)
    return fig


def plot_execution_score_trend(df: pd.DataFrame) -> Optional[go.Figure]:
    """Per-session execution score (0-3) over time, with a 7-day rolling average."""
    if df.empty:
        return None
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["execution_score"],
            mode="markers",
            marker=dict(color="steelblue", opacity=0.6),
            name="session",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["execution_score_7d_avg"],
            mode="lines",
            line=dict(color="darkorange"),
            name="7-day avg",
        )
    )
    fig.update_layout(
        title="Session execution score",
        yaxis=dict(
            title="execution score (0-3)", tickvals=[0, 1, 2, 3], range=[-0.2, 3.2]
        ),
        height=_HEIGHT,
    )
    return fig


def plot_kpi_trend(kpi_df: pd.DataFrame, test: str) -> Optional[go.Figure]:
    """Line plot of one KPI test's value over time, with block shading."""
    df = kpi_df[
        (kpi_df["test"] == test) & kpi_df["value"].notna() & kpi_df["date"].notna()
    ].sort_values("date")
    if df.empty:
        return None
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(x=df["date"], y=df["value"], mode="lines+markers", name=test)
    )
    fig.update_layout(title=f"KPI trend: {test}", yaxis_title="value", height=_HEIGHT)
    _shade_blocks(fig, df["date"].min(), df["date"].max())
    xrange = _single_point_xrange(df["date"])
    if xrange:
        fig.update_xaxes(range=xrange)
    return fig


def plot_weekly_sprint_volume(volume_check_df: pd.DataFrame) -> Optional[go.Figure]:
    """Per-session high-intensity sprint distance vs. the 150-250m guideline band."""
    if volume_check_df.empty:
        return None
    low, high = config.SPRINT_VOLUME_RANGE_M
    colors = volume_check_df["in_range"].map({True: "steelblue", False: "firebrick"})
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=volume_check_df["date"],
            y=volume_check_df["total_distance_m"],
            marker_color=colors,
            name="distance",
        )
    )
    fig.add_hrect(
        y0=low,
        y1=high,
        fillcolor="green",
        opacity=0.1,
        line_width=0,
        annotation_text=f"guideline ({low}-{high}m)",
        annotation_position="top left",
    )
    fig.update_layout(
        title="Sprint high-intensity volume per session",
        yaxis_title="distance (m)",
        height=_HEIGHT,
        showlegend=False,
    )
    return fig


def plot_sprint_pr_trend(
    sprint_full: pd.DataFrame, exercise: str, distance_m: float, timing_method: str
) -> Optional[go.Figure]:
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
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["time_s"],
            mode="markers",
            marker=dict(opacity=0.5),
            name="reps",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=running_best,
            mode="lines+markers",
            line=dict(color="firebrick"),
            name="running best",
        )
    )
    fig.update_layout(
        title=f"{exercise} {distance_m}m ({timing_method}) - time trend",
        yaxis=dict(title="time (s)", autorange="reversed"),  # faster = better = up
        height=_HEIGHT,
    )
    xrange = _single_point_xrange(df["date"])
    if xrange:
        fig.update_xaxes(range=xrange)
    return fig
