"""
CLI entry point: load the training log, compute all metrics, generate all
charts, and write the markdown report.

Usage:
    python main.py              # fetch fresh data from the Google Sheet
    python main.py --offline    # use the local CSV cache only, no network
"""

import argparse

import pandas as pd

import block_a_data
import block_b_data
import block_c_data
import block_d_data
import block_plan
import config
import data
import metrics
import plotting
import report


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


def build_context(tables: dict) -> dict:
    """Run every metric/plot and assemble the dict report.py renders."""
    sessions_df = _fill_bike_session_fields(tables["sessions"], tables["bike_sessions"])
    sprint_full = data.merge_with_sessions(tables["sprint_reps"], sessions_df)
    strength_full = data.merge_with_sessions(tables["strength_sets"], sessions_df)
    bike_full = data.merge_with_sessions(tables["bike_sessions"], sessions_df)

    unknown_exercises = data.validate_exercise_names(tables)
    data_issues = data.validate_enums(tables)
    stub_sessions_df = metrics.flag_stub_sessions(sessions_df)
    niggle_gate = metrics.niggle_gate(tables["daily_log"])

    # Health status (sickness/injury) -- drives the recovery baseline
    # exclusion below and the red bands on shin/load/recovery charts
    injury_ranges = metrics.flagged_date_ranges(tables["daily_log"], "injury")
    sickness_ranges = metrics.flagged_date_ranges(tables["daily_log"], "sickness")

    # Shin / readiness
    shin_series = metrics.daily_shin_series(tables["daily_log"], sessions_df)
    green_streak = metrics.green_streak_weeks(shin_series)
    shin_alert = metrics.spike_eligibility(green_streak)
    shin_traffic_light = metrics.shin_traffic_light(shin_series)
    shin_fig = plotting.plot_shin_trend(shin_series, injury_ranges)

    readiness_df = metrics.readiness_flags(tables["daily_log"])
    readiness_fig = plotting.plot_readiness(readiness_df)
    readiness_flagged_today = (
        bool(readiness_df["flag_low_day"].iloc[-1]) if not readiness_df.empty else None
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
    execution_score_fig = plotting.plot_execution_score_trend(execution_score_df)

    # Weekly subjective review
    weekly_review_df = metrics.weekly_review_trend(tables["weekly_review"])

    # Training load
    daily_load = metrics.training_load_daily(sessions_df)
    acwr_df = metrics.acwr(daily_load)
    monotony_df = metrics.monotony_strain(daily_load)
    training_load_fig = plotting.plot_training_load(daily_load, acwr_df, injury_ranges)

    # Block plans, registered in chronological order: each block's real start
    # (per sessions.csv's block column) is authoritative; a not-yet-logged
    # block is chained off the end of the one before it, and config's
    # BLOCK_CALENDAR only seeds the first -- see block_plan._block_anchors.
    def _fallback_start(key: str):
        return next((start for name, start, _ in config.BLOCK_CALENDAR if name == key), None)

    block_registry = {
        block.key: (block, _fallback_start(block.key), config.BLOCK_WEEK_REPEATS.get(block.key))
        for block in (
            block_a_data.BLOCK_A,
            block_b_data.BLOCK_B,
            block_c_data.BLOCK_C,
            block_d_data.BLOCK_D,
        )
    }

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
    sprint_volume_fig = plotting.plot_weekly_sprint_volume(volume_check_df)
    surface_repeats_df = metrics.surface_rotation_check(sessions_df)
    adherence_df = metrics.weekly_adherence(sessions_df, expected_categories)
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
    sprint_pr_figs = {}
    predictions = []
    for _, row in pr_board.iterrows():
        key = f"{row['exercise']}_{row['distance_m']}_{row['timing_method']}"
        sprint_pr_figs[key] = plotting.plot_sprint_pr_trend(
            sprint_full, row["exercise"], row["distance_m"], row["timing_method"]
        )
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
                    sprint_full, row["exercise"], row["distance_m"]
                ),
            }
        )

    # Sprint distance estimates: mechanical exponential accel model,
    # calibrated from the standing-30m/flying-30m KPI tests
    sprint_distance_estimates = metrics.sprint_distance_estimates(tables["kpi_tests"])
    sprint_distance_estimate_fig = plotting.plot_sprint_distance_estimate(
        sprint_distance_estimates
    )

    # KPI tests: one chart per test type
    kpi_figs = {
        test: plotting.plot_kpi_trend(tables["kpi_tests"], test)
        for test in sorted(tables["kpi_tests"]["test"].dropna().unique())
    }

    # Jumps: PR board plus one trend chart per jump exercise logged
    jump_board = metrics.jump_pr_board(sprint_full)
    jump_sections = []
    for exercise in sorted(jump_board["exercise"]):
        trend_df = metrics.jump_trend(sprint_full, exercise)
        jump_sections.append({"exercise": exercise, "trend_df": trend_df})

    today = pd.Timestamp.now().normalize()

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
        slot_overrides=config.SLOT_OVERRIDES,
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
        "shin_fig": shin_fig,
        "readiness_fig": readiness_fig,
        "readiness_flagged_today": readiness_flagged_today,
        "bodyweight_df": bodyweight_df,
        "sleep_df": sleep_df,
        "recovery_df": recovery_df,
        "recovery_flag_status": recovery_flag_status,
        "sleep_score_status": sleep_score_status,
        "sickness_ranges": sickness_ranges,
        "injury_ranges": injury_ranges,
        "execution_score_df": execution_score_df,
        "execution_score_fig": execution_score_fig,
        "weekly_review_df": weekly_review_df,
        "volume_check_df": volume_check_df,
        "sprint_volume_fig": sprint_volume_fig,
        "surface_repeats_df": surface_repeats_df,
        "adherence_df": adherence_df,
        "training_load_fig": training_load_fig,
        "monotony_strain_df": monotony_df,
        "strength_sections": strength_sections,
        "strength_targets": strength_targets,
        "sprint_pr_board": pr_board,
        "sprint_pr_figs": sprint_pr_figs,
        "predictions": predictions,
        "sprint_distance_estimates": sprint_distance_estimates,
        "sprint_distance_estimate_fig": sprint_distance_estimate_fig,
        "kpi_figs": kpi_figs,
        "fatigue_df": fatigue_df,
        "jump_board": jump_board,
        "jump_sections": jump_sections,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Analyze the sprint training log and generate a report."
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Use local CSV cache only, skip the Sheet fetch.",
    )
    args = parser.parse_args()

    print("Loading tables..." + (" (offline)" if args.offline else ""))
    tables = data.load_all(offline=args.offline)
    for name, df in tables.items():
        print(f"  {name}: {len(df)} rows")

    ctx = build_context(tables)

    for table_name, names in ctx["unknown_exercises"].items():
        if names:
            print(f"WARNING: unrecognized exercise names in {table_name}: {names}")
    for issue in ctx["data_issues"]:
        print(f"WARNING: {issue}")

    report_path = report.write_report(ctx)
    print(f"\nShin/spike status: {ctx['shin_alert']['note']}")
    print(f"Report written to: {report_path}")


if __name__ == "__main__":
    main()
