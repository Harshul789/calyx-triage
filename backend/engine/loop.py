from collections import Counter
from time import sleep

from backend.llm.client import Exchange
from backend.llm.cost import ModelRequestError
from backend.memory.store import BudgetExceeded
from backend.tools import case_tools, conversation

from .context_builder import ContextLimit, build_request
from .executor import dispatch
from .playbooks import load_intake


def intake(settings, cases, model, case_id, text, registry=None):
    playbook = load_intake(settings)
    registry = {**case_tools.tools(), **conversation.tools()} if registry is None else registry
    run_id = cases.start_run(case_id, text)
    exchanges = []
    denials = 0
    invalid = Counter()
    failures = Counter()
    steps = 0
    messages = []
    state = "done"
    reason = "turn complete"
    first = None
    try:
        while steps < settings.max_steps:
            request = build_request(settings, cases, case_id, playbook, registry, exchanges,
                                    system=first.system if first else None, messages=first.messages if first else None)
            if first is None:
                first = request
            for attempt in range(4):
                if steps >= settings.max_steps:
                    raise BudgetExceeded("The intake run reached its step cap during model retries.")
                steps += 1
                try:
                    reply, cost, call_id = model.generate(request, phase="intake", case_id=case_id, run_id=run_id)
                    break
                except ModelRequestError as error:
                    cases.event(case_id, "llm_call_failed", "engine", {
                        "call_id": error.call_id, "run_id": run_id, "reason": str(error), "attempt": attempt + 1,
                    })
                    if not error.transient or attempt == 3:
                        raise
                    if steps < settings.max_steps:
                        sleep(2 ** attempt)
            cases.event(case_id, "llm_call", "engine", {
                "call_id": call_id, "run_id": run_id, "model": reply.model, "estimated_usd": cost / 1e9,
            })
            if not reply.calls:
                if reply.text.strip():
                    cases.message(case_id, "agent", "agent", reply.text.strip())
                    messages.append(reply.text.strip())
                else:
                    state, reason = "failed", "Gemini returned no intake response."
                break
            results = []
            should_stop = False
            for call in reply.calls:
                if failures[call.name] >= 2:
                    outcome, result, ends = "blocked", {"error": "Tool failed twice and is blocked for this run."}, False
                    cases.event(case_id, "tool_blocked", "engine", {"tool": call.name})
                else:
                    outcome, result, ends = dispatch(cases, case_id, call, registry, playbook)
                results.append({"name": call.name, "id": call.call_id, "result": result})
                if outcome == "policy_denied":
                    denials += 1
                    if denials >= 3:
                        state, reason, should_stop = "escalated", "Three policy denials in one run.", True
                elif outcome == "tool_args_invalid":
                    invalid[call.name] += 1
                    if invalid[call.name] >= 3:
                        state, reason, should_stop = "escalated", "Tool arguments failed after two corrections.", True
                elif outcome == "tool_error":
                    failures[call.name] += 1
                elif outcome == "allowed":
                    invalid.pop(call.name, None)
                if "message" in result:
                    messages.append(result["message"])
                if ends:
                    reason, should_stop = "waiting for requester", True
                if should_stop:
                    break
            if should_stop:
                break
            exchanges.append(Exchange(reply, results))
        else:
            state, reason = "budget_exceeded", "The intake run reached its step cap."
    except (BudgetExceeded, ContextLimit) as error:
        state, reason = "budget_exceeded", str(error)
    except RuntimeError as error:
        state, reason = "failed", str(error)
    except Exception as error:
        state, reason = "failed", f"Intake stopped ({type(error).__name__})."
        raise
    finally:
        cases.finish_run(case_id, run_id, state, reason, steps)
    return {"case_id": case_id, "run_id": run_id, "status": state,
            "reason": reason, "steps": steps, "messages": messages}
