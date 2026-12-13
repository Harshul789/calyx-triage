from datetime import datetime, timedelta

from backend.memory.cases import now
from .cycles import restart_phase


def reminder(db, case_id, purpose, hours=48):
    present = db.execute("SELECT 1 FROM followups WHERE case_id=? AND reason=? AND status='pending'",
                         (case_id, purpose)).fetchone()
    if not present:
        current = datetime.fromisoformat(db.execute('SELECT "current_time" FROM clock').fetchone()[0])
        db.execute("INSERT INTO followups (case_id,due_at,reason) VALUES (?,?,?)",
                   (case_id, (current + timedelta(hours=hours)).isoformat(), purpose))


def notify(db, case_id, recipient, message):
    db.execute("INSERT INTO notifications (case_id,recipient,message,created_at) VALUES (?,?,?,?)",
               (case_id, recipient, message, now()))


def fire_reminder(db, cases, row):
    kind, separator, target = row["reason"].partition(":")
    if not separator or kind not in ("approval", "ticket") or not target.isdigit():
        return False
    if kind == "approval":
        approval = db.execute("SELECT * FROM approvals WHERE id=? AND status='pending'", (target,)).fetchone()
        if approval:
            recipients = [user["id"] for user in db.execute("SELECT id FROM users WHERE role=?",
                                                           (approval["required_role"],))]
            message = f"Approval {target} is waiting for your decision."
        else:
            return True
    else:
        ticket = db.execute("SELECT * FROM tickets WHERE id=? AND status='blocked'", (target,)).fetchone()
        if ticket:
            recipients = [ticket["assignee"]]
            message = f"Ticket {target} is still blocked. {ticket['blocker']}"
        else:
            return True
    for recipient in recipients:
        notify(db, row["case_id"], recipient, message)
    cases._event(db, row["case_id"], "reminder_sent", "engine", {"message": message, "recipients": recipients})
    return True


def update_ticket(workflow, ticket_id, actor, status, blocker=""):
    if status not in ("todo", "in_progress", "blocked", "done") or status == "blocked" and not blocker.strip():
        raise ValueError("Choose a supported status and give a reason when blocking a ticket.")
    cases = workflow.cases
    with cases.connect(write=True) as db:
        if workflow.role(db, actor) not in ("engineer", "product_owner", "admin"):
            raise ValueError("Only Engineer, Product Owner or Admin can update a ticket.")
        row = db.execute("SELECT * FROM tickets WHERE id=?", (ticket_id,)).fetchone()
        if not row:
            raise ValueError("Unknown ticket.")
        case_id = row["case_id"]
        if status == row["status"] and (row["blocker"] or "") == blocker:
            return {"id": ticket_id, "status": status}
        case = cases.require(db, case_id)
        db.execute("UPDATE tickets SET status=?,blocker=? WHERE id=?", (status, blocker if status == "blocked" else None, ticket_id))
        event = cases._event(db, case_id, "ticket_updated", actor, {"ticket": ticket_id, "status": status, "blocker": blocker})
        notify(db, case_id, case["requester_id"], f"Ticket {ticket_id} is {status.replace('_', ' ')}.")
        if status == "blocked":
            reminder(db, case_id, f"ticket:{ticket_id}")
        if status == "done" and not db.execute("SELECT 1 FROM tickets WHERE case_id=? AND status!='done'",
                                               (case_id,)).fetchone():
            event = cases._event(db, case_id, "delivery_ready", "engine", {"ticket_id": ticket_id})
        if case["phase"] == "delivery_tracking" and case["status"] == "active":
            workflow.enqueue(db, case_id, event)
    cases.render(case_id)
    return {"id": ticket_id, "status": status}


def reopen(workflow, case_id, actor, detail):
    if not detail.strip():
        raise ValueError("Describe the issue that persists.")
    cases = workflow.cases
    with cases.connect(write=True) as db:
        case = cases.require(db, case_id)
        role = workflow.case_role(db, case, actor)
        if actor != case["requester_id"] and role != "admin":
            raise ValueError("Only the requester or an Admin can reopen the case.")
        if case["status"] != "closed":
            raise ValueError("Only a closed case can be reopened.")
        phase = restart_phase(case)
        db.execute("UPDATE cases SET phase=?,status='active',waiting_on=NULL WHERE id=?", (phase, case_id))
        event = cases._event(db, case_id, "case_reopened", actor, {"reason": detail})
        workflow.enqueue(db, case_id, event)
    cases.render(case_id)
    return {"case_id": case_id, "phase": phase}
