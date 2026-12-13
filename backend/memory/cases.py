from datetime import UTC, datetime
import json
from uuid import uuid4

from .artifacts import atomic_write, case_directory
from .case_renderer import render_case
from .store import Store


ITEM_KINDS = {"fact", "open_question", "assumption", "hypothesis", "decision", "requirement", "fix_attempt"}


def now():
    return datetime.now(UTC).isoformat()


def encode(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True)


class Cases(Store):
    def __init__(self, settings):
        super().__init__(settings.db)
        self.root = settings.root

    @staticmethod
    def require(db, case_id):
        case = db.execute("SELECT * FROM cases WHERE id=?", (case_id,)).fetchone()
        if case is None:
            raise ValueError(f"Case {case_id} does not exist.")
        return case

    def create(self, title, requester="requester-1"):
        if not title.strip():
            raise ValueError("Enter a case title.")
        case_id = uuid4().hex
        with self.connect(write=True) as db:
            if not db.execute("SELECT 1 FROM users WHERE id=?", (requester,)).fetchone():
                raise ValueError("Unknown requester.")
            timestamp = now()
            db.execute("""
                INSERT INTO cases (id, product_id, requester_id, title, created_at, updated_at)
                VALUES (?, 'collections-app', ?, ?, ?, ?)
                """, (case_id, requester, title.strip(), timestamp, timestamp))
            self._event(db, case_id, "case_created", requester, {"title": title.strip()})
        self.render(case_id)
        return case_id

    def _event(self, db, case_id, kind, actor, payload):
        timestamp = now()
        simulated = db.execute('SELECT "current_time" FROM clock WHERE id=1').fetchone()[0]
        cursor = db.execute("INSERT INTO events (case_id, type, actor, payload, created_at) VALUES (?, ?, ?, ?, ?)",
                            (case_id, kind, actor, encode({**payload, "sim_time": simulated}), timestamp))
        db.execute("UPDATE cases SET updated_at=? WHERE id=?", (timestamp, case_id))
        return cursor.lastrowid

    def event(self, case_id, kind, actor, payload):
        with self.connect(write=True) as db:
            self.require(db, case_id)
            event_id = self._event(db, case_id, kind, actor, payload)
        self.render(case_id)
        return event_id

    def add_item(self, case_id, kind, payload, *, source, actor="agent", status="proposed",
                 supersedes=None, artifact=None):
        if kind not in ITEM_KINDS or not source.strip():
            raise ValueError("Provide a supported item kind and a source.")
        with self.connect(write=True) as db:
            self.require(db, case_id)
            if supersedes is not None:
                previous = db.execute("SELECT * FROM case_items WHERE id=? AND case_id=? AND kind=?",
                                      (supersedes, case_id, kind)).fetchone()
                if previous is None:
                    raise ValueError("The superseded item must belong to this case and have the same kind.")
                if previous["status"] == "agreed" and kind in ("decision", "requirement"):
                    raise ValueError("Agreed decisions and requirements need an authorised resolution.")
                if db.execute("SELECT 1 FROM case_items WHERE supersedes_id=?", (supersedes,)).fetchone():
                    raise ValueError("The item already has a successor.")
            if artifact is not None and not db.execute("SELECT 1 FROM artifacts WHERE id=? AND case_id=?",
                                                        (artifact, case_id)).fetchone():
                raise ValueError("The artifact must belong to this case.")
            cursor = db.execute("""
                INSERT INTO case_items (case_id, kind, payload, status, source, artifact_id, supersedes_id, created_by, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (case_id, kind, encode(payload), status, source, artifact, supersedes, actor, now()))
            item_id = cursor.lastrowid
            self._event(db, case_id, "item_added", actor, {"id": item_id, "kind": kind, "supersedes": supersedes})
        self.render(case_id)
        return item_id

    def add_artifact(self, case_id, content):
        directory = case_directory(self.root, case_id) / "artifacts"
        if directory.resolve() != directory:
            raise ValueError("Artifact directory must stay within the case.")
        filename = uuid4().hex + ".txt"
        path = directory / filename
        with self.connect(write=True) as db:
            self.require(db, case_id)
            atomic_write(path, content)
            cursor = db.execute("INSERT INTO artifacts (case_id, filename, created_at) VALUES (?, ?, ?)",
                                (case_id, filename, now()))
            artifact_id = cursor.lastrowid
            self._event(db, case_id, "artifact_added", "operator", {"artifact_id": artifact_id})
        self.render(case_id)
        return artifact_id

    def message(self, case_id, role, actor, text, *, waiting=False):
        with self.connect(write=True) as db:
            self.require(db, case_id)
            cursor = db.execute("""
                INSERT INTO messages (case_id, role, author_id, text, created_at) VALUES (?, ?, ?, ?, ?)
                """, (case_id, role, actor, text, now()))
            if role == "user" or waiting:
                db.execute("UPDATE cases SET status=?, waiting_on=? WHERE id=?",
                           ("waiting" if waiting else "active", "user" if waiting else None, case_id))
            self._event(db, case_id, "message", actor, {"id": cursor.lastrowid, "role": role, "text": text})
        self.render(case_id)

    def recent_messages(self, case_id, limit=12):
        with self.connect() as db:
            self.require(db, case_id)
            rows = list(db.execute("""
                SELECT role, text FROM messages WHERE case_id=? ORDER BY id DESC LIMIT ?
                """, (case_id, limit)))
        return [dict(row) for row in reversed(rows)]

    def classify(self, case_id, classification):
        if not classification["reasoning"].strip():
            raise ValueError("Provide a reason for the classification.")
        with self.connect(write=True) as db:
            case = self.require(db, case_id)
            old = json.loads(case["classification"] or "{}")
            db.execute("UPDATE cases SET classification=? WHERE id=?", (encode(classification), case_id))
            event = "classified"
            if old:
                event = "reclassified" if old["type"] != classification["type"] else "classification_updated"
            self._event(db, case_id, event, "agent", classification)
        self.render(case_id)

    def set_problem(self, case_id, text):
        if not text.strip():
            raise ValueError("Provide a problem statement.")
        with self.connect(write=True) as db:
            self.require(db, case_id)
            db.execute("UPDATE cases SET problem=? WHERE id=?", (text.strip(), case_id))
            self._event(db, case_id, "problem_updated", "agent", {"text": text.strip()})
        self.render(case_id)

    def start_run(self, case_id, text):
        if not text.strip() or len(text.encode("utf-8")) > 3000:
            raise ValueError("Enter a requester message within the 3,000-byte intake limit.")
        run_id = uuid4().hex
        with self.connect(write=True) as db:
            case = self.require(db, case_id)
            if case["phase"] != "intake" or case["status"] in ("closed", "escalated"):
                raise ValueError("This case is not available for intake.")
            if db.execute("SELECT 1 FROM runs WHERE case_id=? AND status='running'", (case_id,)).fetchone():
                raise ValueError("The case already has an active intake run.")
            actor = case["requester_id"]
            timestamp = now()
            message = db.execute("""
                INSERT INTO messages (case_id, role, author_id, text, created_at) VALUES (?, 'user', ?, ?, ?)
                """, (case_id, actor, text, timestamp)).lastrowid
            trigger = self._event(db, case_id, "message", actor, {"id": message, "role": "user", "text": text})
            db.execute("UPDATE cases SET status='active', waiting_on=NULL WHERE id=?", (case_id,))
            db.execute("INSERT INTO runs (id, case_id, trigger_event, status, started_at) VALUES (?, ?, ?, 'running', ?)",
                       (run_id, case_id, trigger, timestamp))
        return run_id

    def finish_run(self, case_id, run_id, state, reason, steps):
        with self.connect(write=True) as db:
            db.execute("UPDATE runs SET status=?, reason=?, steps=?, ended_at=? WHERE id=? AND case_id=?",
                       (state, reason, steps, now(), run_id, case_id))
            if state in ("escalated", "budget_exceeded"):
                db.execute("UPDATE cases SET status='escalated', waiting_on=NULL WHERE id=?", (case_id,))
            self._event(db, case_id, "run_finished", "engine",
                        {"run_id": run_id, "status": state, "reason": reason, "steps": steps})
        self.render(case_id)

    def timeline(self, case_id):
        with self.connect() as db:
            self.require(db, case_id)
            return [{**dict(row), "payload": json.loads(row["payload"])} for row in
                    db.execute("SELECT * FROM events WHERE case_id=? ORDER BY id", (case_id,))]

    def render(self, case_id, *, compact=False):
        # Serialise view writes and reload from SQLite so a delayed render cannot overwrite newer state.
        with self.connect(write=not compact) as db:
            case = dict(self.require(db, case_id))
            case["cost_nanos"] = db.execute("SELECT COALESCE(SUM(cost_nanos), 0) FROM llm_calls WHERE case_id=?",
                                            (case_id,)).fetchone()[0]
            items = list(db.execute("""
                SELECT i.*, a.filename AS artifact_path FROM case_items i
                LEFT JOIN artifacts a ON a.id=i.artifact_id WHERE i.case_id=? ORDER BY i.id
                """, (case_id,)))
            artifacts = list(db.execute("SELECT * FROM artifacts WHERE case_id=? ORDER BY id", (case_id,)))
            history = list(db.execute("""
                SELECT * FROM events WHERE case_id=? AND type IN ('classified', 'reclassified') ORDER BY id
                """, (case_id,)))
            case["related"] = [
                f"Approval {row['id']} · {row['kind']} · {row['required_role']}"
                for row in db.execute("SELECT * FROM approvals WHERE case_id=? AND status='pending'", (case_id,))
            ]
            prd = db.execute("SELECT version,digest,status FROM prd_versions WHERE case_id=? ORDER BY version DESC LIMIT 1",
                             (case_id,)).fetchone()
            if prd:
                case["related"].append(f"PRD v{prd['version']} · {prd['status']} · digest {prd['digest']}")
            case["related"].extend(f"PR {row['id']} · {row['status']} · commit {row['commit_sha']}"
                                   for row in db.execute("SELECT * FROM prs WHERE case_id=? ORDER BY id DESC LIMIT 3",
                                                         (case_id,)))
            case["related"].extend(f"Ticket {row['id']} · {row['status']} · {row['title']}"
                                   for row in db.execute("SELECT * FROM tickets WHERE case_id=? ORDER BY id DESC LIMIT 8",
                                                         (case_id,)))
            content = render_case(case, items, artifacts, history, compact=compact)
            if compact:
                return content
            path = case_directory(self.root, case_id) / "case.md"
            if path.is_symlink() or not path.is_file() or path.read_text(encoding="utf-8") != content:
                atomic_write(path, content)
        return content
