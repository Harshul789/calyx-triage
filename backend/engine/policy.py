from dataclasses import dataclass

from jsonschema import Draft202012Validator


@dataclass(frozen=True)
class Decision:
    outcome: str
    reason: str = ""


def check_tool(call, registry, playbook, *, role="requester", cases=None, case_id=None, approved=False):
    tool = registry.get(call.name)
    if tool is None:
        return Decision("policy_denied", "Unknown tool.")
    if call.name not in playbook.tools:
        return Decision("policy_denied", "Tool is not allowed by the active playbook.")
    error = next(Draft202012Validator(tool.schema).iter_errors(call.args), None)
    if error is not None:
        field = ".".join(str(part) for part in error.absolute_path) or "arguments"
        return Decision("tool_args_invalid", f"{field}: {error.message[:220]}")
    if tool.check:
        note = tool.check(call.args)
        if note:
            return Decision("tool_args_invalid", note)
    if role != "admin" and role not in tool.allowed_roles:
        return Decision("policy_denied", f"The {role} role cannot use this tool.")
    if tool.invariant:
        reason = tool.invariant(cases, case_id, call.args)
        if reason:
            return Decision("policy_denied", reason)
    if tool.needs_approval and not approved:
        return Decision("approval_required", f"Requires {tool.approval_role} approval.")
    return Decision("allowed")
