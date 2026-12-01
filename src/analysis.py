"""
Shared analytics pipeline. Metrics are computed once; charts are built only
for the visible dashboard section. No I/O or Streamlit dependency.
"""

import pandas as pd

import block_plan
import config
import data
import metrics
import plotting
import program
import schema


def _fill_bike_session_fields(
    sessions_df: pd.DataFrame, bike_df: pd.DataFrame
) -> pd.DataFrame:
    """
    Bike sessions log duration/RPE in bike_sessions.csv rather than
    sessions.csv. Fill sessions.duration_min/session_rpe from there when
    missing, so the session-RPE training-load calc covers bike days too.
    """
    df = sessions_df.merge(
        bike_df[["session_id", "duration_min", "rpe"]].rename(
            columns={"duration_min": "bike_duration_min", "rpe": "bike_rpe"}
        ),
        on="session_id",
        how="left",
    )
    df["duration_min"] = df["duration_min"].fillna(df["bike_duration_min"])
    df["session_rpe"] = df["session_rpe"].fillna(df["bike_rpe"])
    return df.drop(columns=["bike_duration_min", "bike_rpe"])


def build_context(tables: dict, today=None, *, settings: dict | None = None) -> dict:
    """Compute an as-of snapshot without future records or duplicate-key inflation."""
    today = pd.Timestamp(today if today is not None else config.today()).normalize()
    unknown_exercises = data.validate_exercise_names(tables)
    data_issues = data.validate_enums(tables)
    tables = data.canonical_tables(tables)
    for name, columns in schema.DATE_COLUMNS.items():
        tables[name] = tables[name].loc[tables[name][columns[0]] <= today]
    for name in ("sprint_reps", "strength_sets", "bike_sessions"):
        tables[name] = tables[name].loc[tables[name]["session_id"].isin(tables["sessions"]["session_id"])]
    sessions_df = _fill_bike_session_fields(tables["sessions"], tables["bike_sessions"])
    sprint_full = data.merge_with_sessions(tables["sprint_reps"], sessions_df)
    strength_full = data.merge_with_sessions(tables["strength_sets"], sessions_df)
    bike_full = data.merge_with_sessions(tables["bike_sessions"], sessions_df)
    strength_full = metrics.add_e1rm_column(strength_full, tables["daily_log"])

    stub_sessions_df = metrics.flag_stub_sessions(sessions_df)
    niggle_gate = metrics.niggle_gate(tables["daily_log"], today)

    # Health status (sickness/injury) -- drives the recovery baseline
    # exclusion below and the red bands on shin/load/recovery charts
    injury_ranges = metrics.flagged_date_ranges(tables["daily_log"], "injury")
    sickness_ranges = metrics.flagged_date_ranges(tables["daily_log"], "sickness")

    # Shin / readiness
    shin_series = metrics.daily_shin_series(tables["daily_log"], sessions_df)
    green_streak = metrics.green_streak_weeks(shin_series)
    shin_alert = metrics.spike_eligibility(green_streak)
    shin_traffic_light = metrics.shin_traffic_light(shin_series)
    if shin_traffic_light["date"] is None or shin_traffic_light["date"] < today:
        last_date = shin_traffic_light["date"]
        shin_traffic_light = {
            **shin_traffic_light, "color": "unknown",
            "note": f"No shin score for {today.date()}. Latest: {last_date.date() if last_date is not None else 'not logged'}.",
        }
        shin_alert = {**shin_alert, "note": shin_traffic_light["note"]}

    readiness_df = metrics.readiness_flags(tables["daily_log"])
    readiness_today = readiness_df[readiness_df["date"].eq(today)]
    readiness_flagged_today = (
        bool(readiness_today["flag_low_day"].iloc[-1]) if not readiness_today.empty else None
    )

    # Bodyweight vs. goal
    bodyweight_df = metrics.bodyweight_vs_goal(tables["daily_log"])

    # Sleep
    sleep_df = metrics.sleep_flags(tables["daily_log"])

    # Recovery: RHR / HRV / Garmin sleep score, each with a 28d baseline
    # (illness/injury days excluded -- see metrics.recovery_trend) and a
    # direction-aware flag; 2+ simultaneous flags is today's combined signal.
    recovery_df = metrics.recovery_trend(tables["daily_log"])
    recovery_flag_status = metrics.recovery_flag_status(recovery_df)
    sleep_score_7d = recovery_df["sleep_score_7d_avg"].dropna()
    sleep_score_status = metrics.sleep_score_status(
        sleep_score_7d.iloc[-1] if not sleep_score_7d.empty else None
    )

    # Session execution score
    execution_score_df = metrics.execution_score_trend(sessions_df)

    # Weekly subjective review
    weekly_review_df = metrics.weekly_review_trend(tables["weekly_review"])

    # Training load
    daily_load = metrics.training_load_daily(sessions_df, through=today)
    acwr_df = metrics.acwr(daily_load)
    monotony_df = metrics.monotony_strain(daily_load)

    # Block plans, registered in chronological order: each block's real start
    # (per sessions.csv's block column) is authoritative; a not-yet-logged
    # block is chained off the end of the one before it, and config's
    # BLOCK_CALENDAR only seeds the first -- see block_plan._block_anchors.
    block_registry = program.registry(settings)

    def expected_categories(week_monday: pd.Timestamp):
        block, week, _ = block_plan.locate_plan_week(
            sessions_df, block_registry, week_monday
        )
        if block is None:
            return None
        planned = block_plan.planned_session_types(block, week)
        return {
            category
            for category, codes in config.WEEKLY_TEMPLATE_CATEGORIES.items()
            if codes & planned
        }

    # Sprint volume / rotation / adherence / fatigue
    volume_check_df = metrics.sprint_volume_check(sprint_full)
    surface_repeats_df = metrics.surface_rotation_check(sessions_df)
    adherence_df = metrics.weekly_adherence(sessions_df, expected_categories, today)
    fatigue_df = metrics.session_fatigue_dropoff(sprint_full)

    # Strength: one section per logged exercise
    strength_sections = []
    for exercise in sorted(strength_full["exercise"].dropna().unique()):
        e1rm_df = metrics.e1rm_trend(strength_full, exercise, tables["daily_log"])
        vol_df = metrics.volume_load(strength_full, exercise)
        is_main_lift = exercise in config.MAIN_LIFTS
        xbw_df = (
            metrics.xbw_trend(strength_full, exercise, tables["daily_log"])
            if is_main_lift
            else pd.DataFrame(columns=["date", "xbw"])
        )
        strength_sections.append(
            {
                "exercise": exercise,
                "e1rm_df": e1rm_df,
                "volume_df": vol_df,
                "latest_e1rm": float(e1rm_df["e1rm"].iloc[-1])
                if not e1rm_df.empty
                else None,
                "xbw_df": xbw_df,
                "latest_xbw": float(xbw_df["xbw"].iloc[-1])
                if not xbw_df.empty
                else None,
            }
        )

    # Strength targets: progress toward config.STRENGTH_TARGETS
    strength_targets = [
        metrics.strength_target_progress(strength_full, exercise, tables["daily_log"])
        for exercise in config.STRENGTH_TARGETS
    ]

    # Sprint: PR board, per-PR chart, and both predictions
    pr_board = metrics.sprint_pr_board(sprint_full)
    predictions = []
    for _, row in pr_board.iterrows():
        predictions.append(
            {
                "exercise": row["exercise"],
                "distance_m": row["distance_m"],
                "timing_method": row["timing_method"],
                "trend": metrics.predict_time_via_trend(
                    sprint_full,
                    row["exercise"],
                    row["distance_m"],
                    row["timing_method"],
                ),
                "intensity": metrics.predict_time_via_intensity(
                    sprint_full, row["exercise"], row["distance_m"], timing_method=row["timing_method"]
                ),
            }
        )

    # Sprint distance estimates: mechanical exponential accel model,
    # calibrated from the standing-30m/flying-30m KPI tests
    sprint_distance_estimates = metrics.sprint_distance_estimates(tables["kpi_tests"])

    # Jumps: PR board plus one trend chart per jump exercise logged
    jump_board = metrics.jump_pr_board(sprint_full)
    jump_sections = []
    for exercise in sorted(jump_board["exercise"]):
        trend_df = metrics.jump_trend(sprint_full, exercise)
        jump_sections.append({"exercise": exercise, "trend_df": trend_df})

    weekly_summary = metrics.weekly_summary(
        sessions_df,
        sprint_full,
        bike_full,
        strength_full,
        tables["weekly_review"],
        today,
    )

    # Block/year recaps: only non-None while inside config.RECAP_WINDOW_DAYS
    # of the *next* block/year's first logged session (see metrics.block_recap).
    block_recap = metrics.block_recap(
        sessions_df,
        sprint_full,
        bike_full,
        strength_full,
        tables["weekly_review"],
        tables["daily_log"],
        today,
        expected_categories,
    )
    year_recap = metrics.year_recap(
        sessions_df,
        sprint_full,
        bike_full,
        strength_full,
        tables["weekly_review"],
        tables["daily_log"],
        today,
        expected_categories,
    )

    e1rm_by_exercise = {s["exercise"]: s["latest_e1rm"] for s in strength_sections}
    today_plan = block_plan.resolve_todays_plan(
        sessions_df,
        block_registry,
        today,
        e1rm_by_exercise=e1rm_by_exercise,
        slot_overrides=program.slot_overrides(settings),
    )
    today_plan["shin_traffic_light"] = shin_traffic_light
    today_plan["niggle_gate"] = niggle_gate
    today_plan["readiness_flagged_today"] = readiness_flagged_today
    week_start = today - pd.Timedelta(days=today.weekday())
    today_plan["logged_this_week"] = sessions_df.loc[
        (sessions_df["date"] >= week_start) & (sessions_df["date"] <= today),
        [
            "date",
            "session_type",
            "duration_min",
            "session_rpe",
            "execution_score",
            "substituted",
            "notes",
        ],
    ].to_dict("records")

    return {
        "generated_at": pd.Timestamp.now(),
        "as_of": today,
        "tables": tables,
        "sessions_df": sessions_df,
        "sprint_full": sprint_full,
        "strength_full": strength_full,
        "daily_load": daily_load,
        "acwr_df": acwr_df,
        "shin_series": shin_series,
        "readiness_df": readiness_df,
        "e1rm_by_exercise": e1rm_by_exercise,
        "block_registry": block_registry,
        "current_block": today_plan.get("block_key") or metrics.infer_block(today),
        "today_plan": today_plan,
        "weekly_summary": weekly_summary,
        "block_recap": block_recap,
        "year_recap": year_recap,
        "unknown_exercises": unknown_exercises,
        "data_issues": data_issues,
        "niggle_gate": niggle_gate,
        "stub_sessions_df": stub_sessions_df,
        "shin_alert": shin_alert,
        "shin_traffic_light": shin_traffic_light,
        "readiness_flagged_today": readiness_flagged_today,
        "bodyweight_df": bodyweight_df,
        "sleep_df": sleep_df,
        "recovery_df": recovery_df,
        "recovery_flag_status": recovery_flag_status,
        "sleep_score_status": sleep_score_status,
        "sickness_ranges": sickness_ranges,
        "injury_ranges": injury_ranges,
        "execution_score_df": execution_score_df,
        "weekly_review_df": weekly_review_df,
        "volume_check_df": volume_check_df,
        "surface_repeats_df": surface_repeats_df,
        "adherence_df": adherence_df,
        "monotony_strain_df": monotony_df,
        "strength_sections": strength_sections,
        "strength_targets": strength_targets,
        "sprint_pr_board": pr_board,
        "predictions": predictions,
        "sprint_distance_estimates": sprint_distance_estimates,
        "fatigue_df": fatigue_df,
        "jump_board": jump_board,
        "jump_sections": jump_sections,
    }


