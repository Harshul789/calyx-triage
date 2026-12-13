import sqlite3
from contextlib import contextmanager


SCHEMA = """
CREATE TABLE branches (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE agents (id INTEGER PRIMARY KEY, name TEXT NOT NULL, branch_id INTEGER REFERENCES branches(id), active INTEGER);
CREATE TABLE loans (
    id TEXT PRIMARY KEY, customer_name TEXT, phone TEXT, branch_id INTEGER REFERENCES branches(id),
    agent_id INTEGER REFERENCES agents(id), principal INTEGER, outstanding_amount INTEGER,
    emi_amount INTEGER, emi_due_day INTEGER, dpd INTEGER, status TEXT
);
CREATE TABLE payments (
    id INTEGER PRIMARY KEY, loan_id TEXT REFERENCES loans(id), amount INTEGER,
    status TEXT, paid_at_utc TEXT, channel TEXT
);
CREATE TABLE reversals (
    id INTEGER PRIMARY KEY, payment_id INTEGER REFERENCES payments(id),
    amount INTEGER, reversed_at_utc TEXT, reason TEXT
);
CREATE TABLE call_attempts (
    id INTEGER PRIMARY KEY, agent_id INTEGER REFERENCES agents(id), loan_id TEXT REFERENCES loans(id),
    started_at_utc TEXT, duration_sec INTEGER, outcome TEXT, call_type TEXT
);
CREATE TABLE dnd_list (id INTEGER PRIMARY KEY, phone TEXT);
CREATE TABLE whatsapp_log (
    id INTEGER PRIMARY KEY, loan_id TEXT REFERENCES loans(id), template TEXT,
    status TEXT, provider_code INTEGER, provider_message TEXT, created_at_utc TEXT
);
CREATE INDEX payments_paid_at ON payments(paid_at_utc);
CREATE INDEX reversals_reversed_at ON reversals(reversed_at_utc);
CREATE INDEX calls_started_at ON call_attempts(started_at_utc);
CREATE INDEX dnd_phone ON dnd_list(phone);
"""


@contextmanager
def connect(path):
    db = sqlite3.connect(path, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    try:
        with db:
            yield db
    finally:
        db.close()


def initialise(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with connect(path) as db:
        db.executescript(SCHEMA)
