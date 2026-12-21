# TestPilot MVP — Database Schema

- **Source:** GitHub Issue #5
- **Status:** Proposed design; no `schema.sql` exists yet.
- Engine: SQLite via Python `sqlite3`. Every connection must run `PRAGMA foreign_keys = ON;`.
- All queries use bound parameters (`?`). Timestamps are UTC ISO-8601 text. Data is synthetic only.

## 1. ER diagram

```mermaid
erDiagram
    USERS ||--o{ AUTH_SESSIONS : "has"
    USERS ||--o{ REQUIREMENTS : "creates"
    USERS ||--o{ TEST_CASES : "creates"
    USERS ||--o{ TEST_EXECUTIONS : "executes"
    USERS ||--o{ DEFECTS : "reports"
    USERS |o--o{ DEFECTS : "assigned to"
    REQUIREMENTS ||--o{ REQUIREMENT_TEST_CASES : "linked by"
    TEST_CASES ||--o{ REQUIREMENT_TEST_CASES : "linked by"
    TEST_CASES ||--o{ TEST_EXECUTIONS : "executed as"
    TEST_EXECUTIONS |o--o{ DEFECTS : "may raise"

    USERS {
        INTEGER id PK
        TEXT username UK
        TEXT email UK
        TEXT password_hash
        TEXT role "Admin|Tester"
        INTEGER is_active
        TEXT created_at
        TEXT updated_at
    }
    AUTH_SESSIONS {
        INTEGER id PK
        INTEGER user_id FK
        TEXT token_hash UK
        TEXT created_at
        TEXT expires_at
        TEXT revoked_at
        TEXT last_used_at
    }
    REQUIREMENTS {
        INTEGER id PK
        TEXT req_key UK
        TEXT title
        TEXT description
        TEXT priority
        TEXT status
        INTEGER created_by FK
        TEXT created_at
        TEXT updated_at
    }
    TEST_CASES {
        INTEGER id PK
        TEXT tc_key UK
        TEXT title
        TEXT preconditions
        TEXT steps
        TEXT expected_result
        TEXT priority
        TEXT status
        INTEGER created_by FK
        TEXT created_at
        TEXT updated_at
    }
    REQUIREMENT_TEST_CASES {
        INTEGER requirement_id PK,FK
        INTEGER test_case_id PK,FK
        TEXT created_at
    }
    TEST_EXECUTIONS {
        INTEGER id PK
        INTEGER test_case_id FK
        INTEGER executed_by FK
        TEXT result "Pass|Fail|Blocked|Skipped"
        TEXT environment
        TEXT build_version
        TEXT notes
        TEXT executed_at
    }
    DEFECTS {
        INTEGER id PK
        TEXT def_key UK
        TEXT title
        TEXT description
        TEXT severity
        TEXT status
        INTEGER execution_id FK "nullable"
        INTEGER reported_by FK
        INTEGER assigned_to FK "nullable"
        TEXT created_at
        TEXT updated_at
    }
```

## 2. Relationships

| Relationship | Cardinality | FK behaviour |
|--------------|-------------|--------------|
| user → auth_sessions | 1:N | `ON DELETE CASCADE` (users are normally deactivated, not deleted) |
| user → requirements/test_cases/executions/defects (creator) | 1:N | `ON DELETE RESTRICT` |
| requirement ↔ test_case | M:N via `requirement_test_cases` | Link rows `CASCADE` when link's parent removed; parents `RESTRICT` deletion only through service rule (see below) |
| test_case → test_executions | 1:N | `RESTRICT` (preserve history) |
| test_execution → defects | 1:N, optional | `RESTRICT` |
| user → defects.assigned_to | 1:N, optional | `SET NULL` |

Deleting a requirement or test case that has links is blocked at service level (409) in the MVP; link rows are removed explicitly first. [ASSUMPTION]

## 3. DDL (proposed)

```sql
PRAGMA foreign_keys = ON;

CREATE TABLE users (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  username      TEXT NOT NULL UNIQUE COLLATE NOCASE CHECK (length(username) BETWEEN 3 AND 50),
  email         TEXT NOT NULL UNIQUE COLLATE NOCASE,
  password_hash TEXT NOT NULL,                       -- Argon2id encoded string
  role          TEXT NOT NULL CHECK (role IN ('Admin','Tester')),
  is_active     INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0,1)),
  created_at    TEXT NOT NULL,
  updated_at    TEXT NOT NULL
);

CREATE TABLE auth_sessions (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  token_hash   TEXT NOT NULL UNIQUE,                 -- SHA-256 hex of token; raw token never stored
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
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  def_key     TEXT NOT NULL UNIQUE,
  title       TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 200),
  description TEXT NOT NULL DEFAULT '',
  severity    TEXT NOT NULL CHECK (severity IN ('Low','Medium','High','Critical')),
  status      TEXT NOT NULL CHECK (status IN ('Open','In Progress','Resolved','Closed','Reopened')),
  execution_id INTEGER REFERENCES test_executions(id) ON DELETE RESTRICT,
  reported_by INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  assigned_to INTEGER REFERENCES users(id) ON DELETE SET NULL,
  created_at  TEXT NOT NULL,
  updated_at  TEXT NOT NULL
);
CREATE INDEX idx_defects_status ON defects(status);
CREATE INDEX idx_defects_execution ON defects(execution_id);
```

## 4. Key generation [ASSUMPTION]

`req_key`, `tc_key`, `def_key` are formed from the row id after insert (`REQ-` + zero-padded id) inside the same transaction.

## 5. Representative queries (parameterized)

Traceability matrix with latest execution:

```sql
SELECT r.req_key, t.tc_key, e.result, e.executed_at
FROM requirements r
LEFT JOIN requirement_test_cases l ON l.requirement_id = r.id
LEFT JOIN test_cases t ON t.id = l.test_case_id
LEFT JOIN test_executions e ON e.id = (
  SELECT id FROM test_executions WHERE test_case_id = t.id
  ORDER BY executed_at DESC, id DESC LIMIT 1)
WHERE r.id = ?;
```

Requirement coverage %:

```sql
SELECT 100.0 * SUM(EXISTS(SELECT 1 FROM requirement_test_cases l WHERE l.requirement_id = r.id))
       / NULLIF(COUNT(*), 0) AS coverage_pct
FROM requirements r WHERE r.status <> 'Retired';
```

Session validation:

```sql
SELECT s.id, u.id, u.role FROM auth_sessions s JOIN users u ON u.id = s.user_id
WHERE s.token_hash = ? AND s.revoked_at IS NULL AND s.expires_at > ? AND u.is_active = 1;
```

## 6. Migrations and seed

- Schema applied from a single `schema.sql` at init [ASSUMPTION]; a migration tool is **not** introduced (no extra frameworks without approval). Use a `schema_version` pragma (`PRAGMA user_version`).
- Seed data: synthetic only; admin credentials from environment.

## 7. Limitations

SQLite `CHECK` lists must change via table rebuild; dates are text so ordering relies on consistent UTC ISO format.
