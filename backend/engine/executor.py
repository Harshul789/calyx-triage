from .policy import check_tool


def dispatch(cases, case_id, call, registry, playbook):
    decision = check_tool(call, registry, playbook)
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
