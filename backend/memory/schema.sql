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
    ('admin', 'Priya Nair', 'admin');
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