def with_charts(ctx: dict, section: str) -> dict:
    """Return a copy containing only charts needed by the chosen view."""
    result = dict(ctx)
    if section == "Shin & load":
        result.update(
            shin_fig=plotting.plot_shin_trend(ctx["shin_series"], ctx["injury_ranges"]),
            readiness_fig=plotting.plot_readiness(ctx["readiness_df"]),
            training_load_fig=plotting.plot_training_load(ctx["daily_load"], ctx["acwr_df"], ctx["injury_ranges"]),
            execution_score_fig=plotting.plot_execution_score_trend(ctx["execution_score_df"]),
        )
    elif section == "Sprint":
        result.update(
            sprint_volume_fig=plotting.plot_weekly_sprint_volume(ctx["volume_check_df"]),
            sprint_distance_estimate_fig=plotting.plot_sprint_distance_estimate(ctx["sprint_distance_estimates"]),
            sprint_pr_figs={
                f"{row.exercise}_{row.distance_m}_{row.timing_method}": plotting.plot_sprint_pr_trend(
                    ctx["sprint_full"], row.exercise, row.distance_m, row.timing_method
                ) for row in ctx["sprint_pr_board"].itertuples()
            },
        )
    elif section == "KPI":
        tests = ctx["tables"]["kpi_tests"]
        result["kpi_figs"] = {
            test: plotting.plot_kpi_trend(tests, test) for test in sorted(tests["test"].dropna().unique())
        }
    return result
