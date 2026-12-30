# Training log v2

A personal sprint-training planner, journal and analysis dashboard. The existing Google Forms/Sheets workflow remains available; v2 also supports a local journal and a synthetic demo without a network connection.

See the [v1-to-v2 changelog](CHANGELOG.md) for the changes, current completion
status, local preview instructions and recommended merge approach.

## Start

Requires Python 3.11+.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run src/dashboard.py
```

Choose **Local journal** to start empty, **Demo** for synthetic data, **Google Sheets + local** to fetch the configured published CSVs, or **Offline Sheet cache + local** to work from previously downloaded CSVs. Local is the default. The five-minute Sheet cache can be refreshed from the sidebar; an individual failed or invalid response falls back to its last valid local CSV and is clearly marked under **Data & tools**. First-time Sheet use needs network access and valid published tabs. Override the URLs in `src/config.py` for your own spreadsheet.

The app does not provide authentication. Run it on a trusted machine/network; anyone with access to the Streamlit server can read and modify its local journal. Do not expose it publicly without an authenticated proxy. Local files contain training and health information: protect the host and backups accordingly.

The existing devcontainer auto-start command disables Streamlit CORS and XSRF protections. Do not use that auto-start configuration on an untrusted network; use the normal launch command above with protections enabled instead.

## Everyday workflow

- **Home** shows the scheduled session, check-in reminders and logged sessions. **Planner** previews arbitrary dates, repeats a disrupted week, swaps days, and downloads a Markdown plan or all-day `.ics` calendar snapshot. Future dates use current estimated loads; historical previews use data available by the selected date. Imported calendar files are not live subscriptions.
- **Journal** records sessions, multiple sets/reps, bike details, daily check-ins, KPI tests and weekly reviews. Enter a parent session first; a session ID is `YYYY-MM-DD_SESSION-TYPE`. The existing Forms workflow has the same limitation of one parent per date and type. Editing an existing record requires explicit replacement. Browse and search history, and inspect details.
- **Data & tools** shows source freshness, invalid fields, duplicate keys and missing parents. It exports a report or local backup, restores backups, and removes local overrides. Local entries overlay matching Sheet records only inside this app; they **do not sync back** to Google Sheets. Removing an override reveals the Sheet row. Removing a local parent also removes its local child records.
- Keep backups: download the local journal JSON from **Data & tools**. It contains local entries and schedule adjustments, **not** Sheet data. Sheet CSV caches under `data/` are disposable snapshots; the SQLite journal is persistent. Store backups privately. Restore merges with the journal and replaces matching local keys.

Set `TRENING_DATA_DIR`, `TRENING_OUTPUT_DIR`, `TRENING_PLAN_DIR`, or `TRENING_TIMEZONE` to change storage, custom plans, or the athlete's timezone (default `Europe/Oslo`). Persistent directories must be writable and backed up when deploying. Demo is read-only and never uses your journal.

## Report and automation

```bash
python src/main.py --local
python src/main.py --offline
python src/main.py --demo --date 2026-11-30 --output output/example.md
```

Without a source flag the CLI fetches Sheets; `--offline` uses cached CSVs. Both include local overlays. `--local` uses only the journal; `--demo` uses only synthetic data. Reports default to `output/report_latest.md` and are overwritten, so a scheduler can run the appropriate command regularly. Schedule adjustments are local to the same data directory. Each analysis uses the athlete-local date unless `--date` is supplied.

## Extending the plan

Blocks A-C are in `src/block_*_data.py` with shared builders in `src/plan_common.py`. The 2027 season (phases P1-P6, from 4 January) is in `src/season_2027_data.py` (running, stored as data and checked against weekly caps) and `src/season_2027_support.py` (strength, calves, jumps); it replaces Block D. To append a block without Python, add a JSON file to `plans/` (or `TRENING_PLAN_DIR`). Files are loaded alphabetically **after** the built-in blocks and chained from the preceding block; dates move with repeats and logged block anchors. Keys must be unique. JSON is validated at startup and cannot execute code. A minimal example is in [`docs/example-block.json`](docs/example-block.json). Every week needs a layout-compatible session, a list of known session types from `src/config.py`, and labeled item pairs. A detail is text, a list of details, or an object with `exercise`, fractional `pct`, `sets_reps`, and optional `rpe`/`note`. Use `deload_weeks`, `test_weeks`, `layout_from_week`, `external` and `fallback` as needed.

`src/program.py` handles registration and validation, `src/block_plan.py` resolves plans and live estimated loads, `src/planner.py` builds exports, `src/schema.py` defines table contracts, `src/data.py` loads and validates, `src/journal.py` stores local entries transactionally, and `src/analysis.py` supplies the CLI and dashboard. UI views are isolated in `src/ui/`. Analyses use a single as-of date, deduplicate natural keys (completed session over an auto-stub), exclude malformed numeric fields, and flag orphaned rows. Sprint comparisons are separated by timing method and comparable rep group. Missing duration/RPE can understate session load; missing readiness is not a green signal. Metrics and predictions are descriptive estimates, not medical advice.

## Google Forms integration

`apps_script/create_forms.gs` creates forms; `apps_script/submit_handler.gs` routes responses to the canonical tabs. Replace the code in the existing Apps Script project to deploy updates. Do **not** rerun `createAllForms()` on an existing setup: that creates duplicate forms and triggers. Existing forms must be edited manually to add `rhr`, `hrv`, `sleep_score`, or the `btn_push_press` exercise; the creation script applies these to new forms only. The handler now replaces a placeholder when its parent is submitted, rejects a duplicate completed parent, serializes parent/child writes, and surfaces failures in Apps Script executions. Existing duplicate rows must be resolved manually in the Sheet.

## Development

```bash
pip install -r requirements-dev.txt
python -m pytest
ruff check src tests
node tests/test_forms.cjs
```

Tests and demo data do not access the live Sheet. The app also includes a historical plan snapshot in `tests/snapshots/` to protect existing prescriptions. The SQL schema is an older standalone design, not the live journal's storage format.
