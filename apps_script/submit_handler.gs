/**
 * Seven onFormSubmit handlers, one per form created in create_forms.gs.
 * Each one reads the raw FormResponse, derives a consistent session_id
 * (date_session-type) where applicable, and appends a clean row to the
 * matching canonical tab - the same tabs your Python pipeline already
 * reads from. Nothing downstream needs to change.
 *
 * Six of these are wired up automatically by installTriggers() in
 * create_forms.gs; the seventh (Weekly Review) is wired up by the
 * standalone addWeeklyReviewForm(), added after initial setup.
 */

// ---- Per-form handlers ------------------------------------------------

function onSessionFormSubmit(e) {
  try {
    const ss = SpreadsheetApp.getActiveSpreadsheet();
    const map = responseMap(e.response);
    const date = normalizedDate(map['Date'], ss);
    const sessionType = map['Session type'];
    const sessionId = `${date}_${sessionType}`;
    const substituted = isChecked(map['Substituted from planned session?']);
    const calfRoutine = isChecked(map['Calf/tib routine done?']);
    const external =
      isChecked(map['Group session (coach-run)?']) || GROUP_SESSION_TYPES.includes(sessionType);

    // 'external' is the last column of the sessions tab (after notes).
    const row = [
      sessionId, date, sessionType,
      map['Block'] || '', map['Surface'] || '', map['Footwear'] || '',
      map['Duration (min)'] || '',
      map['Shin score - pre'] || '', map['Shin score - post'] || '',
      map['Session RPE'] || '',
      map['execution_score'] || '',
      substituted ? 1 : 0,
      calfRoutine ? 1 : 0,
      map['Notes'] || '',
      external ? 1 : 0
    ];

    appendToCanonicalTab(ss, 'sessions', row);
    console.log(`Session logged: ${sessionId}`);
  } catch (err) {
    console.error(`onSessionFormSubmit failed: ${err}`);
  }
}

function onSprintRepFormSubmit(e) {
  try {
    const ss = SpreadsheetApp.getActiveSpreadsheet();
    const map = responseMap(e.response);
    const date = normalizedDate(map['Date'], ss);
    const sessionType = map['Session type'];
    const sessionId = `${date}_${sessionType}`;
    ensureSessionStub(ss, date, sessionType);

    const row = [
      sessionId,
      map['Rep no.'] || '',
      map['Exercise'] || '',
      map['Distance (m)'] || '',
      map['run_in_m'] || '',
      map['Start type'] || '',
      map['Time (s)'] || '',
      map['Timing method'] || '',
      map['Rest (min)'] || '',
      map['Intensity (%)'] || '',
      map['Jump distance/height (m)'] || '',
      map['Notes'] || ''
    ];

    appendToCanonicalTab(ss, 'sprint_reps', row);
    console.log(`Sprint rep logged: ${sessionId} rep ${map['Rep no.']}`);
  } catch (err) {
    console.error(`onSprintRepFormSubmit failed: ${err}`);
  }
}

function onStrengthSetFormSubmit(e) {
  try {
    const ss = SpreadsheetApp.getActiveSpreadsheet();
    const map = responseMap(e.response);
    const date = normalizedDate(map['Date'], ss);
    const sessionType = map['Session type'];
    const sessionId = `${date}_${sessionType}`;
    ensureSessionStub(ss, date, sessionType);

    const row = [
      sessionId,
      map['Exercise'] || '',
      map['Set no.'] || '',
      map['Load (kg)'] || '',
      map['Reps'] || '',
      map['RPE'] || '',
      map['Notes'] || ''
    ];

    appendToCanonicalTab(ss, 'strength_sets', row);
    console.log(`Strength set logged: ${sessionId} ${map['Exercise']} set ${map['Set no.']}`);
  } catch (err) {
    console.error(`onStrengthSetFormSubmit failed: ${err}`);
  }
}

function onBikeSessionFormSubmit(e) {
  try {
    const ss = SpreadsheetApp.getActiveSpreadsheet();
    const map = responseMap(e.response);
    const date = normalizedDate(map['Date'], ss);
    const sessionType = map['Session type'];
    const sessionId = `${date}_${sessionType}`;
    ensureSessionStub(ss, date, sessionType);

    const row = [
      sessionId,
      map['Duration (min)'] || '',
      map['Distance (km)'] || '',
      map['Avg power (W)'] || '',
      map['Avg HR'] || '',
      map['RPE'] || '',
      map['Notes'] || ''
    ];

    appendToCanonicalTab(ss, 'bike_sessions', row);
    console.log(`Bike session logged: ${sessionId}`);
  } catch (err) {
    console.error(`onBikeSessionFormSubmit failed: ${err}`);
  }
}

function onDailyLogFormSubmit(e) {
  try {
    const ss = SpreadsheetApp.getActiveSpreadsheet();
    const map = responseMap(e.response);
    const date = normalizedDate(map['Date'], ss);

    // Column order: date ... bodyweight_kg, health_status, notes, then the
    // niggle scores (calf_l ... ham_r) as the last six columns.
    const row = [
      date,
      map['Shin score'] || '',
      map['SLJ best (m)'] || '',
      map['Sleep (h)'] || '',
      map['rhr'] || '',
      map['sleep_score'] || '',
      map['hrv'] || '',
      map['Bodyweight (kg)'] || '',
      map['Health status'] || 'none',
      map['Notes'] || '',
      ...NIGGLE_SCORE_COLUMNS.map(col => map[col] || '')
    ];

    appendToCanonicalTab(ss, 'daily_log', row);
    console.log(`Daily log logged: ${date}`);
  } catch (err) {
    console.error(`onDailyLogFormSubmit failed: ${err}`);
  }
}

