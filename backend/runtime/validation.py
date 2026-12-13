import json

from backend.connectors.sandbox import Sandbox
from backend.runtime.learning import close_reflection
from .cycles import restart_phase


def check_reproduction(settings, cases, case_id, path, params, field, expected):
    response = Sandbox(settings.runtime / "sandbox").call(path, params)
    value = response["body"]
    found = response["status"] == 200
    for part in field.split("."):
        if not part:
            continue
        if isinstance(value, dict) and part in value:
            value = value[part]
        elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
            value = value[int(part)]
        else:
            found = False
            break
    expected_value = json.loads(expected)
    matches = found and value == expected_value
    cases.event(case_id, "reproduction_checked", "engine", {
        "path": path, "params": params, "field": field, "expected": expected_value,
        "observed": value if found else None, "passed": matches,
    })
    return {"passed": matches, "observed": value if found else None}


def confirm(workflow, case_id, actor, accepted, detail):
    cases = workflow.cases
    with cases.connect(write=True) as db:
        case = cases.require(db, case_id)
        role = workflow.case_role(db, case, actor)
        if actor != case["requester_id"] and role != "admin":
            raise ValueError("Only the requester or an Admin can confirm validation.")
        if case["phase"] != "validation":
            raise ValueError("The case has not reached validation.")
        case_type = json.loads(case["classification"] or "{}").get("type")
        if accepted and case_type == "bug":
            check = db.execute("""
                SELECT payload FROM events WHERE case_id=? AND type='reproduction_checked' AND id > COALESCE(
                  (SELECT MAX(id) FROM events WHERE case_id=? AND type IN
                    ('validation_failed','case_reopened','approved','delivery_ready')), 0
                ) ORDER BY id DESC LIMIT 1
                """, (case_id, case_id)).fetchone()
            if not check or not json.loads(check["payload"])["passed"]:
                raise ValueError("A bug needs a passing post-deploy reproduction check.")
        event = cases._event(db, case_id, "validation_passed" if accepted else "validation_failed",
                             actor, {"comment": detail})
        db.execute("UPDATE cases SET phase=?,status=?,waiting_on=NULL WHERE id=?",
                   ("closed" if accepted else restart_phase(case), "closed" if accepted else "active", case_id))
        if not accepted:
            workflow.enqueue(db, case_id, event)
        else:
            close_reflection(db, cases, case_id)
    cases.render(case_id)
    return {"case_id": case_id, "accepted": accepted}
