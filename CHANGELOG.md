# 2027 season

- Added six phases, P1-P6, from 4 January to 19 December 2027. They take over from Block C on
  4 January and replace Block D, which is no longer registered (its file and tests remain).
- `BlockPlan.start_date` pins a block that has no logged sessions yet to a set week. Later blocks
  still chain from it, so repeating a week moves the rest of the season.
- Running is stored as reps. Tests check each week's fast metres against its cap, the 300 m session
  limit and the 25% weekly increase limit.
- The calf block is now progressive: heavy straight-knee pushes, heavy soleus raises and a circuit.
- Direct glute work (barbell hip thrust), side-stepping lunges, sled weights per phase and a shoe for
  every run. Tests and races use the SP4, fast training reps the training spikes.
- **Manual steps for the live forms and Sheet:** add blocks `P1`-`P6` to the Session form, add
  `calf_iso_push`, `soleus_raise`, `cable_hip_flexion` and `lateral_lunge` to the Strength form where
  missing, and the same names to the `exercises` tab. Add `Streakfly 2` and `training_spike` to
  Footwear in the Session form (`trainers` = Evo SL, `sprint_spike` = SP4). Do not rerun `createAllForms()`.

# Version 1 to version 2

## Status

Version 2 is available for preview and review, but live Sheets and deployed
Apps Script have not been tested with these changes. The expanded Python suite
passes (35 tests), as do lint and the mocked Google Forms handler test. All 13
dashboard views rendered with synthetic data, saving and reading a local session
worked through the UI, and a synthetic Markdown report was generated.

This document describes the proposed changes, not a released version.

## At a glance

| Area | Version 1 | Version 2 |
| --- | --- | --- |
| Dashboard | Ten tabs, all rendered on each run | Sidebar navigation; only the selected view and its charts render |
| First use | Needed the configured Sheet or existing CSV caches | Starts with an empty local journal; synthetic demo available |
| Logging | Primarily Google Forms and Sheets | Existing workflow plus local session, workout, daily and weekly entry forms |
| Planning | Current week and selectable sessions | Date browsing, local week repeats/day swaps, Markdown and calendar exports |
| Data refresh | Dashboard Sheet cache of 24 hours | Five-minute cache, explicit refresh, visible fallback/source information |
| Data quality | Enum, exercise-name and duplicate rep/set warnings | Shared schemas, numeric/date checks, parent checks and analysis deduplication |
| Adding blocks | Python data modules and edits to orchestration | Existing Python blocks plus automatically discovered JSON blocks |
| Backups | Sheet source and disposable CSV caches | Local journal backup/restore and override management |
| Reports | Live or cached Sheet report | Local/demo modes, selectable as-of date and output path |

## Dashboard and everyday use

### A clearer starting point

The new **Home** page combines the active block/week, weekly session count,
sprint distance, week-at-a-glance schedule and selected session prescription.
It calls attention to missing daily check-ins, recent sessions without
duration/RPE, and data-quality issues.

Navigation now separates **Home**, **Planner**, **Journal**, the existing
analysis views, and **Data & tools**. Charts use the available width rather than
a fixed 800-pixel width where updated. Exercise selectors have distinct widget
keys. The existing analysis content and A-D training prescriptions are retained;
this is an interface/workflow restructuring, not a complete visual redesign.

### Four data modes

- **Local journal:** an empty, network-independent journal on this machine.
- **Google Sheets + local:** published Sheet data with local overrides.
- **Offline Sheet cache + local:** previously downloaded CSVs with local overrides.
- **Demo:** synthetic, read-only example data, isolated from the real journal.

The default is now **Local journal**. To see the existing training history,
select **Google Sheets + local**, not the empty local-only mode.

### A journal inside the app

The Journal can record parent sessions, multiple strength sets or sprint/jump
attempts, bike details, daily check-ins, weekly reviews and KPI attempts.
History can be searched and filtered by session type, with individual workout
details available below it. Session history can be downloaded as CSV.

