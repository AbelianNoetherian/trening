"""
Chart generation for the training log -- Plotly, returned as Figure objects
for dashboard.py's st.plotly_chart(), not saved to disk. Only the chart
types the dashboard actually displays via st.image used to live here
(shin trend, readiness, training load, execution score, KPI, sprint volume,
sprint PR) -- the rest (recovery, bodyweight, sleep, weekly review, strength
e1RM/xBW/volume, jump trend) were dropped since dashboard.py builds its own
native Altair charts for those and the markdown report no longer embeds
chart images (see report.py).

Colors are set explicitly for a dark surface rather than relying on
Streamlit's implicit plotly re-theming (st.plotly_chart's default
theme="streamlit") -- that behavior is undocumented/unversioned, the same
kind of thing that bit the running-indicator icon discussion earlier.
dashboard.py passes theme=None so this file's styling is what actually
renders. Values are the dark-mode slots from the project's data-viz skill
(references/palette.md) -- not eyeballed.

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

# --- Dark theme (dataviz skill's references/palette.md, dark column) ------

# Matches Streamlit's built-in Dark theme backgroundColor exactly (not just a
# similar dark gray) -- anything else leaves the figure paper reading as a
# visibly separate, duller "box" floating on the app's actual (blacker)
# background rather than blending into it.
SURFACE = "#0e1117"
WHITE = "#f7f6ef"
INK_PRIMARY = "#db86cd"
INK_SECONDARY = "#c3c2b7"
INK_MUTED = "#898781"
GRIDLINE = "#2c2c2a"
AXIS_LINE = "#383835"
FONT_FAMILY = "system-ui, -apple-system, 'Segoe UI', sans-serif"

# Categorical, fixed order -- used for series identity, never for good/bad state.
CAT_BLUE = "#2283d3"
CAT_ORANGE = "#da8618"
CAT_AQUA = "#51ecbe"
CAT_VIOLET = "#b34ddb"

# Status, reserved -- used only when a series/band means good->bad, never for
# plain series identity (dataviz skill's collision rule).
STATUS_GOOD = "#27c1f5"
STATUS_WARNING = "#dbf22c"
STATUS_SERIOUS = "#e8ad23"
STATUS_CRITICAL = "#de3210"

_LINE_WIDTH = 3
_LINE_WIDTH_SECONDARY = 2.25


def _apply_theme(fig: go.Figure) -> go.Figure:
    """Dark surface, legible ink, transparent legend/hover -- applied to every chart before it's returned."""
    fig.update_layout(
        # plotly_dark as the base template first -- Plotly's default
        # template ("plotly", a light theme) otherwise still supplies
        # anything this function doesn't explicitly override (e.g.
        # colorway, modebar, various subtle grays), which is what was
        # reading as a faded/washed-out look even with the explicit colors
        # below set. Everything after this in the call overrides it
        # directly, so plotly_dark only fills gaps, it doesn't fight them.
        template="plotly_dark",
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        font=dict(color=INK_PRIMARY, family=FONT_FAMILY),
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(color=INK_SECONDARY)),
        hoverlabel=dict(bgcolor=SURFACE, font_color=INK_PRIMARY, bordercolor=AXIS_LINE),
        margin=dict(t=50, b=40, l=55, r=20),
    )
    fig.update_xaxes(
        gridcolor=GRIDLINE,
        linecolor=AXIS_LINE,
        zerolinecolor=AXIS_LINE,
        tickfont=dict(color=INK_MUTED),
    )
    fig.update_yaxes(
        gridcolor=GRIDLINE,
        linecolor=AXIS_LINE,
        zerolinecolor=AXIS_LINE,
        tickfont=dict(color=INK_MUTED),
    )
    # subplot_titles (make_subplots) land as layout annotations with no color set.
    for ann in fig.layout.annotations or ():
        if ann.font.color is None:
            ann.font.color = INK_PRIMARY
    return fig


def _lerp_hex(c1: str, c2: str, t: float) -> str:
    """Linear-interpolate two '#rrggbb' colors at t in [0, 1]."""
    r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
    r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
    r, g, b = (
        round(r1 + (r2 - r1) * t),
        round(g1 + (g2 - g1) * t),
        round(b1 + (b2 - b1) * t),
    )
    return f"#{r:02x}{g:02x}{b:02x}"


