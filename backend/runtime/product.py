from hashlib import sha256
from difflib import unified_diff
import json

from backend.memory.cases import encode, now


SECTIONS = ("problem", "users", "goals", "non_goals", "requirements", "edge_cases", "acceptance_criteria",
            "metrics", "dependencies", "alternatives", "open_questions")


def markdown(sections):
    return "# Product requirements\n\n" + "\n\n".join(
        f"## {section.replace('_', ' ').title()}\n{sections.get(section, '')}" for section in SECTIONS
    ) + "\n"


class ProductWork:
    def __init__(self, workflow):
        self.workflow = workflow
        self.cases = workflow.cases

    @staticmethod
    def current_requirement(db, case_id, key):
        return db.execute("""
            SELECT i.* FROM case_items i WHERE i.case_id=? AND i.kind='requirement'
            AND json_extract(i.payload,'$.key')=? AND NOT EXISTS (
                SELECT 1 FROM case_items next WHERE next.supersedes_id=i.id
            )
            ORDER BY i.id DESC LIMIT 1
            """, (case_id, key)).fetchone()

    def invite(self, case_id, actor, stakeholder):
        with self.cases.connect(write=True) as db:
            case = self.cases.require(db, case_id)
            role = self.workflow.case_role(db, case, actor)
            self.workflow.role(db, stakeholder)
            if role not in ("admin", "product_owner") and actor != case["requester_id"]:
                raise ValueError("Only the case owner or Product Owner can add a stakeholder.")
            db.execute("INSERT OR IGNORE INTO case_stakeholders VALUES (?,?)", (case_id, stakeholder))
            self.cases._event(db, case_id, "stakeholder_invited", actor, {"stakeholder": stakeholder})
        self.cases.render(case_id)

    def agree(self, case_id, actor, key):
        with self.cases.connect(write=True) as db:
            if self.workflow.role(db, actor) not in ("admin", "product_owner"):
                raise ValueError("The Product Owner must agree the requirement.")
            old = self.current_requirement(db, case_id, key)
            if not old or old["status"] != "proposed":
                raise ValueError("A proposed requirement is required.")
            new_id = db.execute("""
                INSERT INTO case_items (case_id,kind,payload,status,source,supersedes_id,created_by,created_at)
                VALUES (?,'requirement',?,'agreed','Product Owner agreement',?,?,?)
                """, (case_id, old["payload"], old["id"], actor, now())).lastrowid
            self.cases._event(db, case_id, "requirement_agreed", actor, {"id": new_id, "key": key})
        self.cases.render(case_id)
        return new_id

    def set_requirement(self, case_id, actor, key, text, owner):
        with self.cases.connect(write=True) as db:
            case = self.cases.require(db, case_id)
            self.workflow.case_role(db, case, actor)
            if not db.execute("SELECT 1 FROM users WHERE id=?", (owner,)).fetchone():
                raise ValueError("Choose a seeded owner.")
            previous = self.current_requirement(db, case_id, key)
            if previous and json.loads(previous["payload"])["text"] == text:
                return {"id": previous["id"], "status": previous["status"]}
            if previous and previous["status"] == "agreed":
                raise ValueError("An agreed requirement can only change through conflict resolution.")
            requirement = db.execute("""
                INSERT INTO case_items (case_id, kind, payload, status, source, supersedes_id, created_by, created_at)
                VALUES (?, 'requirement', ?, 'proposed', 'stakeholder input', ?, ?, ?)
                """, (case_id, encode({"key": key, "text": text, "owner": owner}), previous["id"] if previous else None,
                      actor, now())).lastrowid
            self.cases._event(db, case_id, "requirement_proposed", actor, {"id": requirement, "key": key})
        self.cases.render(case_id)
        return {"id": requirement, "status": "proposed"}

    def raise_conflict(self, case_id, actor, key, alternative, stakeholder):
        with self.cases.connect(write=True) as db:
            case = self.cases.require(db, case_id)
            self.workflow.case_role(db, case, actor)
            self.workflow.role(db, stakeholder)
            old = self.current_requirement(db, case_id, key)
            if not old or json.loads(old["payload"])["text"] == alternative:
                raise ValueError("A conflict needs an existing requirement and a different proposed position.")
            existing = db.execute("SELECT id FROM conflicts WHERE case_id=? AND requirement_id=? AND status='open'",
                                  (case_id, old["id"])).fetchone()
            if existing:
                return {"conflict_id": existing["id"]}
            conflict = db.execute("""
                INSERT INTO conflicts (case_id,requirement_id,alternative,stakeholder,created_at) VALUES (?,?,?,?,?)
                """, (case_id, old["id"], alternative, stakeholder, now())).lastrowid
            for recipient in {old["created_by"], case["requester_id"], stakeholder, "product-owner"}:
                if db.execute("SELECT 1 FROM users WHERE id=?", (recipient,)).fetchone():
                    db.execute("INSERT INTO notifications (case_id,recipient,message,created_at) VALUES (?,?,?,?)",
                               (case_id, recipient, f"Conflict {conflict} needs a decision on requirement {key}.", now()))
            self.cases._event(db, case_id, "requirement_conflict", actor, {
                "conflict_id": conflict, "requirement": key, "existing": json.loads(old["payload"])["text"],
                "alternative": alternative, "stakeholder": stakeholder,
            })
            db.execute("UPDATE cases SET status='waiting',waiting_on='conflict' WHERE id=?", (case_id,))
        self.cases.render(case_id)
        return {"conflict_id": conflict}

    def resolve(self, conflict_id, actor, resolution, reason):
        if not resolution.strip() or not reason.strip():
            raise ValueError("A resolution and reason are required.")
        with self.cases.connect(write=True) as db:
            if self.workflow.role(db, actor) not in ("product_owner", "admin"):
                raise ValueError("Conflict resolution requires the Product Owner role.")
            conflict = db.execute("SELECT * FROM conflicts WHERE id=? AND status='open'", (conflict_id,)).fetchone()
            if not conflict:
                raise ValueError("Unknown or already resolved conflict.")
            case = conflict["case_id"]
            old = db.execute("SELECT * FROM case_items WHERE id=?", (conflict["requirement_id"],)).fetchone()
            payload = json.loads(old["payload"])
            payload.update(text=resolution, resolution_reason=reason)
            new_id = db.execute("""
                INSERT INTO case_items (case_id,kind,payload,status,source,supersedes_id,created_by,created_at)
                VALUES (?,'requirement',?,'agreed','Product Owner resolution',?,?,?)
                """, (case, encode(payload), old["id"], actor, now())).lastrowid
            db.execute("UPDATE conflicts SET status='resolved',resolved_by=?,resolution_id=? WHERE id=?",
                       (actor, new_id, conflict_id))
            event = self.cases._event(db, case, "conflict_resolved", actor,
                                      {"conflict_id": conflict_id, "supersedes": old["id"], "id": new_id, "reason": reason})
            self.workflow.enqueue(db, case, event)
            db.execute("UPDATE cases SET status='active',waiting_on=NULL WHERE id=?", (case,))
        self.cases.render(case)
        return {"case_id": case, "requirement_id": new_id}

    def draft(self, case_id, sections, actor):
        if not sections or set(sections) - set(SECTIONS) or any(not value.strip() for value in sections.values()):
            raise ValueError("Supply named PRD sections containing text.")
        with self.cases.connect(write=True) as db:
            case = self.cases.require(db, case_id)
            self.workflow.case_role(db, case, actor)
            previous = db.execute("SELECT * FROM prd_versions WHERE case_id=? ORDER BY version DESC LIMIT 1", (case_id,)).fetchone()
            merged = {**json.loads(previous["sections"] if previous else "{}"), **sections}
            content = markdown(merged)
            digest = sha256(content.encode()).hexdigest()
            if previous and previous["digest"] == digest:
                return {"version": previous["version"], "digest": digest}
            version = previous["version"] + 1 if previous else 1
            db.execute("""
                INSERT INTO prd_versions (case_id,version,sections,markdown,digest,created_by,created_at)
                VALUES (?,?,?,?,?,?,?)
                """, (case_id, version, encode(merged), content, digest, actor, now()))
            event = "ready_for_review" if set(merged) == set(SECTIONS) else "prd_updated"
            self.cases._event(db, case_id, event, actor, {"version": version, "digest": digest, "sections": sorted(sections)})
        self.cases.render(case_id)
        return {"version": version, "digest": digest, "missing_sections": sorted(set(SECTIONS) - set(merged))}

    def approve(self, case_id, version, digest):
        with self.cases.connect(write=True) as db:
            row = db.execute("SELECT * FROM prd_versions WHERE case_id=? ORDER BY version DESC LIMIT 1", (case_id,)).fetchone()
            if not row or row["version"] != version or row["digest"] != digest:
                raise ValueError("Approval does not match the latest PRD version.")
            if set(json.loads(row["sections"])) != set(SECTIONS):
                raise ValueError("Fill every PRD section before approval.")
            if db.execute("SELECT 1 FROM conflicts WHERE case_id=? AND status='open'", (case_id,)).fetchone():
                raise ValueError("Resolve open requirements conflicts before approving.")
            if row["status"] != "approved":
                db.execute("UPDATE prd_versions SET status='approved' WHERE case_id=? AND version=?", (case_id, version))
                self.cases._event(db, case_id, "approved", "engine", {"version": version, "digest": digest})
        self.cases.render(case_id)
        return {"approved": version}

    def versions(self, case_id):
        with self.cases.connect() as db:
            self.cases.require(db, case_id)
            return [dict(row) for row in db.execute("SELECT * FROM prd_versions WHERE case_id=? ORDER BY version",
                                                    (case_id,))]

    def diff(self, case_id, before, after):
        versions = {row["version"]: row["markdown"] for row in self.versions(case_id)}
        if before not in versions or after not in versions:
            raise ValueError("Unknown PRD version.")
        return "".join(unified_diff(versions[before].splitlines(keepends=True), versions[after].splitlines(keepends=True),
                                    fromfile=f"v{before}", tofile=f"v{after}"))

    def tickets(self, case_id, tickets):
        ids = []
        with self.cases.connect(write=True) as db:
            prd = db.execute("SELECT status FROM prd_versions WHERE case_id=? ORDER BY version DESC LIMIT 1", (case_id,)).fetchone()
            if not prd or prd["status"] != "approved":
                raise ValueError("Tickets require the latest PRD to be approved.")
            for item in tickets:
                self.workflow.role(db, item["assignee"])
                db.execute("""
                    INSERT OR IGNORE INTO tickets (case_id,title,description,assignee,created_at) VALUES (?,?,?,?,?)
                    """, (case_id, item["title"], item["description"], item["assignee"], now()))
                ids.append(db.execute("SELECT id FROM tickets WHERE case_id=? AND title=?",
                                      (case_id, item["title"])).fetchone()[0])
            self.cases._event(db, case_id, "tickets_created", "engine", {"ids": ids})
        self.cases.render(case_id)
        return {"ticket_ids": ids}