Local entries persist in `data/journal.sqlite3`. Saving a duplicate key requires
explicit replacement. Related writes use SQLite transactions.

**Important:** this is not Google Sheets synchronization. A local record
replaces the matching Sheet record only in the app's combined view. The Sheet
is untouched. Deleting the local override reveals the underlying Sheet row.
The existing one-session-per-date-and-type identity convention remains.

## Planning and extension

The Planner can browse past and future dates. Historical previews use records
through the selected date; future previews use the current estimates. The
existing percentage-of-estimated-1RM prescriptions still resolve dynamically.

Schedule adjustments are now available through the UI:

- Repeat a disrupted plan week, with an explanation.
- Swap two days within the selected week, including a session and a rest day.
- Remove local repeats or clear local day swaps.

These settings persist locally and affect plan displays and exports, not the
dates of logged workouts.

Download one, two, four or eight weeks as Markdown or an all-day `.ics` file.
Calendar exports have stable event identifiers and escaped/folded text, but
remain snapshots: there is no calendar subscription or automatic calendar sync.

New blocks can be appended as JSON files in `plans/`, without modifying the
dashboard or analytics orchestrator. Files are loaded alphabetically after the
built-in A-D blocks. They support weekly layouts, session items, percentage
lifts, deload/test weeks and fallback sessions. See
[`docs/example-block.json`](docs/example-block.json); this example is not enabled
unless copied into the plans directory.

## Performance and structure

The main performance change is doing less work per interaction:

- Only the selected dashboard view renders.
- Plotly charts are constructed only for the selected chart-bearing view.
- Estimated-1RM values are computed once in the shared pipeline and reused.
- Sheet tables can load concurrently, with at most four workers.
- Metrics are cached, with custom plan file changes included in the cache key.

No before/after performance benchmark has been recorded, so there is no
claimed speedup percentage.

The responsibilities are now separated:

| Module | Responsibility |
| --- | --- |
| `src/schema.py` | Canonical table columns, keys, numeric constraints and enums |
| `src/data.py` | CSV loading, cleanup, validation and analysis deduplication |
| `src/journal.py` | Transactional local storage, overlays, settings and backups |
| `src/program.py` | Built-in/custom block registration and validation |
| `src/block_plan.py` | Existing plan resolution and percentage-load engine |
| `src/planner.py` | Date schedules, Markdown and calendar exports |
| `src/analysis.py` | Shared as-of analysis context and view-specific charts |
| `src/main.py` | Report command-line interface |
| `src/ui/` | Home, planning, logging, tools and analytics renderers |
| `src/dashboard.py` | Streamlit entry point and navigation |

## Data reliability and metric corrections

Live CSVs are parsed and checked before replacing a cache file. Writes use a
temporary file and atomic replacement, reducing the risk of a partial cache.
An invalid/network-failed response falls back to the prior cache when available;
the source and warning are exposed in the UI.

Malformed dates, non-numeric fields, out-of-range values, missing identity
fields, duplicate keys and child records without parent sessions are reported.
Invalid numeric values are excluded from calculations rather than treated as
real measurements. Source rows are not rewritten.

Analysis resolves natural-key duplicates to a single record, preferring a
completed parent over an auto-stub and otherwise retaining the last matching
record. This avoids multiplying sets/reps in joins.

Other changes:

- An as-of date excludes future records from analysis.
- Readiness requires a reading on the selected day; an old reading is not shown
  as today's green signal. Missing current shin data is marked unknown.
- Daily load can extend through the as-of date with zero logged load on days
  without sessions. Missing duration/RPE still understates load and is flagged.
- Weekly adherence includes wholly unlogged intervening weeks, and Sunday
  remains an in-progress week until it has ended.
- Fatigue comparisons separate exercise, distance, timing method and available
  start/run-in fields rather than mixing unlike reps in a session.
- Intensity-based sprint predictions no longer mix timing methods.
- A modeled 60 m value made by combining separate standing/flying tests is
  labeled as combined calibration, not a measured continuous 60 m run.
