/**
 * One-time setup: creates six linked Google Forms for sprint training
 * logging and wires each one's submissions into this spreadsheet's
 * existing canonical tabs (sessions, sprint_reps, strength_sets,
 * bike_sessions, daily_log, kpi_tests) via onFormSubmit triggers defined
 * in submit_handler.gs.
 *
 * SETUP:
 *   1. Open the training spreadsheet -> Extensions > Apps Script.
 *   2. Create a file named create_forms.gs, paste this in.
 *   3. Create a second file named submit_handler.gs, paste that in.
 *   4. Select createAllForms in the function dropdown, click Run.
 *      Authorize the requested scopes (Forms, Sheets, Triggers).
 *   5. View > Executions (or the Logger output) for each form's edit
 *      and fill-in links.
 *   6. Bookmark the "fill" links to your phone home screen.
 *
 * Re-running createAllForms() creates a second set of forms/triggers -
 * only run it once. If you need to change a form afterwards, edit it
 * directly in the Forms UI; this script is just the initial scaffold.
 */

// ---- Reference lists (mirrors exercises.csv) -----------------------------

const SESSION_TYPES = [
  'TEMPO', 'BIKE-Z', 'BIKE-P', 'BIKE-SE',
  'GYM-H', 'GYM-C', 'GYM-E', 'GYM-U',
  'ACC-1', 'ACC-H', 'ACC-S', 'ACC-T',
  'MV-1', 'MV-W', 'MV-2', 'SPR-60', 'GRP-SS',
  'SE-1', 'SE-2', 'SPE-1', 'SPE-2',
  'TEST', 'OTHER'
];

// Coach-run group session types: logged with sessions.external = 1 automatically.
const GROUP_SESSION_TYPES = ['GRP-SS'];

const BLOCKS = ['INTRO', 'A', 'B', 'C', 'D', 'E', 'A2', 'B2', 'C2',
  'P1', 'P2', 'P3', 'P4', 'P5', 'P6', 'OTHER'];
const HEALTH_STATUS_VALUES = ['none', 'sickness', 'injury'];
const SURFACES = ['track', 'grass', 'hill', 'indoor', 'gym', 'bike', 'road', 'asphalt', 'other'];
const FOOTWEAR = ['trainers', 'Streakfly 2', 'dragonfly2', 'training_spike', 'sprint_spike', 'barefoot', 'none'];
const SHIN_SCORES = ['0', '1', '2', '3'];
const RPE_SCALE = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '10'];
const TIMING_METHODS = ['photocell', 'video240', 'video60', 'hand', 'none'];
const START_TYPES = ['standing', 'three_point', 'pushup', 'fly', 'block', 'rolling', 'n/a'];

// Next-morning 0-3 niggle scores (daily_log), alongside the existing shin score.
// Question titles are the exact column names, like run_in_m.
const NIGGLE_SCORE_COLUMNS = ['calf_l', 'calf_r', 'achilles_l', 'achilles_r', 'ham_l', 'ham_r'];

const SPRINT_EXERCISES = [
  'grass_stride', 'standing_start', 'three_point_start', 'pushup_start', 'block_start',
  'fly', 'sprint_60m',
  'hill_sprint', 'sled_march', 'sled_sprint_light', 'sled_sprint_free',
  'wicket_run', 'tempo_100m', 'se_rep', 'spe_rep'
];
const DRILL_EXERCISES = ['a_march', 'a_skip', 'ankle_dribble', 'calf_dribble', 'knee_dribble', 'wall_drill'];
const JUMP_EXERCISES = [
  'box_jump', 'broad_jump', 'hurdle_hop', 'depth_drop', 'depth_jump', 'slj', 'cmj',
  'triple_jump', 'alt_leg_bounds', 'single_leg_hop', 'speed_bound',
  'trap_bar_jump_squat', 'jump_squat'
];
const STRENGTH_EXERCISES = [
  'trap_bar_deadlift', 'back_squat', 'front_squat', 'box_squat', 'rfe_split_squat',
  'hip_thrust', 'rdl', 'nordic_curl', 'back_extension_sl', 'weighted_stepup',
  'calf_raise', 'soleus_iso_hold', 'tibialis_raise', 'calf_iso_push', 'soleus_raise', 'cable_hip_flexion', 'lateral_lunge',
  'bench_press', 'weighted_pullup', 'strict_press', 'btn_push_press', 'row',
  'pallof_press', 'side_plank_row', 'copenhagen_plank', 'suitcase_carry', 'overhead_carry',
  'cable_chop', 'dead_bug', 'ab_wheel',
  'rotational_mb_throw', 'overhead_mb_throw', 'scoop_toss', 'trap_bar_jump_squat', 'jump_squat'
];
const KPI_TESTS = [
  '30m_standing', '30m_block', '60m_block', 'fly_30m', 'fly_20m', '150m_test', '300m_test',
  'standing_long_jump', 'counter_movement_jump', 'bodyweight'
];