def _gradient_bands(
    fig: go.Figure,
    y0: float,
    y1: float,
    stops: list,
    n: int = 48,
    opacity: float = 0.34,
    row: Optional[int] = None,
    col: Optional[int] = None,
) -> None:
    """
    Approximate a continuous vertical color gradient as `n` thin stacked
    bands, interpolated between `stops` -- a list of (value, hex) control
    points in ascending value order (values outside the first/last stop
    clamp to that stop's color). Plotly has no native gradient-fill rect, so
    this is the standard workaround: bands thin enough to read as smooth.
    """
    kwargs = {"row": row, "col": col or 1} if row is not None else {}
    values = [v for v, _ in stops]
    step = (y1 - y0) / n
    for i in range(n):
        mid = y0 + (i + 0.5) * step
        if mid <= values[0]:
            color = stops[0][1]
        elif mid >= values[-1]:
            color = stops[-1][1]
        else:
            j = next(
                k for k in range(len(values) - 1) if values[k] <= mid <= values[k + 1]
            )
            v_lo, c_lo = stops[j]
            v_hi, c_hi = stops[j + 1]
            color = _lerp_hex(c_lo, c_hi, (mid - v_lo) / (v_hi - v_lo))
        fig.add_hrect(
            y0=y0 + i * step,
            y1=y0 + (i + 1) * step,
            fillcolor=color,
            opacity=opacity,
            line_width=0,
            layer="below",
            **kwargs,
        )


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
            fillcolor=INK_MUTED,
            opacity=0.18,
            line_width=0,
            annotation_text=name,
            annotation_position="top",
            annotation_font_color=INK_PRIMARY,
            annotation_font_size=10,
            layer="below",
            **kwargs,
        )


def _shade_flagged_days(
    fig: go.Figure,
    ranges: list,
    label: str,
    row: Optional[int] = None,
    col: Optional[int] = None,
) -> None:
    """
    Red band over each [start, end] flagged-day range (metrics.
    flagged_date_ranges) -- e.g. an injury stretch on the shin/training-load
    charts. One vrect per contiguous range rather than per day, and each
    day's actual width is padded by 12h on both sides so a single flagged
    day still reads as a visible band rather than a hairline.
    """
    kwargs = {"row": row, "col": col or 1} if row is not None else {}
    for i, (start, end) in enumerate(ranges):
        fig.add_vrect(
            x0=start - pd.Timedelta(hours=12),
            x1=end + pd.Timedelta(hours=12),
            fillcolor=STATUS_CRITICAL,
            opacity=0.22,
            line_width=0,
            annotation_text=label if i == 0 else None,
            annotation_position="top left",
            annotation_font_color=STATUS_CRITICAL,
            annotation_font_size=10,
            layer="below",
            **kwargs,
        )


def _padded_range(
    values, pad: float, floor: Optional[float] = None, ceiling: Optional[float] = None
) -> tuple:
    """
    Min/max of `values` padded by `pad` on each side and clipped to
    [floor, ceiling]. Used to zoom a y-axis to where the plotted line(s)
    actually sit instead of a fixed nominal scale -- e.g. shin score parked
    at 0 for weeks straight still leaves a lot of dead space on a hard-coded
    0-3 axis. floor/ceiling keep it from ever exceeding the scale's real
    meaning (a shin score axis still can't go outside roughly -0.2..3.2).
    """
    valid = pd.Series(values).dropna()
    if valid.empty:
        return (
            floor if floor is not None else 0.0,
            ceiling if ceiling is not None else 1.0,
        )
    low, high = float(valid.min()) - pad, float(valid.max()) + pad
    if floor is not None:
        low = max(low, floor)
    if ceiling is not None:
        high = min(high, ceiling)
    if low >= high:  # degenerate: every value clipped to the same edge
        low, high = low - 0.5, high + 0.5
    return (low, high)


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


