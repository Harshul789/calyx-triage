from .policy import check_tool


def dispatch(cases, case_id, call, registry, playbook, *, workflow=None, actor=None, approved=False):
    role = "requester"
    if workflow:
        with cases.connect() as db:
            role = workflow.case_role(db, cases.require(db, case_id), actor)
    decision = check_tool(call, registry, playbook, role=role, cases=cases, case_id=case_id, approved=approved)
    if decision.outcome == "approval_required" and workflow:
        approval = workflow.request_approval(case_id, actor, call.name, registry[call.name].approval_role, call.args)
        return "approval_required", {"approval_id": approval, "reason": decision.reason}, True
    if decision.outcome != "allowed":
        cases.event(case_id, decision.outcome, "policy", {"tool": call.name, "reason": decision.reason})
        permitted = [name for name in playbook.tools if name in registry]
        result = {"error": decision.reason, "outcome": decision.outcome}
        if decision.outcome == "policy_denied":
            result["available_tools"] = permitted
        return decision.outcome, result, False
    tool = registry[call.name]
    cases.event(case_id, "tool_call", "agent", {"tool": call.name, "arguments": call.args})
    try:
        result = tool.handler(cases, case_id, call.args)
    except ValueError as error:
        result = {"error": str(error)}
        cases.event(case_id, "tool_result", "engine", {"tool": call.name, "result": result})
        return "tool_error", result, False
    cases.event(case_id, "tool_result", "engine", {"tool": call.name, "result": result})
    return "allowed", result, tool.ends_run
