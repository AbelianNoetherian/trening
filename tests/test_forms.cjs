const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

class Sheet {
  constructor() { this.rows = [Array(15).fill('header')]; }
  getLastRow() { return this.rows.length; }
  appendRow(row) { this.rows.push([...row]); }
  getRange(start, col, count, width) {
    return {
      getValues: () => this.rows.slice(start - 1, start - 1 + count)
        .map(row => Array.from({ length: width }, (_, i) => row[col - 1 + i] ?? '')),
      setValues: values => { this.rows[start - 1] = [...values[0]]; }
    };
  }
}

const sheets = {
  sessions: new Sheet(), sprint_reps: new Sheet(), strength_sets: new Sheet(),
  bike_sessions: new Sheet(), daily_log: new Sheet()
};
let locked = false;
const context = {
  console: { log() {}, error() {} },
  GROUP_SESSION_TYPES: ['GRP-SS'],
  NIGGLE_SCORE_COLUMNS: [],
  SpreadsheetApp: { getActiveSpreadsheet: () => ({ getSheetByName: name => sheets[name] }) },
  LockService: { getScriptLock: () => ({
    waitLock() { assert.equal(locked, false); locked = true; },
    releaseLock() { assert.equal(locked, true); locked = false; }
  }) }
};
vm.createContext(context);
vm.runInContext(fs.readFileSync('apps_script/submit_handler.gs', 'utf8'), context);
function response(values) {
  return { response: { getItemResponses: () => Object.entries(values).map(([title, value]) => ({
    getItem: () => ({ getTitle: () => title }), getResponse: () => value
  })) } };
}
const common = { Date: '2026-11-30', 'Session type': 'GYM-H' };
context.onStrengthSetFormSubmit(response({ ...common, Exercise: 'back_squat', 'Set no.': '1', Reps: '5' }));
assert.equal(sheets.sessions.rows.length, 2);
assert.match(sheets.sessions.rows[1][13], /AUTO-STUB/);
context.onSessionFormSubmit(response({ ...common, Block: 'C', 'Duration (min)': '60' }));
assert.equal(sheets.sessions.rows.length, 2);
assert.equal(sheets.sessions.rows[1][3], 'C');
assert.equal(sheets.sessions.rows[1][6], '60');
assert.throws(() => context.onSessionFormSubmit(response(common)), /already exists/);
assert.equal(locked, false);
assert.equal(sheets.strength_sets.rows.length, 2);

delete sheets.sprint_reps;
assert.throws(() => context.onSprintRepFormSubmit(response({
  ...common, Exercise: 'fly', 'Rep no.': '1'
})), /not found/);
assert.equal(locked, false);
console.log('Form-handler mock integration passed.');
