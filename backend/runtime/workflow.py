from datetime import datetime, timedelta
import json
from time import time
from uuid import uuid4

from backend.memory.cases import encode, now
from .ownership import fire_reminder, reminder


FAULTS = {"llm", "tests", "slow_tool", "deploy"}


class Workflow:
    def __init__(self, cases):
        self.cases = cases

    @staticmethod
    def role(db, actor):
        row = db.execute("SELECT role FROM users WHERE id=?", (actor,)).fetchone()
        if not row:
            raise ValueError("Unknown user.")
        return row["role"]

    def case_role(self, db, case, actor):
        role = self.role(db, actor)
        if role == "requester" and actor != case["requester_id"] and not db.execute(
            "SELECT 1 FROM case_stakeholders WHERE case_id=? AND user_id=?", (case["id"], actor)
        ).fetchone():
            raise ValueError("This case belongs to another requester.")
        return role

    def enqueue(self, db, case_id, event_id):
        db.execute("INSERT OR IGNORE INTO queue (case_id, event_id) VALUES (?, ?)", (case_id, event_id))

    def submit(self, case_id, text, actor=None):
        if not text.strip() or len(text.encode("utf-8")) > 3000:
            raise ValueError("Enter a requester message within the 3,000-byte limit.")
        with self.cases.connect(write=True) as db:
            case = self.cases.require(db, case_id)
            actor = actor or case["requester_id"]
            self.case_role(db, case, actor)
            if case["status"] in ("closed", "escalated"):
                raise ValueError("This case is closed or escalated.")
            if case["waiting_on"] in ("approval", "conflict"):
                raise ValueError("Resolve the pending review before resuming.")
            timestamp = now()
            item = db.execute("""
                INSERT INTO messages (case_id, role, author_id, text, created_at) VALUES (?, 'user', ?, ?, ?)
                """, (case_id, actor, text.strip(), timestamp)).lastrowid
            event_id = self.cases._event(db, case_id, "message", actor, {"id": item, "role": "user", "text": text.strip()})
            db.execute("UPDATE cases SET status='active', waiting_on=NULL WHERE id=?", (case_id,))
            self.enqueue(db, case_id, event_id)
        self.cases.render(case_id)
        return event_id

    def _recover(self, db, instant):
        expired = db.execute("SELECT * FROM queue WHERE status='processing' AND lease_until<=?", (instant,)).fetchall()
        for job in expired:
            db.execute("""
                UPDATE runs SET status='failed', reason='Worker lease expired', ended_at=? WHERE id=? AND status='running'
                """, (now(), job["run_id"]))
            db.execute("""
                UPDATE llm_calls SET status='error',reserved_nanos=0,error='Worker lease expired'
                WHERE run_id=? AND status='pending'
                """, (job["run_id"],))
            status = "pending" if job["attempts"] < 3 else "failed"
            if status == "failed":
                db.execute("UPDATE cases SET status='escalated', waiting_on=NULL WHERE id=?", (job["case_id"],))
            db.execute("UPDATE queue SET status=?, lease_until=NULL, run_id=NULL WHERE id=?", (status, job["id"]))
            self.cases._event(db, job["case_id"], "worker_recovery", "engine",
                              {"queue_id": job["id"], "status": status})

    def claim(self, case_id=None):
        with self.cases.connect(write=True) as db:
            instant = time()
            self._recover(db, instant)
            job = db.execute("""
                SELECT q.*, c.phase, c.requester_id, e.type AS event_type, e.payload, e.actor
                FROM queue q JOIN cases c ON c.id=q.case_id JOIN events e ON e.id=q.event_id
                WHERE q.status='pending' AND c.status='active' AND (? IS NULL OR q.case_id=?)
                  AND NOT EXISTS (SELECT 1 FROM runs r WHERE r.case_id=q.case_id AND r.status='running')
                ORDER BY q.id LIMIT 1
                """, (case_id, case_id)).fetchone()
            if not job:
                return None
            run_id = uuid4().hex
            db.execute("""
                INSERT INTO runs (id, case_id, trigger_event, status, started_at) VALUES (?, ?, ?, 'running', ?)
                """, (run_id, job["case_id"], job["event_id"], now()))
            db.execute("""
                UPDATE queue SET status='processing', attempts=attempts+1, lease_until=?, run_id=? WHERE id=?
                """, (instant + 150, run_id, job["id"]))
            return {**dict(job), "run_id": run_id, "payload": json.loads(job["payload"])}

    def checkpoint(self, job, steps):
        with self.cases.connect(write=True) as db:
            changed = db.execute("""
                UPDATE queue SET lease_until=? WHERE id=? AND run_id=? AND status='processing'
                """, (time() + 150, job["id"], job["run_id"])).rowcount
            if not changed:
                raise RuntimeError("The worker no longer owns this run.")
            db.execute("UPDATE runs SET steps=? WHERE id=?", (steps, job["run_id"]))

    def finish(self, job, status, reason, steps):
        with self.cases.connect(write=True) as db:
            current = db.execute("SELECT * FROM queue WHERE id=? AND run_id=? AND status='processing'",
                                 (job["id"], job["run_id"])).fetchone()
            if not current:
                return
            db.execute("UPDATE runs SET status=?, reason=?, steps=?, ended_at=? WHERE id=?",
                       (status, reason, steps, now(), job["run_id"]))
            queue_status = "failed" if status == "failed" else "done"
            db.execute("UPDATE queue SET status=?, lease_until=NULL WHERE id=?", (queue_status, job["id"]))
            if status in ("escalated", "budget_exceeded"):
                db.execute("UPDATE cases SET status='escalated', waiting_on=NULL WHERE id=?", (job["case_id"],))
            self.cases._event(db, job["case_id"], "run_finished", "engine",
                              {"run_id": job["run_id"], "status": status, "reason": reason, "steps": steps})
        self.cases.render(job["case_id"])

    def retry(self, case_id, actor):
        with self.cases.connect(write=True) as db:
            case = self.cases.require(db, case_id)
            self.case_role(db, case, actor)
            if case["status"] != "active":
                raise ValueError("Only active cases can retry a failed run.")
            job = db.execute(
                "SELECT id FROM queue WHERE case_id=? AND status='failed' ORDER BY id DESC LIMIT 1", (case_id,)
            ).fetchone()
            if not job:
                raise ValueError("No failed event is available to retry.")
            db.execute("UPDATE queue SET status='pending', run_id=NULL WHERE id=?", (job["id"],))
            self.cases._event(db, case_id, "run_retry_requested", actor, {"queue_id": job["id"]})

    def request_approval(self, case_id, actor, tool, role, args):
        with self.cases.connect(write=True) as db:
            case = self.cases.require(db, case_id)
            self.case_role(db, case, actor)
            payload = encode({"tool": tool, "args": args})
            existing = db.execute("SELECT * FROM approvals WHERE case_id=? AND status='pending'", (case_id,)).fetchone()
            if existing and (existing["payload"] != payload or existing["actor"] != actor):
                raise ValueError("This case already has another pending approval.")
            if existing:
                return existing["id"]
            approval_id = db.execute("""
                INSERT INTO approvals (case_id, phase, actor, kind, required_role, payload, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (case_id, case["phase"], actor, tool, role, payload, now())).lastrowid
            db.execute("UPDATE cases SET status='waiting', waiting_on='approval' WHERE id=?", (case_id,))
            self.cases._event(db, case_id, "approval_requested", actor,
                              {"approval_id": approval_id, "kind": tool, "required_role": role})
            reminder(db, case_id, f"approval:{approval_id}")
        self.cases.render(case_id)
        return approval_id

    def decide(self, approval_id, actor, approved, comment=""):
        with self.cases.connect(write=True) as db:
            role = self.role(db, actor)
            approval = db.execute("SELECT * FROM approvals WHERE id=?", (approval_id,)).fetchone()
            if not approval or approval["status"] != "pending":
                raise ValueError("No pending approval with that ID.")
            if role not in ("admin", approval["required_role"]):
                raise ValueError(f"This approval requires the {approval['required_role']} role.")
            case_id = approval["case_id"]
            case = self.cases.require(db, case_id)
            if case["phase"] != approval["phase"] or case["waiting_on"] != "approval":
                raise ValueError("Approval is stale for the current case.")
            status = "approved" if approved else "rejected"
            db.execute("UPDATE approvals SET status=?, decided_by=?, comment=?, decided_at=? WHERE id=?",
                       (status, actor, comment, now(), approval_id))
            db.execute("UPDATE cases SET status='active', waiting_on=NULL WHERE id=?", (case_id,))
            event = self.cases._event(db, case_id, "approval_" + status, actor,
                                      {"approval_id": approval_id, "comment": comment})
            self.enqueue(db, case_id, event)
        self.cases.render(case_id)
        return case_id

    def approved_action(self, job):
        if job["event_type"] != "approval_approved":
            return None
        with self.cases.connect() as db:
            approval = db.execute("SELECT * FROM approvals WHERE id=?", (job["payload"]["approval_id"],)).fetchone()
            if approval and approval["status"] == "executed":
                return None
            if not approval or approval["status"] != "approved" or approval["phase"] != job["phase"]:
                raise ValueError("Approved action is no longer valid for this case.")
            return {**dict(approval), **json.loads(approval["payload"])}

    def mark_approval(self, approval_id, success):
        with self.cases.connect(write=True) as db:
            db.execute("UPDATE approvals SET status=? WHERE id=? AND status='approved'",
                       ("executed" if success else "failed", approval_id))

    def set_fault(self, actor, name, value):
        if name not in FAULTS:
            raise ValueError("Unknown failure flag.")
        with self.cases.connect(write=True) as db:
            if self.role(db, actor) != "admin":
                raise ValueError("Failure flags need the admin role.")
            db.execute("INSERT OR REPLACE INTO runtime_settings VALUES (?,?)", ("fault:" + name, str(int(value))))

    def consume_fault(self, name):
        with self.cases.connect(write=True) as db:
            row = db.execute("DELETE FROM runtime_settings WHERE name=? RETURNING value", ("fault:" + name,)).fetchone()
            return bool(row and row["value"] == "1")

    def schedule(self, case_id, hours, reason, wait=True):
        with self.cases.connect(write=True) as db:
            self.cases.require(db, case_id)
            current = datetime.fromisoformat(db.execute('SELECT "current_time" FROM clock').fetchone()[0])
            due = (current + timedelta(hours=hours)).isoformat()
            followup = db.execute("INSERT INTO followups (case_id,due_at,reason) VALUES (?,?,?)",
                                  (case_id, due, reason)).lastrowid
            if wait:
                db.execute("UPDATE cases SET status='waiting', waiting_on='timer' WHERE id=?", (case_id,))
            self.cases._event(db, case_id, "followup_scheduled", "engine", {"id": followup, "due_at": due, "reason": reason})
        self.cases.render(case_id)
        return followup, due

    def advance(self, actor, hours):
        if not 0 < hours <= 8760:
            raise ValueError("Advance the clock between zero and 8,760 hours.")
        fired = []
        with self.cases.connect(write=True) as db:
            if self.role(db, actor) != "admin":
                raise ValueError("Clock updates need the admin role.")
            current = datetime.fromisoformat(db.execute('SELECT "current_time" FROM clock').fetchone()[0])
            value = (current + timedelta(hours=hours)).isoformat()
            db.execute("UPDATE clock SET current_time=?", (value,))
            for row in db.execute("""
                SELECT f.*, c.status AS case_status, c.waiting_on FROM followups f
                JOIN cases c ON c.id=f.case_id WHERE f.status='pending' AND f.due_at<=? ORDER BY f.id
                """, (value,)).fetchall():
                db.execute("UPDATE followups SET status='fired' WHERE id=?", (row["id"],))
                case_id = row["case_id"]
                if fire_reminder(db, self.cases, row):
                    fired.append(case_id)
                    continue
                if row["waiting_on"] == "timer":
                    db.execute("UPDATE cases SET status='active', waiting_on=NULL WHERE id=?", (case_id,))
                event = self.cases._event(db, case_id, "timer_due", "engine",
                                          {"followup_id": row["id"], "reason": row["reason"]})
                if row["case_status"] in ("active", "waiting") and row["waiting_on"] in (None, "timer"):
                    self.enqueue(db, case_id, event)
                fired.append(case_id)
        for case_id in set(fired):
            self.cases.render(case_id)
        return {"time": value, "fired": fired}