def plot_shin_trend(
    shin_series: pd.Series, injury_ranges: Optional[list] = None
) -> Optional[go.Figure]:
    """
    Shin score over time (0 good -> 3 critical background bands), with
    rolling 7/28-day AVERAGE lines for trend smoothing. The rolling WORST
    (max) -- the number that actually drives the traffic-light/spike rule --
    is called out as a fixed text annotation instead of its own line, so it
    reads as a current status rather than another (jagged, step-y) trend to
    parse. injury_ranges (metrics.flagged_date_ranges(daily_log_df,
    "injury")) shades logged injury stretches so a shin-score dip during one
    doesn't read as an unexplained trend.
    """
    if shin_series.empty:
        return None
    full_range = pd.date_range(
        shin_series.index.min(), shin_series.index.max(), freq="D"
    )
    daily = shin_series.reindex(full_range)
    rolling_7_avg = daily.rolling("7D", min_periods=1).mean()
    rolling_28_avg = daily.rolling("28D", min_periods=1).mean()
    worst_7 = int(daily.rolling("7D", min_periods=1).max().iloc[-1])
    worst_28 = int(daily.rolling("28D", min_periods=1).max().iloc[-1])

    fig = go.Figure()
    _gradient_bands(
        fig,
        -0.2,
        3.2,
        stops=[
            (0, STATUS_GOOD),
            (1, STATUS_WARNING),
            (2, STATUS_SERIOUS),
            (3, STATUS_CRITICAL),
        ],
    )
    if injury_ranges:
        _shade_flagged_days(fig, injury_ranges, "injury")
    fig.add_trace(
        go.Scatter(
            x=rolling_7_avg.index,
            y=rolling_7_avg.values,
            mode="lines",
            line=dict(color=INK_SECONDARY, width=_LINE_WIDTH),
            name="7-day avg",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=rolling_28_avg.index,
            y=rolling_28_avg.values,
            mode="lines",
            line=dict(color=CAT_AQUA, width=_LINE_WIDTH_SECONDARY),
            name="28-day avg",
        )
    )
    fig.add_annotation(
        xref="paper",
        yref="paper",
        x=1,
        y=1.14,
        showarrow=False,
        align="right",
        text=f"worst this week: {worst_7}  |  worst this month: {worst_28}",
        font=dict(color=INK_SECONDARY, size=12),
    )
    y_range = _padded_range(
        pd.concat([rolling_7_avg, rolling_28_avg]), pad=0.3, floor=-0.2, ceiling=3.2
    )
    fig.update_layout(
        title="Shin score trend",
        yaxis=dict(title="shin score (0-3)", tickvals=[0, 1, 2, 3], range=y_range),
        height=_HEIGHT,
    )
    return _apply_theme(fig)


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
            line=dict(color=CAT_BLUE, width=_LINE_WIDTH),
            name="SLJ best",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=readiness_df["date"],
            y=readiness_df["rolling_best_m"],
            mode="lines",
            line=dict(color=INK_SECONDARY, dash="dash", width=_LINE_WIDTH_SECONDARY),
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
                marker=dict(
                    color=STATUS_CRITICAL,
                    size=7,
                    line=dict(color=INK_PRIMARY, width=1),
                ),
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
    return _apply_theme(fig)


