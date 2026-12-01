"""
Assemble the markdown training report from precomputed context.

report.py takes a single `ctx` dict (built by main.py from data.py/metrics.py
outputs) and renders it into one markdown file -- text and tables only, no
chart images. The dashboard (dashboard.py) is the primary consumer of the
charts now; this report is a secondary, occasional CLI sanity check
(`python main.py --offline`), so it isn't worth maintaining a second static
image pipeline for it. Kept as plain string-building -- no templating
engine, easy to tweak section by section.
"""

from pathlib import Path

import pandas as pd

import config


def _table(df: pd.DataFrame, max_rows: int = 15) -> str:
    if df is None or df.empty:
        return "_(no data)_"
    return df.head(max_rows).to_markdown(index=False)


def _recent_cutoff(today=None) -> pd.Timestamp:
    """Monday of last week -- filters the recency-scoped alerts below to current + previous week only."""
    today = pd.Timestamp(today if today is not None else config.today()).normalize()
    this_week_start = today - pd.Timedelta(days=today.weekday())
    return this_week_start - pd.Timedelta(days=7)


def _section_alerts(ctx: dict) -> str:
    lines = ["## Checks & warnings\n"]
    cutoff = _recent_cutoff(ctx.get("as_of"))

    shin = ctx.get("shin_alert", {})
    lines.append(f"- **Shin status:** {shin.get('note', 'no data yet')}")

    readiness_today = ctx.get("readiness_flagged_today")
    if readiness_today is True:
        lines.append(
            "- **Readiness:** today's SLJ is notably below your rolling 2-week best -- consider a LOW day."
        )
    elif readiness_today is False:
        lines.append("- **Readiness:** OK, no flag today.")
    else:
        lines.append("- **Readiness:** no SLJ reading for the selected date; no current readiness assessment.")

    volume_df = ctx.get("volume_check_df")
    if volume_df is not None and not volume_df.empty:
        recent_volume = volume_df[volume_df["date"] >= cutoff]
        if recent_volume.empty:
            lines.append(
                "- **Sprint volume:** no speed sessions logged in the last 2 weeks."
            )
        else:
            breaches = recent_volume[~recent_volume["in_range"]]
            if not breaches.empty:
                lines.append(
                    f"- **Sprint volume:** {len(breaches)} session(s) in the last 2 weeks outside "
                    f"the {config.SPRINT_VOLUME_RANGE_M[0]}-{config.SPRINT_VOLUME_RANGE_M[1]}m guideline:"
                )
                for _, row in breaches.iterrows():
                    lines.append(
                        f"  - {row['date'].date()} ({row['session_type']}): {row['total_distance_m']:.0f}m"
                    )
            else:
                lines.append(
                    "- **Sprint volume:** all logged speed sessions in the last 2 weeks within guideline."
                )
    else:
        lines.append("- **Sprint volume:** no speed sessions logged yet.")

    surf_df = ctx.get("surface_repeats_df")
    if surf_df is not None and not surf_df.empty:
        lines.append(
            f"- **Surface rotation:** {len(surf_df)} consecutive same-surface sprint session(s) flagged."
        )
    else:
        lines.append("- **Surface rotation:** no repeats flagged.")

    adherence_df = ctx.get("adherence_df")
    complete_weeks = (
        adherence_df[adherence_df["week_complete"]]
        if adherence_df is not None and not adherence_df.empty
        else None
    )
    if complete_weeks is not None and not complete_weeks.empty:
        last_week = complete_weeks.iloc[-1]
        if last_week["missing_categories"]:
            lines.append(
                f"- **Adherence (last complete week):** missing {last_week['missing_categories']}."
            )
        else:
            lines.append(
                "- **Adherence (last complete week):** all weekly categories logged."
            )
    else:
        lines.append("- **Adherence:** no complete week logged yet.")

    fatigue_df = ctx.get("fatigue_df")
    if fatigue_df is not None and not fatigue_df.empty:
        exceeded = fatigue_df[fatigue_df["exceeded_threshold"]]
        if not exceeded.empty:
            lines.append(
                f"- **Within-session fatigue:** {len(exceeded)} comparable rep group(s) exceeded the "
                f"{config.SESSION_FATIGUE_DROPOFF:.0%} speed drop-off rule."
            )
        else:
            lines.append(
                "- **Within-session fatigue:** no sessions exceeded the drop-off rule."
            )

    sleep_df = ctx.get("sleep_df")
    if sleep_df is not None and not sleep_df.empty:
        latest = sleep_df.iloc[-1]
        if latest["date"].normalize() < pd.Timestamp(ctx.get("as_of", config.today())).normalize():
            lines.append(
                f"- **Sleep:** last logged {latest['date'].date()}; no current sleep assessment."
            )
        elif latest["debt_flag"]:
            lines.append(
                f"- **Sleep debt:** accumulated deficit over the last "
                f"{config.SLEEP_DEBT_WINDOW_DAYS} days is {latest['rolling_debt_h']:.1f}h "
                f"(threshold {config.SLEEP_DEBT_THRESHOLD_H:.1f}h)."
            )
        elif latest["single_night_flag"]:
            lines.append(
                f"- **Sleep:** last logged night was {latest['sleep_h']:.1f}h, "
                f"{config.SLEEP_GOAL_HOURS - latest['sleep_h']:.1f}h below goal."
            )
        else:
            lines.append("- **Sleep:** on track, no flags.")
    else:
        lines.append("- **Sleep:** no data logged yet.")

    stub_sessions_df = ctx.get("stub_sessions_df")
    if stub_sessions_df is not None and not stub_sessions_df.empty:
        recent_stubs = stub_sessions_df[stub_sessions_df["date"] >= cutoff]
        if not recent_stubs.empty:
            stub_list = ", ".join(recent_stubs["session_id"])
            lines.append(
                f"- **Auto-stub sessions needing follow-up (last 2 weeks):** {stub_list} "
                f"-- fill in block/duration/RPE on the sessions tab."
            )

    unknown = ctx.get("unknown_exercises", {})
    for table_name, names in unknown.items():
        if names:
            lines.append(
                f"- **Unrecognized exercise names in {table_name}:** {names} "
                f"-- add to exercises.csv/Sheet or fix a typo."
            )

    niggle = ctx.get("niggle_gate") or {}
    if niggle.get("active"):
        parts = ", ".join(f"{part} {score}" for part, score in niggle["flags"].items())
        lines.append(
            f"- **Niggle gate active this week ({parts}):** no pogos/hurdle hops/depth "
            "work, Sunday plyos light, strict stop rule Thursday."
        )

    for issue in ctx.get("data_issues", []):
        lines.append(f"- **Data check:** {issue}")

    return "\n".join(lines)