- The default analysis day follows `Europe/Oslo`, configurable through
  `TRENING_TIMEZONE`.

## Google Forms and quality-of-life automation

The updated Apps Script handler fills an existing auto-stub when the parent
session arrives instead of appending a duplicate parent. It rejects a duplicate
completed parent, locks parent/child submission operations, and rethrows handler
errors so failed executions remain visible.

Newly created forms include resting heart rate, HRV and sleep score questions;
the strength exercise list also includes `btn_push_press`.

**Deployment is manual:** replace the code in the existing Apps Script project.
Edit existing forms to add the new questions/choice; do not rerun
`createAllForms()` on an existing setup because it creates duplicate forms and
triggers. Existing duplicate Sheet rows are not automatically repaired.

The report CLI now supports `--local`, `--offline`, `--demo`, `--date` and
`--output`. It can be called from a scheduler, but no scheduled job, reminder
service, cloud automation or external synchronization has been installed.

## Storage, compatibility and limitations

- Python 3.11+ is required; the Streamlit minimum is raised to 1.67.
- Existing training plan data and the Google Forms/Sheets route remain.
- `data/*.csv` are disposable Sheet snapshots; the SQLite journal is not.
- Local JSON backups include local records and schedule settings, not Sheet
  data. Restore merges records and replaces matching local keys.
- Configurable paths: `TRENING_DATA_DIR`, `TRENING_OUTPUT_DIR` and
  `TRENING_PLAN_DIR`.
- The app has no authentication or per-user journals. Anyone who can access its
  server can access the local data. Use it locally or behind authentication.
- Local files and backups may contain sensitive training/health information.
  Keep them out of Git and store backups privately.
- The existing devcontainer auto-start still disables CORS/XSRF protections.
  Changing that hook was denied in the session. Use the normal local launch
  below instead of relying on that auto-start configuration.
- Live integration remains unverified. Python and mock JavaScript tests are
  supplied, but no CI workflow was added.

## Run and preview locally

You can preview the branch before merging it. From the repository root on
`version-2`:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run src/dashboard.py --server.address localhost
```

Open **http://localhost:8501**, then select **Demo** in the sidebar for a populated
preview without touching your Sheet or journal. Select **Local journal** to try
logging, or **Google Sheets + local** to load the existing training history.
Use **Data & tools** to back up local entries.

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1` instead of
`source .venv/bin/activate`. Stop the server with Ctrl+C.

If using a Codespace rather than your own computer, open its forwarded port
8501 preview; `localhost` on your computer does not refer to the Codespace.
Keep that forwarded port private.

## Recommended push and merge approach

For this personal project, keep everything on **one branch and one pull
request**. There is no need for a branch stack, migration framework, release
pipeline or deployment ceremony.

1. Preview Demo and the local logging flow. To repeat the regression and lint
   checks locally:

   ```bash
   python -m pip install -r requirements-dev.txt
   python -m pytest
   ruff check src tests
   node tests/test_forms.cjs
   ```

2. Keep the existing Sheet as the source of truth initially. Back up any local
   journal, and test the live read path separately. Apps Script deployment can
   follow later; it does not need to be coupled to merging the dashboard.

3. Verify that `origin` is `AbelianNoetherian/trening`, the head is `version-2`,
   and the base/default is still `master`. Commit the reviewed code and
   documentation with normal Git hooks enabled. Push only the head branch:

   ```bash
   git push -u origin version-2:version-2
   ```

4. Open one draft pull request from `version-2` into `master`. Once the checks
   and personal preview are satisfactory, mark it ready and **squash merge**.
   One v2 commit on `master` is simple to understand and easy to revert.

5. Pull the merged `master` onto the computer where you run the app, update
   dependencies, and use the same local launch command above. Keep the data
   directory on persistent local storage.

No database migration of the existing Sheet is required. Do not delete the
Sheet or its Forms as part of this rollout. A rollback of the code does not
convert local-only v2 records into Sheet entries, so retain/export those records
before returning to v1.