def plot_training_load(
    daily_load, acwr_df: pd.DataFrame, injury_ranges: Optional[list] = None
) -> Optional[go.Figure]:
    """
    Two-panel figure: daily training load bars, and ACWR line with a
    reference band. injury_ranges (metrics.flagged_date_ranges(daily_log_df,
    "injury")) shades logged injury stretches on both panels -- a load drop
    during one is expected, not a training gap to worry about.
    """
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
        vertical_spacing=0.14,
    )
    fig.add_trace(
        go.Bar(
            x=daily_load.index, y=daily_load.values, marker_color=CAT_BLUE, name="load"
        ),
        row=1,
        col=1,
    )
    if injury_ranges:
        _shade_flagged_days(fig, injury_ranges, "injury", row=1, col=1)

    # A dark "halo" line under the bright one keeps it legible over every
    # color in the gradient behind it, not just some of them. Added before
    # the gradient bands below: Plotly's add_hrect(row=, col=) silently
    # no-ops if that subplot has no trace in it yet at call time, so a row's
    # first trace has to exist before shapes can target it -- layer="below"
    # on the bands still keeps them rendering behind these lines regardless
    # of add order.
    fig.add_trace(
        go.Scatter(
            x=acwr_df["date"],
            y=acwr_df["acwr"],
            mode="lines",
            line=dict(color=SURFACE, width=_LINE_WIDTH + 3),
            opacity=0.55,
            hoverinfo="skip",
            showlegend=False,
        ),
        row=2,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=acwr_df["date"],
            y=acwr_df["acwr"],
            mode="lines",
            line=dict(color=INK_SECONDARY, width=_LINE_WIDTH),
            name="ACWR",
        ),
        row=2,
        col=1,
    )
    if injury_ranges:
        _shade_flagged_days(fig, injury_ranges, "injury", row=2, col=1)

    # Continuous risk gradient rather than one flat "safer" band: good
    # (0.8-1.3) fading out to warning/serious/critical on both sides --
    # undertraining and overreaching are both real, just not equally severe.
    # The range always includes the 0.8-1.3 reference band itself (so the
    # "typical safer band" annotation/shading is never cropped out) but no
    # longer force-extends all the way to 0/2.0 when the actual ACWR data
    # never gets that extreme -- that left a lot of dead space above/below
    # a line that, in practice, mostly hugs 1.0.
    acwr_y0 = min(0.8, float(acwr_df["acwr"].min()) - 0.1)
    acwr_y1 = max(1.3, float(acwr_df["acwr"].max()) + 0.1)
    _gradient_bands(
        fig,
        acwr_y0,
        acwr_y1,
        stops=[
            (acwr_y0, STATUS_WARNING),
            (0.8, STATUS_GOOD),
            (1.3, STATUS_GOOD),
            (1.6, STATUS_SERIOUS),
            (max(2.0, acwr_y1), STATUS_CRITICAL),
        ],
        row=2,
        col=1,
    )
    fig.add_annotation(
        xref="paper",
        yref="y2",
        x=0,
        y=1.55,
        showarrow=False,
        align="left",
        xanchor="left",
        text="green = typical safer band (0.8-1.3)",
        font=dict(color=WHITE, size=11),
    )
    fig.update_yaxes(title_text="load (a.u.)", row=1, col=1)
    fig.update_yaxes(title_text="ACWR", row=2, col=1)
    fig.update_layout(height=_HEIGHT_TALL, showlegend=False)
    return _apply_theme(fig)


def plot_execution_score_trend(df: pd.DataFrame) -> Optional[go.Figure]:
    """Per-session execution score (0 critical -> 3 good background bands), with a 7-day rolling average."""
    if df.empty:
        return None
    fig = go.Figure()
    _gradient_bands(
        fig,
        -0.2,
        3.2,
        stops=[
            (0, STATUS_CRITICAL),
            (1, STATUS_SERIOUS),
            (2, STATUS_WARNING),
            (3, STATUS_GOOD),
        ],
    )
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["execution_score_7d_avg"],
            mode="lines",
            line=dict(color=INK_SECONDARY, width=_LINE_WIDTH),
            name="7-day avg",
        )
    )
    y_range = _padded_range(
        df["execution_score_7d_avg"], pad=0.3, floor=-0.2, ceiling=3.2
    )
    fig.update_layout(
        title="Session execution score",
        yaxis=dict(title="execution score (0-3)", tickvals=[0, 1, 2, 3], range=y_range),
        height=_HEIGHT,
    )
    return _apply_theme(fig)


# Fixed color per timing method (identity follows the method, not its rank);
# untimed/unknown methods share the muted ink.
_TIMING_METHOD_COLORS = {
    "photocell": CAT_BLUE,
    "video240": CAT_ORANGE,
    "video60": CAT_AQUA,
    "hand": CAT_VIOLET,
}


