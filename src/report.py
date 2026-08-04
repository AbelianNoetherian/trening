"""
Assemble the markdown training report from precomputed context.

report.py takes a single `ctx` dict (built by main.py from data.py/metrics.py
outputs) and renders it into one markdown file with embedded chart images.
Kept as plain string-building -- no templating engine, easy to tweak section
by section.
"""

from pathlib import Path

import pandas as pd

import config


def _img(fig_path) -> str:
    """Markdown image link, relative to the report file (both live under output/)."""
    if not fig_path:
        return "_(not enough data yet)_"
    return f"![]({'figures/' + Path(fig_path).name})"


def _table(df: pd.DataFrame, max_rows: int = 15) -> str:
    if df is None or df.empty:
        return "_(no data)_"
    return df.head(max_rows).to_markdown(index=False)


def _section_alerts(ctx: dict) -> str:
    lines = ["## Alerts & rule checks\n"]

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
        lines.append("- **Readiness:** no daily_log SLJ data yet.")

    volume_df = ctx.get("volume_check_df")
    if volume_df is not None and not volume_df.empty:
        breaches = volume_df[~volume_df["in_range"]]
        if not breaches.empty:
            lines.append(
                f"- **Sprint volume:** {len(breaches)} session(s) outside the "
                f"{config.SPRINT_VOLUME_RANGE_M[0]}-{config.SPRINT_VOLUME_RANGE_M[1]}m guideline:"
            )
            for _, row in breaches.iterrows():
                lines.append(
                    f"  - {row['date'].date()} ({row['session_type']}): {row['total_distance_m']:.0f}m"
                )
        else:
            lines.append(
                "- **Sprint volume:** all logged speed sessions within guideline."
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
                f"- **Within-session fatigue:** {len(exceeded)} session(s) exceeded the "
                f"{config.SESSION_FATIGUE_DROPOFF:.0%} speed drop-off rule."
            )
        else:
            lines.append(
                "- **Within-session fatigue:** no sessions exceeded the drop-off rule."
            )

    sleep_df = ctx.get("sleep_df")
    if sleep_df is not None and not sleep_df.empty:
        latest = sleep_df.iloc[-1]
        if latest["debt_flag"]:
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
        stub_list = ", ".join(stub_sessions_df["session_id"])
        lines.append(
            f"- **Auto-stub sessions needing follow-up:** {stub_list} "
            f"-- fill in block/duration/RPE on the sessions tab."
        )

    unknown = ctx.get("unknown_exercises", {})
    for table_name, names in unknown.items():
        if names:
            lines.append(
                f"- **Unrecognized exercise names in {table_name}:** {names} "
                f"-- add to exercises.csv/Sheet or fix a typo."
            )

    return "\n".join(lines)


def _section_load(ctx: dict) -> str:
    lines = ["## Training load\n", _img(ctx.get("training_load_fig")), ""]
    ms_df = ctx.get("monotony_strain_df")
    if ms_df is not None and not ms_df.empty:
        lines.append("Recent weekly monotony/strain:\n")
        lines.append(_table(ms_df.tail(6)))
    return "\n".join(lines)


def _section_strength(ctx: dict) -> str:
    lines = ["## Strength\n"]
    for entry in ctx.get("strength_sections", []):
        lines.append(f"### {entry['exercise']}")
        if entry.get("latest_e1rm") is not None:
            lines.append(f"Latest estimated 1RM: **{entry['latest_e1rm']:.1f} kg**\n")
        lines.append(_img(entry.get("e1rm_fig")))
        lines.append("")
        if entry.get("latest_xbw") is not None:
            lines.append(f"Latest xBW: **{entry['latest_xbw']:.2f}x** bodyweight\n")
            lines.append(_img(entry.get("xbw_fig")))
            lines.append("")
        lines.append(_img(entry.get("volume_fig")))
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
        _img(ctx.get("sprint_volume_fig")),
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

    for fig in ctx.get("sprint_pr_figs", {}).values():
        lines.append(_img(fig))
        lines.append("")
    return "\n".join(lines)


