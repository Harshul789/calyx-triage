from .registry import TEXT, Tool, arguments
from backend.engine.transitions import transition


def tools(workflow, playbook, actor):
    def propose(cases, case_id, args):
        if not transition(workflow, case_id, actor, playbook, args["target"], args["reason"]):
            raise ValueError("Transition conditions were not met.")
        # Tell the requester the case moved on, so the chat never goes quiet between phases.
        note = f"Moving this to {args['target'].replace('_', ' ')}. {args['reason'].strip()}"
        cases.message(case_id, "agent", "agent", note)
        return {"phase": args["target"], "stop_reason": "phase transitioned", "message": note}

    def schedule(cases, case_id, args):
        followup, due = workflow.schedule(case_id, args["hours"], args["reason"])
        return {"followup_id": followup, "due_at": due, "stop_reason": "waiting for timer"}

    def escalate(cases, case_id, args):
        with cases.connect(write=True) as db:
            cases.require(db, case_id)
            db.execute("UPDATE cases SET status='escalated', waiting_on=NULL WHERE id=?", (case_id,))
            cases._event(db, case_id, "escalated", actor, args)
        note = (f"I couldn't take this further automatically, so I've handed it to {args['owner'].strip()}. "
                f"{args['reason'].strip()}")
        cases.message(case_id, "agent", "agent", note)
        return {"status": "escalated", "stop_reason": "case escalated", "message": note}

    targets = sorted(playbook.transitions)
    target = {"type": "string", "enum": targets} if targets else TEXT
    conditions = "; ".join(f"{name} when {condition.replace('_', ' ')}" for name, condition in sorted(playbook.transitions.items()))
    return {
        "propose_transition": Tool("Move the case to the next phase once its condition is met"
                                   + (f" ({conditions})." if conditions else "."),
                                   arguments({"target": target, "reason": {**TEXT, "description": "One plain sentence for the requester explaining what happens next."}}),
                                   propose, ends_run=True),
        "schedule_followup": Tool("Pause for a simulated follow-up after the specified number of hours.",
                                  arguments({"hours": {"type": "integer", "minimum": 1, "maximum": 8760},
                                             "reason": TEXT}), schedule, ends_run=True),
        "escalate": Tool("Escalate to a human owner only when the workflow cannot continue: conflicting decisions, "
                         "repeated failed fixes, or missing access. Give facts, attempts, risks and a suggested owner.",
                         arguments({"reason": TEXT, "evidence": TEXT, "owner": TEXT}), escalate, ends_run=True),
    }
