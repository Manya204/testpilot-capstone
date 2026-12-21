-- TestPilot MVP schema (see docs/database-schema.md). Applied once when PRAGMA user_version = 0.
PRAGMA foreign_keys = ON;

CREATE TABLE users (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  username      TEXT NOT NULL UNIQUE COLLATE NOCASE CHECK (length(username) BETWEEN 3 AND 50),
  email         TEXT NOT NULL UNIQUE COLLATE NOCASE,
  password_hash TEXT NOT NULL,
  role          TEXT NOT NULL CHECK (role IN ('Admin','Tester')),
  is_active     INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0,1)),
  created_at    TEXT NOT NULL,
  updated_at    TEXT NOT NULL
);

CREATE TABLE auth_sessions (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  token_hash   TEXT NOT NULL UNIQUE,
  created_at   TEXT NOT NULL,
  expires_at   TEXT NOT NULL,
  revoked_at   TEXT,
  last_used_at TEXT
);
CREATE INDEX idx_sessions_user ON auth_sessions(user_id);

CREATE TABLE requirements (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  req_key     TEXT NOT NULL UNIQUE,
  title       TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 200),
  description TEXT NOT NULL DEFAULT '',
  priority    TEXT NOT NULL CHECK (priority IN ('Low','Medium','High','Critical')),
  status      TEXT NOT NULL CHECK (status IN ('Draft','Approved','Implemented','Retired')),
  created_by  INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  created_at  TEXT NOT NULL,
  updated_at  TEXT NOT NULL
);

CREATE TABLE test_cases (
  id              INTEGER PRIMARY KEY AUTOINCREMENT,
  tc_key          TEXT NOT NULL UNIQUE,
  title           TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 200),
  preconditions   TEXT NOT NULL DEFAULT '',
  steps           TEXT NOT NULL,
  expected_result TEXT NOT NULL,
  priority        TEXT NOT NULL CHECK (priority IN ('Low','Medium','High','Critical')),
  status          TEXT NOT NULL CHECK (status IN ('Draft','Ready','Deprecated')),
  created_by      INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  created_at      TEXT NOT NULL,
  updated_at      TEXT NOT NULL
);

CREATE TABLE requirement_test_cases (
  requirement_id INTEGER NOT NULL REFERENCES requirements(id) ON DELETE CASCADE,
  test_case_id   INTEGER NOT NULL REFERENCES test_cases(id)   ON DELETE CASCADE,
  created_at     TEXT NOT NULL,
  PRIMARY KEY (requirement_id, test_case_id)
);
CREATE INDEX idx_rtc_test_case ON requirement_test_cases(test_case_id);

CREATE TABLE test_executions (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  test_case_id  INTEGER NOT NULL REFERENCES test_cases(id) ON DELETE RESTRICT,
  executed_by   INTEGER NOT NULL REFERENCES users(id)      ON DELETE RESTRICT,
  result        TEXT NOT NULL CHECK (result IN ('Pass','Fail','Blocked','Skipped')),
  environment   TEXT NOT NULL DEFAULT '',
  build_version TEXT NOT NULL DEFAULT '',
  notes         TEXT NOT NULL DEFAULT '',
  executed_at   TEXT NOT NULL
);
CREATE INDEX idx_exec_tc_time ON test_executions(test_case_id, executed_at DESC);

CREATE TABLE defects (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  def_key      TEXT NOT NULL UNIQUE,
  title        TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 200),
  description  TEXT NOT NULL DEFAULT '',
  severity     TEXT NOT NULL CHECK (severity IN ('Low','Medium','High','Critical')),
  status       TEXT NOT NULL CHECK (status IN ('Open','In Progress','Resolved','Closed','Reopened')),
  execution_id INTEGER REFERENCES test_executions(id) ON DELETE RESTRICT,
  reported_by  INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  assigned_to  INTEGER REFERENCES users(id) ON DELETE SET NULL,
  created_at   TEXT NOT NULL,
  updated_at   TEXT NOT NULL
);
CREATE INDEX idx_defects_status ON defects(status);
CREATE INDEX idx_defects_execution ON defects(execution_id);

PRAGMA user_version = 1;
