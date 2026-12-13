import json
from backend.runtime.ownership import notify
from backend.runtime.learning import close_reflection


TARGETS = {
    "bug": "bug_investigation", "configuration": "config_change", "feature": "prd_discovery",
    "enhancement": "prd_discovery", "duplicate": "duplicate", "not_a_bug": "not_a_bug",
}


def condition_met(db, case, target, condition):
    case_id = case["id"]
    if condition == "classification_matches":
        matches = TARGETS.get(json.loads(case["classification"] or "{}").get("type")) == target
        if not matches or target != "not_a_bug":
            return matches
        return bool(db.execute("""
            SELECT 1 FROM events, json_each(events.payload, '$.result.matches') AS match
            WHERE events.case_id=? AND events.type='tool_result' AND json_extract(events.payload, '$.tool')='search_knowledge'
            AND json_extract(match.value, '$.authority')='sources'
            """, (case_id,)).fetchone())
    if condition == "supported_hypothesis":
        return bool(db.execute("""
            SELECT 1 FROM case_items i WHERE i.case_id=? AND i.kind='hypothesis' AND i.status='supported'
            AND NOT EXISTS(SELECT 1 FROM case_items n WHERE n.supersedes_id=i.id)
            """, (case_id,)).fetchone())
    if condition == "validation_passed":
        return bool(db.execute("""
            SELECT 1 FROM events WHERE case_id=? AND type='validation_passed' AND id > COALESCE(
                (SELECT MAX(id) FROM events WHERE case_id=? AND type IN ('case_reopened','validation_failed')),0)
            """, (case_id, case_id)).fetchone())
    if condition in ("ready_for_review", "approved", "delivery_ready", "fix_failed", "duplicate_linked"):
        return bool(db.execute("SELECT 1 FROM events WHERE case_id=? AND type=?",
                               (case_id, condition)).fetchone())
    return condition == "allowed"


def transition(workflow, case_id, actor, playbook, target, reason):
    cases = workflow.cases
    with cases.connect(write=True) as db:
        case = cases.require(db, case_id)
        workflow.case_role(db, case, actor)
        condition = playbook.transitions.get(target)
        valid = case["phase"] == playbook.name and bool(condition and condition_met(db, case, target, condition))
        if not valid:
            cases._event(db, case_id, "transition_refused", actor, {"from": case["phase"], "to": target, "reason": reason,
                                                                  "condition": condition})
        else:
            status = "closed" if target == "closed" else "active"
            db.execute("UPDATE cases SET phase=?,status=?,waiting_on=NULL WHERE id=?", (target, status, case_id))
            event = cases._event(db, case_id, "transition", actor, {"from": case["phase"], "to": target, "reason": reason})
            notify(db, case_id, case["requester_id"], f"Case moved to {target.replace('_', ' ')}. {reason}")
            if status == "active":
                workflow.enqueue(db, case_id, event)
            else:
                close_reflection(db, cases, case_id)
    cases.render(case_id)
    return valid
