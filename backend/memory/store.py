from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
import sqlite3


class BudgetExceeded(RuntimeError):
    pass


class Store:
    def __init__(self, path):
        self.path = Path(path)

    @contextmanager
    def connect(self, *, write=False):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:
                if write:
                    db.execute("BEGIN IMMEDIATE")
                yield db
        finally:
            db.close()

    def initialise(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
        with self.connect() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript(schema)
            db.execute("UPDATE llm_calls SET reserved_nanos=0 WHERE status='error' AND reserved_nanos>0")

    def reserve_call(self, *, run_id, case_id, phase, model, amount, global_cap, case_cap):
        with self.connect(write=True) as db:
            total, case_total = db.execute("""
                SELECT COALESCE(SUM(cost_nanos + reserved_nanos), 0),
                       COALESCE(SUM(CASE WHEN case_id = ? THEN cost_nanos + reserved_nanos END), 0)
                FROM llm_calls
                """, (case_id,)).fetchone()
            if amount and ((global_cap is not None and total + amount > global_cap)
                           or (case_id and case_cap is not None and case_total + amount > case_cap)):
                raise BudgetExceeded("The next Gemini call would exceed a configured spend cap.")
            cursor = db.execute("""
                INSERT INTO llm_calls (run_id, case_id, phase, model, reserved_nanos, status, created_at)
                VALUES (?, ?, ?, ?, ?, 'pending', ?)
                """, (run_id, case_id, phase, model, amount, datetime.now(UTC).isoformat()))
            return cursor.lastrowid

    def finish_call(self, call_id, *, status, latency, reply=None, cost=0, error=None, retain_hold=False):
        with self.connect(write=True) as db:
            db.execute("""
                UPDATE llm_calls SET status=?, latency_ms=?, served_model=?, input_tokens=?, output_tokens=?,
                    cost_nanos=?, reserved_nanos=CASE WHEN ? THEN reserved_nanos ELSE 0 END,
                    error=?, replayed=? WHERE id=?
                """, (status, latency, reply.model if reply else None, reply.input_tokens if reply else 0,
                      reply.output_tokens if reply else 0, cost, retain_hold, error,
                      bool(reply and reply.replayed), call_id))

    def cost(self):
        with self.connect() as db:
            row = db.execute("""
                SELECT COUNT(*) AS calls, COALESCE(SUM(input_tokens), 0) AS input_tokens,
                    COALESCE(SUM(output_tokens), 0) AS output_tokens, COALESCE(SUM(cost_nanos), 0) AS cost_nanos,
                    COALESCE(SUM(reserved_nanos), 0) AS reserved_nanos FROM llm_calls
                """).fetchone()
            return dict(row)