def _section_load(ctx: dict) -> str:
    lines = ["## Training load\n"]
    ms_df = ctx.get("monotony_strain_df")
    if ms_df is not None and not ms_df.empty:
        lines.append("Recent weekly monotony/strain:\n")
        lines.append(_table(ms_df.tail(6)))
    else:
        lines.append("_(no data yet)_")
    return "\n".join(lines)


def _section_strength(ctx: dict) -> str:
    lines = ["## Strength\n"]
    for entry in ctx.get("strength_sections", []):
        lines.append(f"### {entry['exercise']}")
        if entry.get("latest_e1rm") is not None:
            lines.append(f"Latest estimated 1RM: **{entry['latest_e1rm']:.1f} kg**\n")
        if entry.get("latest_xbw") is not None:
            lines.append(f"Latest xBW: **{entry['latest_xbw']:.2f}x** bodyweight\n")
        lines.append("")
    if not ctx.get("strength_sections"):
        lines.append("_(no strength sets logged yet)_")
    return "\n".join(lines)


def _section_strength_targets(ctx: dict) -> str:
    targets = ctx.get("strength_targets") or []
    if not targets:
        return "## Strength targets\n\n_(no targets configured)_"

    rows = []
    for t in targets:
        if t.get("current_kg") is None:
            status = t.get("note", "no data")
        elif t.get("on_pace") is True and t.get("projected_hit_date") is None:
            status = "target already met"
        elif t.get("projected_hit_date") is not None:
            pace = "on pace" if t["on_pace"] else "behind pace"
            status = f"{pace} -- projected {t['projected_hit_date'].date()} (n={t['n_points']})"
        else:
            status = t.get("note", "")
        rows.append(
            {
                "exercise": t["exercise"],
                "current_kg": f"{t['current_kg']:.1f}"
                if t.get("current_kg") is not None
                else "-",
                "target_kg": f"{t['target_kg']:.0f}",
                "progress_pct": f"{t['progress_pct']:.0f}%"
                if t.get("progress_pct") is not None
                else "-",
                "status": status,
            }
        )
    df = pd.DataFrame(rows)
    lines = [
        f"## Strength targets (by {config.STRENGTH_TARGET_DATE})\n",
        "_Projected dates are a rough linear-trend extrapolation, same caveat as the sprint "
        "predictions -- with only a few logged points (n) they can swing wildly and shouldn't "
        "be taken literally._\n",
        _table(df, max_rows=len(df)),
    ]
    return "\n".join(lines)


