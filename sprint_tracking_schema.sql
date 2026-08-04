-- Sprint training tracking schema (SQLite)
-- Designed to slot into the planned local Garmin dashboard (SQLite/FastAPI/HTMX).
-- Conventions: times in seconds (REAL), distances in meters, dates as ISO-8601 TEXT.

PRAGMA foreign_keys = ON;

-- One row per training session (any type: sprint, gym, bike, tempo).
CREATE TABLE IF NOT EXISTS session (
    id              INTEGER PRIMARY KEY,
    date            TEXT    NOT NULL,                 -- '2026-07-13'
    session_type    TEXT    NOT NULL,                 -- 'ACC-1','MV-1','SE-1','SPE-1','TEMPO','GYM-H','GYM-E','BIKE-P','BIKE-SE','BIKE-Z','TEST','INTRO'
    block           TEXT,                             -- 'INTRO','A','B','C','WINTER','A2','B2','C2'
    surface         TEXT,                             -- 'track','grass','hill','indoor','gym','bike','road'
    footwear        TEXT,                             -- 'trainers','dragonfly2','sprint_spike','barefoot',NULL
    duration_min    INTEGER,
    shin_score_pre  INTEGER CHECK (shin_score_pre  BETWEEN 0 AND 3),
    shin_score_post INTEGER CHECK (shin_score_post BETWEEN 0 AND 3),
    session_rpe     INTEGER CHECK (session_rpe BETWEEN 1 AND 10),
    substituted     INTEGER NOT NULL DEFAULT 0,       -- 1 if this replaced a planned session (shin/logistics)
    notes           TEXT
);

-- One row per timed/counted sprint rep (or jump attempt).
CREATE TABLE IF NOT EXISTS rep (
    id             INTEGER PRIMARY KEY,
    session_id     INTEGER NOT NULL REFERENCES session(id) ON DELETE CASCADE,
    rep_no         INTEGER NOT NULL,
    exercise       TEXT    NOT NULL,                  -- 'standing_start','fly','hill_sprint','sled_sprint','wicket','se_rep','slj','cmj',...
    distance_m     REAL,                              -- NULL for jumps
    start_type     TEXT,                              -- 'standing','3point','pushup','fly','blocks'
    time_s         REAL,                              -- NULL if untimed
    timing_method  TEXT,                              -- 'video240','video60','freelap','garmin','hand',NULL
    rest_min       REAL,
    intensity_pct  INTEGER,                           -- planned intent, e.g. 95
    jump_m         REAL,                              -- SLJ distance / CMJ height when applicable
    notes          TEXT
);

-- Strength work: one row per set (comprehensive logging, cheap to query for e1RM trends).
CREATE TABLE IF NOT EXISTS strength_set (
    id          INTEGER PRIMARY KEY,
    session_id  INTEGER NOT NULL REFERENCES session(id) ON DELETE CASCADE,
    exercise    TEXT    NOT NULL,                     -- 'trap_bar_dl','back_squat','hip_thrust','calf_raise','tib_raise','jump_squat',...
    set_no      INTEGER NOT NULL,
    load_kg     REAL,
    reps        INTEGER,
    rpe         REAL,
    notes       TEXT
);

-- Formal KPI test results (deload-week battery). Also mirrored as reps if desired.
CREATE TABLE IF NOT EXISTS kpi_test (
    id             INTEGER PRIMARY KEY,
    date           TEXT NOT NULL,
    test           TEXT NOT NULL,                     -- '30m_standing','fly_30m','150m','300m','slj','cmj','bodyweight'
    value          REAL NOT NULL,                     -- seconds, meters, or kg depending on test
    timing_method  TEXT,
    attempt_no     INTEGER,
    notes          TEXT
);

-- Daily shin/readiness log, independent of sessions (fill on rest days too when relevant).
CREATE TABLE IF NOT EXISTS daily_log (
    date        TEXT PRIMARY KEY,
    shin_score  INTEGER CHECK (shin_score BETWEEN 0 AND 3),
    slj_best_m  REAL,                                 -- daily readiness proxy
    sleep_h     REAL,
    bodyweight  REAL,
    notes       TEXT
);

CREATE INDEX IF NOT EXISTS idx_session_date   ON session(date);
CREATE INDEX IF NOT EXISTS idx_rep_session    ON rep(session_id);
CREATE INDEX IF NOT EXISTS idx_rep_exercise   ON rep(exercise, distance_m);
CREATE INDEX IF NOT EXISTS idx_strength_ex    ON strength_set(exercise);
CREATE INDEX IF NOT EXISTS idx_kpi_test       ON kpi_test(test, date);

-- Method-consistent sprint PRs: best time per (exercise, distance, timing_method).
-- Never compare across timing methods -- hand times are ~0.2-0.3s optimistic.
CREATE VIEW IF NOT EXISTS v_sprint_pr AS
SELECT r.exercise,
       r.distance_m,
       r.timing_method,
       MIN(r.time_s)                    AS best_time_s,
       COUNT(*)                         AS n_reps,
       MAX(s.date)                      AS last_performed
FROM rep r
JOIN session s ON s.id = r.session_id
WHERE r.time_s IS NOT NULL
GROUP BY r.exercise, r.distance_m, r.timing_method;

-- Rolling shin trend: sessions in the last 28 days with any symptom.
CREATE VIEW IF NOT EXISTS v_shin_28d AS
SELECT date, session_type, surface, footwear,
       MAX(COALESCE(shin_score_pre,0), COALESCE(shin_score_post,0)) AS worst_score
FROM session
WHERE date >= date('now','-28 days')
  AND (COALESCE(shin_score_pre,0) > 0 OR COALESCE(shin_score_post,0) > 0)
ORDER BY date DESC;
