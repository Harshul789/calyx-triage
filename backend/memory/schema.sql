CREATE TABLE IF NOT EXISTS llm_calls (
    id INTEGER PRIMARY KEY,
    run_id TEXT,
    case_id TEXT,
    phase TEXT NOT NULL,
    model TEXT NOT NULL,
    served_model TEXT,
    input_tokens INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    cost_nanos INTEGER NOT NULL DEFAULT 0,
    reserved_nanos INTEGER NOT NULL DEFAULT 0,
    latency_ms INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL CHECK (status IN ('pending', 'ok', 'error')),
    error TEXT,
    replayed INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS llm_calls_case ON llm_calls(case_id);

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, role TEXT NOT NULL
);
INSERT OR IGNORE INTO users VALUES
    ('requester-1', 'Asha Rao', 'requester'), ('requester-2', 'Nikhil Das', 'requester'),
    ('product-owner', 'Meera Shah', 'product_owner'), ('engineer', 'Ravi Kumar', 'engineer'),
    ('admin', 'Ananya Shah', 'admin');
UPDATE users SET name = 'Ananya Shah' WHERE id = 'admin' AND name = 'Priya Nair';
CREATE TABLE IF NOT EXISTS products (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, knowledge_path TEXT NOT NULL
);
INSERT OR IGNORE INTO products VALUES ('collections-app', 'Collections Ops Console', 'products/collections-app');
CREATE TABLE IF NOT EXISTS cases (
    id TEXT PRIMARY KEY, product_id TEXT NOT NULL REFERENCES products(id),
    requester_id TEXT NOT NULL REFERENCES users(id), title TEXT NOT NULL, problem TEXT,
    phase TEXT NOT NULL DEFAULT 'intake', status TEXT NOT NULL DEFAULT 'active', waiting_on TEXT,
    classification TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id),
    type TEXT NOT NULL, actor TEXT NOT NULL, payload TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS events_case ON events(case_id, id);
CREATE TABLE IF NOT EXISTS artifacts (
    id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id),
    filename TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS case_items (
    id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id), kind TEXT NOT NULL,
    payload TEXT NOT NULL, status TEXT NOT NULL, source TEXT NOT NULL, artifact_id INTEGER REFERENCES artifacts(id),
    supersedes_id INTEGER UNIQUE REFERENCES case_items(id), created_by TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS items_case ON case_items(case_id, id);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id),
    role TEXT NOT NULL, author_id TEXT NOT NULL, text TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS messages_case ON messages(case_id, id);

CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id), trigger_event INTEGER REFERENCES events(id),
    steps INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL, reason TEXT, started_at TEXT NOT NULL, ended_at TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS intake_run_per_case ON runs(case_id) WHERE status='running';

CREATE TABLE IF NOT EXISTS queue (
    id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id), event_id INTEGER NOT NULL UNIQUE REFERENCES events(id),
    status TEXT NOT NULL DEFAULT 'pending', attempts INTEGER NOT NULL DEFAULT 0,
    lease_until REAL, run_id TEXT REFERENCES runs(id)
);
CREATE UNIQUE INDEX IF NOT EXISTS queue_case_processing ON queue(case_id) WHERE status='processing';
CREATE TABLE IF NOT EXISTS approvals (
    id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id), phase TEXT NOT NULL,
    actor TEXT NOT NULL REFERENCES users(id), kind TEXT NOT NULL, required_role TEXT NOT NULL,
    payload TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending', decided_by TEXT REFERENCES users(id),
    comment TEXT, created_at TEXT NOT NULL, decided_at TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS approvals_one_pending ON approvals(case_id) WHERE status='pending';
CREATE TABLE IF NOT EXISTS clock (id INTEGER PRIMARY KEY CHECK(id=1), current_time TEXT NOT NULL);
INSERT OR IGNORE INTO clock VALUES (1, '2026-12-10T09:00:00+05:30');
CREATE TABLE IF NOT EXISTS followups (
    id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id), due_at TEXT NOT NULL,
    reason TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending'
);
CREATE TABLE IF NOT EXISTS runtime_settings (name TEXT PRIMARY KEY, value TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS fix_attempts (
    id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id), hypothesis TEXT NOT NULL,
    branch TEXT, base_commit TEXT, test_commit TEXT, test_artifact INTEGER REFERENCES artifacts(id),
    status TEXT NOT NULL DEFAULT 'editing', created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS prs (
    id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id),
    attempt_id INTEGER NOT NULL UNIQUE REFERENCES fix_attempts(id), title TEXT NOT NULL,
    base_commit TEXT NOT NULL, commit_sha TEXT NOT NULL, diff_artifact INTEGER REFERENCES artifacts(id),
    test_artifact INTEGER REFERENCES artifacts(id), status TEXT NOT NULL DEFAULT 'open'
);

CREATE TABLE IF NOT EXISTS case_stakeholders (
    case_id TEXT NOT NULL REFERENCES cases(id), user_id TEXT NOT NULL REFERENCES users(id),
    PRIMARY KEY(case_id, user_id)
);
CREATE TABLE IF NOT EXISTS conflicts (
    id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id),
    requirement_id INTEGER NOT NULL REFERENCES case_items(id), alternative TEXT NOT NULL,
    stakeholder TEXT NOT NULL REFERENCES users(id), status TEXT NOT NULL DEFAULT 'open',
    resolved_by TEXT REFERENCES users(id), resolution_id INTEGER REFERENCES case_items(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id), recipient TEXT NOT NULL REFERENCES users(id),
    message TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS prd_versions (
    case_id TEXT NOT NULL REFERENCES cases(id), version INTEGER NOT NULL, sections TEXT NOT NULL,
    markdown TEXT NOT NULL, digest TEXT NOT NULL, created_by TEXT NOT NULL REFERENCES users(id),
    created_at TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'draft', PRIMARY KEY(case_id,version)
);
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id), title TEXT NOT NULL,
    description TEXT NOT NULL, assignee TEXT NOT NULL REFERENCES users(id), status TEXT NOT NULL DEFAULT 'todo',
    blocker TEXT, created_at TEXT NOT NULL, UNIQUE(case_id,title)
);

CREATE TABLE IF NOT EXISTS lessons (
    id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id), text TEXT NOT NULL,
    tags TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'candidate', decided_by TEXT REFERENCES users(id),
    created_at TEXT NOT NULL
);
CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5(source UNINDEXED, authority UNINDEXED, body);
CREATE VIRTUAL TABLE IF NOT EXISTS cases_fts USING fts5(source UNINDEXED, body);