def _section_sprint(ctx: dict) -> str:
    lines = [
        "## Sprint\n",
        "### PR board\n",
        _table(ctx.get("sprint_pr_board")),
        "",
    ]

    predictions = ctx.get("predictions", [])
    if predictions:
        lines.append(
            "### Predicted max-effort performance (for fun -- wide error bars)\n"
        )
        for p in predictions:
            lines.append(
                f"**{p['exercise']} {p['distance_m']}m ({p['timing_method']})**"
            )
            trend, intensity = p.get("trend", {}), p.get("intensity", {})
            if not pd.isna(trend.get("prediction", float("nan"))):
                lines.append(
                    f"- Trend extrapolation: {trend['prediction']:.2f}s "
                    f"(R²={trend['r_squared']:.2f}, n={trend['n_points']}) -- {trend['note']}"
                )
            else:
                lines.append(
                    f"- Trend extrapolation: {trend.get('note', 'insufficient data')}"
                )
            if not pd.isna(intensity.get("prediction", float("nan"))):
                lines.append(
                    f"- Intensity-based: {intensity['prediction']:.2f}s "
                    f"(R²={intensity['r_squared']:.2f}, n={intensity['n_points']}) -- {intensity['note']}"
                )
            else:
                lines.append(
                    f"- Intensity-based: {intensity.get('note', 'insufficient data')}"
                )
            lines.append("")

    return "\n".join(lines)


def _section_bodyweight(ctx: dict) -> str:
    lines = ["## Bodyweight\n"]
    bw_df = ctx.get("bodyweight_df")
    if bw_df is not None and not bw_df.empty:
        latest = bw_df.iloc[-1]
        low, high = config.BODYWEIGHT_TARGET_RANGE_KG
        lines.append(
            f"Latest: **{latest['bodyweight_kg']:.1f} kg**, "
            f"{config.BODYWEIGHT_AVG_DAYS}-day average **{latest['avg_kg']:.1f} kg** "
            f"({'in' if latest['status'] == 'in range' else latest['status']} "
            f"target range {low:.0f}-{high:.0f} kg).\n"
        )
    else:
        lines.append("_(no data yet)_")
    return "\n".join(lines)


def _section_jumps(ctx: dict) -> str:
    lines = ["## Jumps\n", "### PR board\n", _table(ctx.get("jump_board")), ""]
    return "\n".join(lines)


def generate_report(ctx: dict) -> str:
    """Build the full markdown report string from a context dict (see main.py for its keys)."""
    header = [
        "# Training log report",
        f"_Generated {ctx['generated_at']:%Y-%m-%d %H:%M}_",
        f"Analysis as of: **{ctx.get('as_of', ctx['generated_at']):%Y-%m-%d}**",
        f"Current block: **{ctx.get('current_block') or 'unknown'}**",
        "",
    ]
    sections = [
        _section_alerts(ctx),
        _section_bodyweight(ctx),
        _section_load(ctx),
        _section_strength(ctx),
        _section_strength_targets(ctx),
        _section_jumps(ctx),
        _section_sprint(ctx),
    ]
    return "\n\n".join(header + sections)


def write_report(ctx: dict) -> Path:
    """Render and overwrite report_latest.md, returning its path. No dated
    history -- this report is a secondary CLI sanity check now that the
    dashboard is the primary consumer, so there's no reason to keep piling
    up one file per run."""
    config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    text = generate_report(ctx)
    path = config.OUTPUT_DIR / "report_latest.md"
    path.write_text(text, encoding="utf-8")
    return path
