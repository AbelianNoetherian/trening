"""CLI report entry point; run `python src/main.py --help`."""

import argparse
from pathlib import Path

import config
import data
import journal
import report
from analysis import build_context


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze the training log and generate an offline Markdown report.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true", help="Use cached Sheet CSVs without network access.")
    mode.add_argument("--local", action="store_true", help="Use only the persistent local journal.")
    mode.add_argument("--demo", action="store_true", help="Use synthetic example data; no network or journal access.")
    parser.add_argument("--date", help="As-of date (YYYY-MM-DD); defaults to the athlete's local date.")
    parser.add_argument("--output", type=Path, help="Output Markdown path.")
    args = parser.parse_args()
    settings = {}
    if args.demo:
        from demo import demo_tables
        tables = demo_tables()
    else:
        tables = data.empty_tables() if args.local else data.load_all(offline=args.offline)
        tables = journal.overlay(tables, journal.read_tables())
        settings = journal.read_settings()
    ctx = build_context(tables, args.date, settings=settings)
    for issue in ctx["data_issues"]:
        print(f"WARNING: {issue}")
    path = args.output or config.OUTPUT_DIR / "report_latest.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(report.generate_report(ctx), encoding="utf-8")
    print(f"Report written to: {path}")


if __name__ == "__main__":
    main()