function onKpiTestFormSubmit(e) {
  try {
    const ss = SpreadsheetApp.getActiveSpreadsheet();
    const map = responseMap(e.response);
    const date = normalizedDate(map['Date'], ss);

    const row = [
      date,
      map['Test'] || '',
      map['Value'] || '',
      map['Timing method'] || '',
      map['Attempt no.'] || '',
      map['Notes'] || ''
    ];

    appendToCanonicalTab(ss, 'kpi_tests', row);
    console.log(`KPI test logged: ${date} ${map['Test']}`);
  } catch (err) {
    console.error(`onKpiTestFormSubmit failed: ${err}`);
  }
}

function onWeeklyReviewFormSubmit(e) {
  try {
    const ss = SpreadsheetApp.getActiveSpreadsheet();
    const map = responseMap(e.response);
    const weekStart = normalizedDate(map['Week start (Monday)'], ss);

    const row = [
      weekStart,
      map['Weekly score (1-10)'] || '',
      map['Notes'] || ''
    ];

    appendToCanonicalTab(ss, 'weekly_review', row);
    console.log(`Weekly review logged: ${weekStart}`);
  } catch (err) {
    console.error(`onWeeklyReviewFormSubmit failed: ${err}`);
  }
}

// ---- Shared helpers ---------------------------------------------------

/** Builds a { questionTitle: answer } map from a FormResponse. */
function responseMap(formResponse) {
  const map = {};
  formResponse.getItemResponses().forEach(itemResponse => {
    map[itemResponse.getItem().getTitle()] = itemResponse.getResponse();
  });
  return map;
}

/**
 * Date items normally come back as 'yyyy-MM-dd' strings already. This
 * guards against any other format Forms might hand back (and avoids a
 * re-parse that could shift the date near a timezone boundary) by only
 * falling back to Date parsing when the fast path doesn't match.
 */
function normalizedDate(raw, ss) {
  if (/^\d{4}-\d{2}-\d{2}$/.test(raw)) {
    return raw;
  }
  const parsed = new Date(raw);
  return Utilities.formatDate(parsed, ss.getSpreadsheetTimeZone(), 'yyyy-MM-dd');
}

/** Checkbox responses come back as arrays (e.g. ['Yes']), not strings. */
function isChecked(checkboxResponse) {
  return Array.isArray(checkboxResponse) && checkboxResponse.includes('Yes');
}

function appendToCanonicalTab(ss, tabName, row) {
  const sheet = ss.getSheetByName(tabName);
  if (!sheet) {
    throw new Error(`Canonical tab "${tabName}" not found - check the tab name matches exactly.`);
  }
  sheet.appendRow(row);
}

// Surface/footwear only default here where the value has been 100%
// consistent historically. Sprint-type sessions (track/grass/hill/road)
// vary too much to guess safely, so they're left blank on the stub.
const SESSION_STUB_DEFAULTS = {
  'GYM-H': { surface: 'gym', footwear: 'barefoot' },
  'GYM-C': { surface: 'gym', footwear: 'barefoot' },
  'GYM-E': { surface: 'gym', footwear: 'barefoot' },
  'BIKE-Z': { surface: 'bike', footwear: 'trainers' },
  'BIKE-P': { surface: 'bike', footwear: 'trainers' },
  'BIKE-SE': { surface: 'bike', footwear: 'trainers' }
};

/**
 * Called by the child-session handlers (strength set / sprint rep / bike
 * session) before appending their own row. The Python pipeline's
 * merge_with_sessions() left-joins on session_id and every date-based
 * chart drops unmatched rows -- so a set/rep/bike-session logged without
 * its parent Session entry silently vanishes from every report. This
 * inserts a placeholder row into 'sessions' so the child data always has
 * something to join against; block/duration/RPE (and surface/footwear for
 * anything not in SESSION_STUB_DEFAULTS) are left blank for manual
 * follow-up, flagged via the notes column. No-op if a row (real or already
 * stubbed) for this session_id exists.
 */
function ensureSessionStub(ss, date, sessionType) {
  const sessionId = `${date}_${sessionType}`;
  const sheet = ss.getSheetByName('sessions');
  if (!sheet) {
    throw new Error(`Canonical tab "sessions" not found - check the tab name matches exactly.`);
  }
  const lastRow = sheet.getLastRow();
  if (lastRow > 1) {
    const existingIds = sheet.getRange(2, 1, lastRow - 1, 1).getValues().flat();
    if (existingIds.includes(sessionId)) {
      return;
    }
  }
  const defaults = SESSION_STUB_DEFAULTS[sessionType] || { surface: '', footwear: '' };
  sheet.appendRow([
    sessionId, date, sessionType,
    '', defaults.surface, defaults.footwear,
    '', '', '', '', '',
    0,
    0,
    'AUTO-STUB - fill in duration/RPE/block',
    GROUP_SESSION_TYPES.includes(sessionType) ? 1 : 0
  ]);
  console.log(`Auto-stub session created: ${sessionId}`);
}