// ---- Orchestrator ---------------------------------------------------------

function createAllForms() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();

  const forms = {
    session: createSessionForm(ss),
    sprintRep: createSprintRepForm(ss),
    strengthSet: createStrengthSetForm(ss),
    bikeSession: createBikeSessionForm(ss),
    dailyLog: createDailyLogForm(ss),
    kpiTest: createKpiTestForm(ss)
  };

  installTriggers(forms);
  logFormLinks(forms);
}

function installTriggers(forms) {
  installTrigger(forms.session, 'onSessionFormSubmit');
  installTrigger(forms.sprintRep, 'onSprintRepFormSubmit');
  installTrigger(forms.strengthSet, 'onStrengthSetFormSubmit');
  installTrigger(forms.bikeSession, 'onBikeSessionFormSubmit');
  installTrigger(forms.dailyLog, 'onDailyLogFormSubmit');
  installTrigger(forms.kpiTest, 'onKpiTestFormSubmit');
}

function installTrigger(form, handlerFunctionName) {
  try {
    ScriptApp.newTrigger(handlerFunctionName)
      .forForm(form)
      .onFormSubmit()
      .create();
    console.log(`Trigger installed: ${handlerFunctionName} -> ${form.getTitle()}`);
  } catch (err) {
    console.error(`Failed to install trigger for ${form.getTitle()}: ${err}`);
    throw err;
  }
}

function logFormLinks(forms) {
  Object.values(forms).forEach(form => {
    console.log(`${form.getTitle()}`);
    console.log(`  fill: ${form.getPublishedUrl()}`);
    console.log(`  edit: ${form.getEditUrl()}`);
  });
}

// ---- Shared question builders ---------------------------------------------

function newForm(title, ss) {
  const form = FormApp.create(title);
  form.setDestination(FormApp.DestinationType.SPREADSHEET, ss.getId());
  form.setCollectEmail(false);
  return form;
}

function addDateQuestion(form) {
  return form.addDateItem().setTitle('Date').setRequired(true);
}

function addSessionTypeQuestion(form, allowedTypes = SESSION_TYPES) {
  return form.addListItem()
    .setTitle('Session type')
    .setChoiceValues(allowedTypes)
    .setRequired(true);
}

function addDropdown(form, title, values, required = true) {
  return form.addListItem().setTitle(title).setChoiceValues(values).setRequired(required);
}

function addNumberQuestion(form, title, required = false) {
  const validation = FormApp.createTextValidation()
    .setHelpText('Enter a number.')
    .requireNumber()
    .build();
  return form.addTextItem().setTitle(title).setValidation(validation).setRequired(required);
}

function addNotesQuestion(form) {
  return form.addParagraphTextItem().setTitle('Notes').setRequired(false);
}

function addNumberBetweenQuestion(
  form, title, min, max, required = false
) {
  const validation = FormApp.createTextValidation()
    .setHelpText(`Enter a number between ${min} and ${max}.`)
    .requireNumberBetween(min, max)
    .build();
  return form.addTextItem().setTitle(title).setValidation(validation).setRequired(required);
}

// ---- Form 1: Session (parent) ---------------------------------------------