def _section_kpi(ctx: dict) -> str:
    figs = ctx.get("kpi_figs", {})
    if not figs:
        return "## KPI tests\n\n_(no KPI test results logged yet)_"
    lines = ["## KPI tests\n"]
    for test, fig in figs.items():
        lines.append(f"### {test}")
        lines.append(_img(fig))
        lines.append("")
    return "\n".join(lines)


def _section_shin_readiness(ctx: dict) -> str:
    lines = [
        "## Shin & readiness\n",
        _img(ctx.get("shin_fig")),
        "",
        _img(ctx.get("readiness_fig")),
    ]
    return "\n".join(lines)


def _section_bodyweight(ctx: dict) -> str:
    lines = ["## Bodyweight\n"]
    bw_df = ctx.get("bodyweight_df")
    if bw_df is not None and not bw_df.empty:
        latest = bw_df.iloc[-1]
        status = "ahead of" if latest["ahead_of_target"] else "behind"
        lines.append(
            f"Latest: **{latest['bodyweight_kg']:.1f} kg** vs target "
            f"**{latest['target_kg']:.1f} kg** ({status} target, "
            f"{config.BODYWEIGHT_TARGET_KG_PER_WEEK * 1000:.0f} g/week pace).\n"
        )
    lines.append(_img(ctx.get("bodyweight_fig")))
    return "\n".join(lines)


def _section_sleep(ctx: dict) -> str:
    lines = ["## Sleep\n", _img(ctx.get("sleep_fig"))]
    return "\n".join(lines)


def _section_recovery(ctx: dict) -> str:
    lines = ["## Recovery (RHR / HRV / sleep score)\n", _img(ctx.get("recovery_fig"))]
    return "\n".join(lines)


def _section_execution(ctx: dict) -> str:
    lines = ["## Session execution\n", _img(ctx.get("execution_score_fig"))]
    return "\n".join(lines)


def _section_weekly_review(ctx: dict) -> str:
    lines = ["## Weekly review\n", _img(ctx.get("weekly_review_fig"))]
    return "\n".join(lines)


def _section_jumps(ctx: dict) -> str:
    lines = ["## Jumps\n", "### PR board\n", _table(ctx.get("jump_board")), ""]
    for entry in ctx.get("jump_sections", []):
        lines.append(f"### {entry['exercise']}")
        lines.append(_img(entry.get("fig")))
        lines.append("")
    return "\n".join(lines)


def generate_report(ctx: dict) -> str:
    """Build the full markdown report string from a context dict (see main.py for its keys)."""
    header = [
        "# Training log report",
        f"_Generated {ctx['generated_at']:%Y-%m-%d %H:%M}_",
        f"Current block (approx., from calendar): **{ctx.get('current_block') or 'unknown'}**",
        "",
    ]
    sections = [
        _section_alerts(ctx),
        _section_shin_readiness(ctx),
        _section_bodyweight(ctx),
        _section_sleep(ctx),
        _section_recovery(ctx),
        _section_execution(ctx),
        _section_weekly_review(ctx),
        _section_load(ctx),
        _section_strength(ctx),
        _section_strength_targets(ctx),
        _section_jumps(ctx),
        _section_sprint(ctx),
        _section_kpi(ctx),
    ]
    return "\n\n".join(header + sections)


def write_report(ctx: dict) -> Path:
    """Render and save the report, returning the saved path. Also updates report_latest.md."""
    config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    text = generate_report(ctx)
    dated_path = config.OUTPUT_DIR / f"report_{ctx['generated_at']:%Y-%m-%d}.md"
    dated_path.write_text(text, encoding="utf-8")
    (config.OUTPUT_DIR / "report_latest.md").write_text(text, encoding="utf-8")
    return dated_path
