import logging
import sqlite3
from subprocess import TimeoutExpired

from .policy import check_tool


log = logging.getLogger(__name__)


def dispatch(cases, case_id, call, registry, playbook, *, workflow=None, actor=None, approved=False):
    role = "requester"
    if workflow:
        with cases.connect() as db:
            role = workflow.case_role(db, cases.require(db, case_id), actor)
    decision = check_tool(call, registry, playbook, role=role, cases=cases, case_id=case_id, approved=approved)
    requires_approval = decision.outcome == "approval_required" and workflow is not None
    if decision.outcome != "allowed" and not requires_approval:
        cases.event(case_id, decision.outcome, "policy", {"tool": call.name, "reason": decision.reason})
        permitted = [name for name in playbook.tools if name in registry]
        result = {"error": decision.reason, "outcome": decision.outcome}
        if decision.outcome == "policy_denied":
            result["available_tools"] = permitted
        return decision.outcome, result, False
    tool = registry[call.name]
    cases.event(case_id, "tool_call", "agent", {"tool": call.name, "arguments": call.args})
    try:
        if requires_approval:
            approval = workflow.request_approval(case_id, actor, call.name, tool.approval_role, call.args)
            return "approval_required", {"approval_id": approval, "reason": decision.reason}, True
        result = tool.handler(cases, case_id, call.args)
    except ValueError as error:
        result = {"error": str(error)}
    except TimeoutExpired:
        result = {"error": "The tool command timed out."}
    except sqlite3.OperationalError:
        result = {"error": "The workspace database could not complete the tool operation. Retry if it is busy."}
    except OSError:
        result = {"error": "The tool could not complete its file or process operation."}
    except Exception as error:
        log.warning("Tool %s raised %s", call.name, type(error).__name__)
        result = {"error": f"The tool failed unexpectedly ({type(error).__name__})."}
    else:
        cases.event(case_id, "tool_result", "engine", {"tool": call.name, "result": result})
        return "allowed", result, tool.ends_run
    cases.event(case_id, "tool_result", "engine", {"tool": call.name, "result": result})
    return "tool_error", result, False