function createSessionForm(ss) {
  const form = newForm('Sprint Log - Session', ss);
  form.setDescription(
    'One entry per session. Log this once per session - the rep/set/bike ' +
    'forms link back to it via the same date + session type, so use the ' +
    'exact same session type spelling on both.'
  );

  addDateQuestion(form);
  addSessionTypeQuestion(form);
  addDropdown(form, 'Block', BLOCKS);
  addDropdown(form, 'Surface', SURFACES);
  addDropdown(form, 'Footwear', FOOTWEAR);
  addNumberQuestion(form, 'Duration (min)');
  addDropdown(form, 'Shin score - pre', SHIN_SCORES, false);
  addDropdown(form, 'Shin score - post', SHIN_SCORES, false);
  addDropdown(form, 'Session RPE', RPE_SCALE, false);
  addNumberBetweenQuestion(form, 'execution_score', 0, 3, false);
  form.addCheckboxItem().setTitle('Substituted from planned session?').setChoiceValues(['Yes']);
  form.addCheckboxItem()
    .setTitle('Calf/tib routine done?')
    .setHelpText('Soleus iso holds, 1-legged (weighted) raises, tib raises, etc -- whatever the mix was that day. Log an actual weighted standing calf raise set on the Strength Set form separately if you did one.')
    .setChoiceValues(['Yes']);
  addNotesQuestion(form);
  form.addCheckboxItem()
    .setTitle('Group session (coach-run)?')
    .setHelpText('Tick for a coach-run session logged under another type. GRP-SS sessions are flagged automatically.')
    .setChoiceValues(['Yes']);

  return form;
}

// ---- Form 2: Sprint / drill / jump reps (child, branches by category) -----

function createSprintRepForm(ss) {
  const form = newForm('Sprint Log - Rep', ss);
  form.setDescription('One entry per rep. Use the same date + session type as its Session entry.');

  addDateQuestion(form);
  addSessionTypeQuestion(form);

  // The category item is added here (position 3) but its choices are wired
  // up further down, once the page break objects it navigates to exist.
  // Item POSITION in the form is set by call order, not by when .setChoices()
  // runs - so this item stays right after "Session type" regardless.
  const category = form.addMultipleChoiceItem().setTitle('Category').setRequired(true);

  const sprintPage = form.addPageBreakItem().setTitle('Sprint rep');
  addRepDetailItems(form, SPRINT_EXERCISES, { distance: true, runIn: true, startType: true, time: true, intensity: true, jump: false });
  sprintPage.setGoToPage(FormApp.PageNavigationType.SUBMIT);

  const drillPage = form.addPageBreakItem().setTitle('Drill rep');
  addRepDetailItems(form, DRILL_EXERCISES, { distance: true, startType: false, time: false, intensity: false, jump: false });
  drillPage.setGoToPage(FormApp.PageNavigationType.SUBMIT);

  const jumpPage = form.addPageBreakItem().setTitle('Jump rep');
  addRepDetailItems(form, JUMP_EXERCISES, { distance: false, startType: false, time: false, intensity: true, jump: true });
  jumpPage.setGoToPage(FormApp.PageNavigationType.SUBMIT);

  category.setChoices([
    category.createChoice('sprint', sprintPage),
    category.createChoice('drill', drillPage),
    category.createChoice('jump', jumpPage)
  ]);

  return form;
}

function addRepDetailItems(form, exerciseList, opts) {
  addDropdown(form, 'Exercise', exerciseList);
  addNumberQuestion(form, 'Rep no.', true);
  if (opts.distance) addNumberQuestion(form, 'Distance (m)');
  // Untimed build-up before the timed segment (e.g. fly reps): counts toward volume only.
  if (opts.runIn) addNumberQuestion(form, 'run_in_m');
  if (opts.startType) addDropdown(form, 'Start type', START_TYPES, false);
  if (opts.time) addNumberQuestion(form, 'Time (s)');
  addDropdown(form, 'Timing method', TIMING_METHODS, false);
  addNumberQuestion(form, 'Rest (min)');
  if (opts.intensity) addNumberQuestion(form, 'Intensity (%)');
  if (opts.jump) addNumberQuestion(form, 'Jump distance/height (m)');
  addNotesQuestion(form);
}

// ---- Form 3: Strength sets -------------------------------------------------