def plot_kpi_trend(kpi_df: pd.DataFrame, test: str) -> Optional[go.Figure]:
    """
    One KPI test's value over time, one series per timing method -- times
    from different methods are never joined into one line -- with block shading.
    """
    df = kpi_df[
        (kpi_df["test"] == test) & kpi_df["value"].notna() & kpi_df["date"].notna()
    ].sort_values("date")
    if df.empty:
        return None
    methods = df["timing_method"].fillna("unknown")
    fig = go.Figure()
    for method in sorted(methods.unique(), key=lambda m: (m not in _TIMING_METHOD_COLORS, m)):
        part = df[methods == method]
        fig.add_trace(
            go.Scatter(
                x=part["date"],
                y=part["value"],
                mode="markers+lines",
                line=dict(color=_TIMING_METHOD_COLORS.get(method, INK_MUTED), width=_LINE_WIDTH),
                name=method,
            )
        )
    fig.update_layout(
        title=f"KPI trend: {test} (by timing method)",
        yaxis_title="value",
        height=_HEIGHT,
        showlegend=True,
    )
    _shade_blocks(fig, df["date"].min(), df["date"].max())
    xrange = _single_point_xrange(df["date"])
    if xrange:
        fig.update_xaxes(range=xrange)
    return _apply_theme(fig)


def plot_weekly_sprint_volume(volume_check_df: pd.DataFrame) -> Optional[go.Figure]:
    """Per-session high-intensity sprint distance vs. the 150-250m guideline band -- in/out of range is a status, not an identity."""
    if volume_check_df.empty:
        return None
    low, high = config.SPRINT_VOLUME_RANGE_M
    colors = volume_check_df["in_range"].map(
        {True: STATUS_GOOD, False: STATUS_CRITICAL}
    )
    fig = go.Figure()
    fig.add_hrect(
        y0=low,
        y1=high,
        fillcolor=STATUS_GOOD,
        opacity=0.32,
        line_width=0,
        layer="below",
        annotation_text=f"guideline ({low}-{high}m)",
        annotation_position="top left",
        annotation_font_color=WHITE,
    )
    fig.add_trace(
        go.Bar(
            x=volume_check_df["date"],
            y=volume_check_df["total_distance_m"],
            marker_color=colors,
            name="distance",
        )
    )
    fig.update_layout(
        title="Sprint high-intensity volume per session",
        yaxis_title="distance (m)",
        height=_HEIGHT,
        showlegend=False,
    )
    return _apply_theme(fig)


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
            marker=dict(color=CAT_BLUE, opacity=0.85, size=8),
            name="reps",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=running_best,
            mode="lines",
            line=dict(color=CAT_ORANGE, width=_LINE_WIDTH, shape="hv"),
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
    return _apply_theme(fig)


def plot_sprint_distance_estimate(result: dict) -> Optional[go.Figure]:
    """
    Fitted time-vs-distance curve from metrics.sprint_distance_estimates --
    a solid line where the model is directly calibrated/interpolated (up to
    60m), dashed past that where it's extrapolated with an explicit
    top-speed decay assumption. The two measured KPI times (standing 30m,
    flying 30m -- the calibration inputs themselves) are marked distinctly
    from the modeled curve.
    """
    if not result.get("available"):
        return None
    curve = result["curve"]
    calibrated = curve[curve["distance_m"] <= 60.0]
    extrapolated = curve[curve["distance_m"] >= 60.0]  # >= so the dash connects at 60m

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=calibrated["distance_m"],
            y=calibrated["time_s"],
            mode="lines",
            line=dict(color=CAT_BLUE, width=_LINE_WIDTH),
            name="modeled",
        )
    )
    if not extrapolated.empty:
        fig.add_trace(
            go.Scatter(
                x=extrapolated["distance_m"],
                y=extrapolated["time_s"],
                mode="lines",
                line=dict(color=CAT_BLUE, width=_LINE_WIDTH, dash="dash"),
                name="extrapolated (60m+)",
            )
        )
    measured = pd.DataFrame(
        [
            {"distance_m": 30.0, "time_s": result["standing_30m_s"]},
            {
                "distance_m": 60.0,
                "time_s": result["standing_30m_s"] + result["flying_30m_s"],
            },
        ]
    )
    fig.add_trace(
        go.Scatter(
            x=measured["distance_m"],
            y=measured["time_s"],
            mode="markers",
            marker=dict(
                color=STATUS_GOOD,
                size=10,
                symbol="diamond",
                line=dict(color=SURFACE, width=1),
            ),
            name="calibration (60m is combined)",
        )
    )
    fig.update_layout(
        title="Estimated sprint time vs. distance",
        xaxis_title="distance (m)",
        yaxis_title="time (s)",
        height=_HEIGHT,
    )
    return _apply_theme(fig)
