from .registry import TEXT, Tool, arguments
from backend.engine.transitions import transition


def tools(workflow, playbook, actor):
    def propose(cases, case_id, args):
        if not transition(workflow, case_id, actor, playbook, args["target"], args["reason"]):
            raise ValueError("Transition conditions were not met.")
        return {"phase": args["target"], "stop_reason": "phase transitioned"}

    def schedule(cases, case_id, args):
        followup, due = workflow.schedule(case_id, args["hours"], args["reason"])
        return {"followup_id": followup, "due_at": due, "stop_reason": "waiting for timer"}

    def escalate(cases, case_id, args):
        with cases.connect(write=True) as db:
            cases.require(db, case_id)
            db.execute("UPDATE cases SET status='escalated', waiting_on=NULL WHERE id=?", (case_id,))
            cases._event(db, case_id, "escalated", actor, args)
        cases.render(case_id)
        return {"status": "escalated", "stop_reason": "case escalated"}

    return {
        "propose_transition": Tool("Propose a configured transition after its evidence conditions are met.",
                                   arguments({"target": TEXT, "reason": TEXT}), propose, ends_run=True),
        "schedule_followup": Tool("Pause for a simulated follow-up after the specified number of hours.",
                                  arguments({"hours": {"type": "integer", "minimum": 1, "maximum": 8760},
                                             "reason": TEXT}), schedule, ends_run=True),
        "escalate": Tool("Escalate with facts, attempts, outstanding risks and a suggested owner.",
                         arguments({"reason": TEXT, "evidence": TEXT, "owner": TEXT}), escalate, ends_run=True),
    }