function createStrengthSetForm(ss) {
  const form = newForm('Sprint Log - Strength Set', ss);
  form.setDescription('One entry per set. Session type should match a GYM-H, GYM-C or GYM-E Session entry.');

  addDateQuestion(form);
  addSessionTypeQuestion(form, ['GYM-H', 'GYM-C', 'GYM-E', 'GYM-U', 'OTHER']);
  addDropdown(form, 'Exercise', STRENGTH_EXERCISES);
  addNumberQuestion(form, 'Set no.', true);
  addNumberQuestion(form, 'Load (kg)');
  addNumberQuestion(form, 'Reps', true);
  addDropdown(form, 'RPE', RPE_SCALE, false);
  addNotesQuestion(form);

  return form;
}

// ---- Form 4: Bike sessions -------------------------------------------------

function createBikeSessionForm(ss) {
  const form = newForm('Sprint Log - Bike Session', ss);
  form.setDescription('One entry per bike session. Session type should match a BIKE-Z, BIKE-P or BIKE-SE Session entry.');

  addDateQuestion(form);
  addSessionTypeQuestion(form, ['BIKE-Z', 'BIKE-P', 'BIKE-SE', 'OTHER']);
  addNumberQuestion(form, 'Duration (min)', true);
  addNumberQuestion(form, 'Distance (km)');
  addNumberQuestion(form, 'Avg power (W)');
  addNumberQuestion(form, 'Avg HR');
  addDropdown(form, 'RPE', RPE_SCALE, false);
  addNotesQuestion(form);

  return form;
}

// ---- Form 5: Daily log -----------------------------------------------------

function createDailyLogForm(ss) {
  const form = newForm('Sprint Log - Daily', ss);
  form.setDescription('One entry per calendar day. Independent of training sessions.');

  addDateQuestion(form);
  addDropdown(form, 'Shin score', SHIN_SCORES, false);
  addNumberQuestion(form, 'SLJ best (m)');
  addNumberQuestion(form, 'Sleep (h)');
  addNumberQuestion(form, 'rhr');
  addNumberBetweenQuestion(form, 'sleep_score', 0, 100);
  addNumberQuestion(form, 'hrv');
  addNumberQuestion(form, 'Bodyweight (kg)');
  addDropdown(form, 'Health status', HEALTH_STATUS_VALUES, false);
  addNotesQuestion(form);
  NIGGLE_SCORE_COLUMNS.forEach(col => {
    addDropdown(form, col, SHIN_SCORES, false)
      .setHelpText('Next-morning score, 0-3 (same scale as the shin score).');
  });

  return form;
}

// ---- Form 6: KPI tests ------------------------------------------------------

function createKpiTestForm(ss) {
  const form = newForm('Sprint Log - KPI Test', ss);
  form.setDescription('One entry per test attempt.');

  addDateQuestion(form);
  addDropdown(form, 'Test', KPI_TESTS);
  addNumberQuestion(form, 'Value', true);
  addDropdown(form, 'Timing method', TIMING_METHODS, false);
  addNumberQuestion(form, 'Attempt no.', true);
  addNotesQuestion(form);

  return form;
}

// ---- Form 7: Weekly review (added after initial setup) --------------------
//
// Added later than the other six, so it has its own standalone orchestrator
// (addWeeklyReviewForm) rather than going through createAllForms() -- running
// that again would duplicate the other six forms/triggers. Run
// addWeeklyReviewForm() once, the same way you originally ran createAllForms().
//
// SETUP: create a 'weekly_review' tab in this spreadsheet first, with header
// row: week_start, score, notes. Then run addWeeklyReviewForm().

function createWeeklyReviewForm(ss) {
  const form = newForm('Sprint Log - Weekly Review', ss);
  form.setDescription(
    'One entry per week. A simple subjective gut-feel score for how the ' +
    'week went overall -- not derived from any other metric.'
  );

  form.addDateItem().setTitle('Week start (Monday)').setRequired(true);
  addNumberBetweenQuestion(form, 'Weekly score (1-10)', 1, 10, true);
  addNotesQuestion(form);

  return form;
}

function addWeeklyReviewForm() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  if (!ss.getSheetByName('weekly_review')) {
    throw new Error(
      "Canonical tab 'weekly_review' not found - create it first, with header " +
      'row: week_start, score, notes.'
    );
  }
  const form = createWeeklyReviewForm(ss);
  installTrigger(form, 'onWeeklyReviewFormSubmit');
  logFormLinks({ weeklyReview: form });
}
