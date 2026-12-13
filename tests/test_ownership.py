from backend.runtime.ownership import reopen, update_ticket
from backend.runtime.validation import confirm
from backend.runtime.workflow import Workflow
from test_intake import setup


def test_approval_reminder_preserves_pending_approval(setup):
    _, cases, case = setup
    workflow = Workflow(cases)
    workflow.request_approval(case, "requester-1", "approve_prd", "product_owner", {"version": 2})
    assert workflow.advance("admin", 47)["fired"] == []
    assert workflow.advance("admin", 1)["fired"] == [case]
    assert workflow.claim(case) is None
    with cases.connect() as db:
        assert cases.require(db, case)["waiting_on"] == "approval"
        assert db.execute("SELECT recipient FROM notifications").fetchone()[0] == "product-owner"


def test_blocker_reminder_delivery_and_reopen_keep_history(setup):
    _, cases, case = setup
    workflow = Workflow(cases)
    with cases.connect(write=True) as db:
        db.execute("""INSERT INTO tickets (case_id,title,description,assignee,created_at)
                      VALUES (?, 'Deliver', 'Work', 'engineer', '2026-12-10')""", (case,))
    update_ticket(workflow, 1, "engineer", "blocked", "Waiting on Finance")
    workflow.advance("admin", 48)
    update_ticket(workflow, 1, "engineer", "done")
    with cases.connect(write=True) as db:
        db.execute("UPDATE cases SET phase='validation' WHERE id=?", (case,))
    confirm(workflow, case, "requester-1", True, "Delivered")
    reopen(workflow, case, "requester-1", "Still broken")
    types = [event["type"] for event in cases.timeline(case)]
    assert {"reminder_sent", "delivery_ready", "validation_passed", "case_reopened"} <= set(types)
    assert workflow.claim(case)["event_type"] == "case_reopened"
