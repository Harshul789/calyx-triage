import json
from backend.runtime.ownership import notify
from backend.runtime.learning import close_reflection
from backend.runtime.cycles import RESTART_PHASES, cycle_start, latest_event


def condition_met(db, case, target, condition):
    case_id = case["id"]
    boundary = cycle_start(db, case_id)
    category = json.loads(case["classification"] or "{}").get("type")
    if target == "not_a_bug":
        if category != "not_a_bug" or not db.execute("""
            SELECT 1 FROM events, json_each(events.payload, '$.result.matches') AS match
            WHERE events.case_id=? AND events.id>? AND events.type='tool_result'
              AND json_extract(events.payload, '$.tool')='search_knowledge'
              AND json_extract(match.value, '$.authority')='sources'
            """, (case_id, boundary)).fetchone():
            return False
    if condition == "classification_matches":
        return RESTART_PHASES.get(category) == target
    if condition == "supported_hypothesis":
        fresh_since = max(boundary, latest_event(db, case_id, "fix_failed"))
        return bool(db.execute("""
            SELECT 1 FROM case_items i JOIN events e ON e.case_id=i.case_id
              AND e.type='item_added' AND json_extract(e.payload, '$.id')=i.id
            WHERE i.case_id=? AND i.kind='hypothesis' AND i.status='supported' AND e.id>?
            AND NOT EXISTS(SELECT 1 FROM case_items n WHERE n.supersedes_id=i.id)
            """, (case_id, fresh_since)).fetchone())
    if condition in ("validation_passed", "ready_for_review", "approved", "delivery_ready", "fix_failed", "duplicate_linked"):
        if condition in ("ready_for_review", "approved", "delivery_ready", "fix_failed") and category in ("bug", "enhancement"):
            boundary = max(boundary, latest_event(db, case_id, "fix_attempt_started"))
        return latest_event(db, case_id, condition) > boundary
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
