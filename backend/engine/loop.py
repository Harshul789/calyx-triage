from collections import Counter
import json
from time import sleep

from backend.llm.client import Exchange, ToolCall
from backend.llm.cost import ModelRequestError
from backend.memory.store import BudgetExceeded
from backend.tools import case_tools, conversation
from backend.runtime.workflow import Workflow

from .context_builder import ContextLimit, build_request
from .executor import dispatch
from .playbooks import load_playbook


def stop_notice(state, reason):
    """A requester-facing line for a run that ended without the agent saying anything."""
    if state == "failed":
        return f"I hit a problem while working on this and stopped ({reason.rstrip('.')}). It can be retried."
    return (f"I couldn't finish this automatically ({reason.rstrip('.')}), "
            "so I've passed it to the team to pick up.")


def intake(settings, cases, model, case_id, text, registry=None):
    workflow = Workflow(cases)
    workflow.submit(case_id, text)
    return work_one(settings, cases, model, case_id, registry)


def work_one(settings, cases, model, case_id=None, registry=None):
    from backend.tools.workflow_tools import tools as workflow_tools
    from backend.tools.investigation import tools as investigation_tools
    from backend.tools.fixing import tools as fixing_tools
    from backend.tools.product import tools as product_tools
    from backend.tools.knowledge_tools import tools as knowledge_tools

    workflow = Workflow(cases)
    job = workflow.claim(case_id)
    if not job:
        return None
    case_id, run_id = job["case_id"], job["run_id"]
    actor = job["requester_id"] if job["event_type"] != "message" else job["actor"]
    exchanges = []
    denials = 0
    invalid = Counter()
    failures = Counter()
    repeats = Counter()
    steps = 0
    messages = []
    state = "done"
    reason = "turn complete"
    first = None
    try:
        playbook = load_playbook(settings, job["phase"])
        registry = ({**case_tools.tools(), **conversation.tools(), **workflow_tools(workflow, playbook, actor),
                     **investigation_tools(settings), **fixing_tools(settings, workflow, playbook),
                     **product_tools(workflow, actor), **knowledge_tools(settings)}
                    if registry is None else registry)
        approved = workflow.approved_action(job)
        if approved:
            call = ToolCall(approved["tool"], approved["args"])
            outcome, result, _ = dispatch(cases, case_id, call, registry, playbook, workflow=workflow,
                                          actor=approved["actor"], approved=True)
            workflow.mark_approval(approved["id"], outcome == "allowed")
            job["payload"] = {**job["payload"], "execution": result}
            if outcome != "allowed":
                state, reason = "failed", str(result.get("error", "The approved action failed."))
                return {"case_id": case_id, "run_id": run_id, "status": state, "reason": reason,
                        "steps": steps, "messages": messages}
        while settings.max_steps is None or steps < settings.max_steps:
            request = build_request(settings, cases, case_id, playbook, registry, exchanges,
                                    system=first.system if first else None, messages=first.messages if first else None,
                                    trigger=job)
            if first is None:
                first = request
                cases.event(case_id, "agent_context", "engine", {
                    "run_id": run_id, "phase": job["phase"],
                    "sources": ["Workspace policy and product guidance", "Active phase playbook",
                                "Case record", "Recent conversation"],
                })
            for attempt in range(4):
                if settings.max_steps is not None and steps >= settings.max_steps:
                    phase = job["phase"].replace("_", " ")
                    raise BudgetExceeded(f"The {phase} run reached its demo step cap during model retries.")
                steps += 1
                workflow.checkpoint(job, steps)
                try:
                    if workflow.consume_fault("llm"):
                        raise RuntimeError("Injected LLM failure.")
                    reply, cost, call_id = model.generate(request, phase=job["phase"], case_id=case_id, run_id=run_id)
                    break
                except ModelRequestError as error:
                    cases.event(case_id, "llm_call_failed", "engine", {
                        "call_id": error.call_id, "run_id": run_id, "reason": str(error), "attempt": attempt + 1,
                    })
                    if not error.transient or attempt == 3:
                        raise
                    # A failed call produced no model output, so it does not use up a step.
                    steps -= 1
                    # Gemini quotas are per minute: a rate-limited call needs a much longer pause than a blip.
                    sleep(15 * (attempt + 1) if "HTTP 429" in str(error) else 2 ** attempt)
            cases.event(case_id, "llm_call", "engine", {
                "call_id": call_id, "run_id": run_id, "model": reply.model, "estimated_usd": cost / 1e9,
            })
            if reply.thought_summary.strip():
                cases.event(case_id, "thought_summary", "engine", {
                    "call_id": call_id, "model": reply.model, "text": reply.thought_summary.strip()[:2500],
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
            pending = sorted(reply.calls, key=lambda call: bool(
                registry.get(call.name) and (registry[call.name].ends_run or registry[call.name].needs_approval)
            ))
            for index, call in enumerate(pending):
                key = (call.name, json.dumps(call.args, sort_keys=True))
                repeats[key] += 1
                if (repeats[key] >= 3 and call.name in registry and call.name in playbook.tools
                        and failures[call.name] < 2 and invalid[call.name] < 2):
                    cases.event(case_id, "loop_detected", "engine", {"tool": call.name})
                    state, reason, should_stop = "escalated", "Repeated tool call detected.", True
                    break
                if failures[call.name] >= 2:
                    outcome, result, ends = "blocked", {"error": "Tool failed twice and is blocked for this run."}, False
                    cases.event(case_id, "tool_blocked", "engine", {"tool": call.name})
                else:
                    if workflow.consume_fault("slow_tool"):
                        sleep(2)
                    workflow.checkpoint(job, steps)
                    outcome, result, ends = dispatch(cases, case_id, call, registry, playbook,
                                                      workflow=workflow, actor=actor)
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
                    reason = ("waiting for approval" if outcome == "approval_required"
                              else result.get("stop_reason", "waiting for requester"))
                    should_stop = True
                if should_stop:
                    if ends:
                        for skipped in pending[index + 1:]:
                            cases.event(case_id, "tool_skipped", "engine", {
                                "tool": skipped.name, "reason": "Another action already ended this turn.",
                            })
                    break
            if should_stop:
                break
            result_by_call = {id(call): result for call, result in zip(pending, results, strict=True)}
            exchanges.append(Exchange(reply, [result_by_call[id(call)] for call in reply.calls]))
        else:
            phase = job["phase"].replace("_", " ")
            state, reason = "budget_exceeded", f"The {phase} run reached its demo step cap."
    except (BudgetExceeded, ContextLimit) as error:
        state, reason = "budget_exceeded", str(error)
    except (RuntimeError, ValueError) as error:
        state, reason = "failed", str(error)
    except Exception as error:
        state, reason = "failed", f"Intake stopped ({type(error).__name__})."
        raise
    finally:
        if state != "done" and not messages:
            try:
                cases.message(case_id, "agent", "agent", stop_notice(state, reason))
            except Exception:
                pass  # never let the notice hide the run result
        workflow.finish(job, state, reason, steps)
    return {"case_id": case_id, "run_id": run_id, "status": state,
            "reason": reason, "steps": steps, "messages": messages}
