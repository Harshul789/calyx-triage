from dataclasses import replace

import pytest

from backend.engine.loop import work_one
from backend.engine.playbooks import load_intake, load_playbook
from backend.engine.transitions import condition_met, transition
from backend.engine.executor import dispatch
from backend.llm.client import Reply, ToolCall
from backend.runtime.ownership import reopen
from backend.runtime.validation import confirm
from backend.runtime.workflow import Workflow
from backend.tools import case_tools, conversation
from backend.tools.registry import Tool, arguments
from test_intake import Scripted, reply, setup


def test_transitions_use_stored_classification(setup):
    settings, cases, case = setup
    workflow = Workflow(cases)
    playbook = load_intake(settings)
    assert not transition(workflow, case, "requester-1", playbook, "bug_investigation", "Guess")
    cases.classify(case, {"type": "bug", "confidence": .8, "reasoning": "Evidence"})
    assert transition(workflow, case, "requester-1", playbook, "bug_investigation", "Supported")
    job = workflow.claim(case)
    assert (job["phase"], job["event_type"]) == ("bug_investigation", "transition")
    assert workflow.claim(case) is None


def test_expected_behavior_transition_requires_retrieved_policy(setup):
    settings, cases, case = setup
    workflow = Workflow(cases)
    playbook = load_intake(settings)
    cases.classify(case, {"type": "not_a_bug", "confidence": .8, "reasoning": "Expected behavior"})
    assert not transition(workflow, case, "requester-1", playbook, "not_a_bug", "No policy yet")
    cases.event(case, "tool_result", "engine", {"tool": "search_knowledge", "result": {
        "matches": [{"source": "sources/business_rules.md", "authority": "sources"}],
    }})
    assert transition(workflow, case, "requester-1", playbook, "not_a_bug", "Policy retrieved")


def test_approval_wait_binds_exact_action_and_worker_resumes(setup):
    settings, cases, case = setup
    workflow = Workflow(cases)
    executed = []
    base = conversation.tools()["send_update"]
    registry = {**case_tools.tools(), **conversation.tools(), "send_update": replace(
        base, needs_approval=True, handler=lambda _, case_id, args: executed.append((case_id, args)) or {"saved": True},
    )}
    workflow.submit(case, "Please send a note.")
    result = work_one(settings, cases, Scripted(reply(("send_update", {"text": "Exact text"}))), case, registry)
    assert result["reason"] == "waiting for approval" and not executed and workflow.claim(case) is None
    with cases.connect() as db:
        approval_id = db.execute("SELECT id FROM approvals").fetchone()[0]
    with pytest.raises(ValueError, match="engineer"):
        workflow.decide(approval_id, "requester-1", True)
    workflow.decide(approval_id, "engineer", True)
    result = work_one(settings, cases, Scripted(Reply("fake", text="Approved action completed.")), case, registry)
    assert result["status"] == "done" and executed == [(case, {"text": "Exact text"})]
    with pytest.raises(ValueError, match="pending"):
        workflow.decide(approval_id, "engineer", True)


def test_role_denial_and_three_repetitions(setup):
    settings, cases, case = setup
    workflow = Workflow(cases)
    registry = {**case_tools.tools(), **conversation.tools(), "send_update": replace(
        conversation.tools()["send_update"], allowed_roles=("engineer",),
    )}
    workflow.submit(case, "Try a protected action.")
    result = work_one(settings, cases, Scripted(reply(("send_update", {"text": "Protected"})),
                                               Reply("fake", text="Continued.")), case, registry)
    assert result["status"] == "done"
    assert any(event["type"] == "policy_denied" and "requester" in event["payload"]["reason"]
               for event in cases.timeline(case))
    workflow.submit(case, "Continue.")
    call = reply(("record_fact", {"text": "Duplicate", "source": "requester"}))
    result = work_one(settings, cases, Scripted(call, call, call), case)
    assert result["status"] == "escalated"


def test_expired_worker_lease_fires_recovery_and_timer(setup):
    _, cases, case = setup
    workflow = Workflow(cases)
    workflow.submit(case, "First message")
    original = workflow.claim(case)
    with cases.connect(write=True) as db:
        db.execute("UPDATE queue SET lease_until=0 WHERE id=?", (original["id"],))
    recovered = workflow.claim(case)
    assert original["event_id"] == recovered["event_id"] and original["run_id"] != recovered["run_id"]
    workflow.finish(recovered, "done", "finished", 1)
    workflow.schedule(case, 4, "Check delivery")
    assert workflow.claim(case) is None
    assert workflow.advance("admin", 3)["fired"] == []
    assert workflow.advance("admin", 1)["fired"] == [case]
    assert workflow.claim(case)["event_type"] == "timer_due"


def test_injected_model_fault_can_be_retried(setup):
    settings, cases, case = setup
    workflow = Workflow(cases)
    workflow.submit(case, "First message")
    workflow.set_fault("admin", "llm", True)
    assert work_one(settings, cases, Scripted(), case)["status"] == "failed"
    workflow.retry(case, "requester-1")
    assert work_one(settings, cases, Scripted(Reply("fake", text="Recovered")), case)["status"] == "done"
    assert len([m for m in cases.recent_messages(case) if m["role"] == "user"]) == 1


def test_reopened_case_cannot_reuse_prior_workflow_events(setup):
    _, cases, case = setup
    workflow = Workflow(cases)
    cases.classify(case, {"type": "bug", "confidence": 1, "reasoning": "Reproduced."})
    markers = ("ready_for_review", "approved", "delivery_ready", "fix_failed")
    cases.event(case, "fix_attempt_started", "engine", {})
    for marker in markers:
        cases.event(case, marker, "engine", {})
    with cases.connect(write=True) as db:
        db.execute("UPDATE cases SET status='closed' WHERE id=?", (case,))
    reopen(workflow, case, "requester-1", "Still broken.")
    with cases.connect() as db:
        row = cases.require(db, case)
        assert not any(condition_met(db, row, "", marker) for marker in markers)
    cases.event(case, "fix_attempt_started", "engine", {})
    cases.event(case, "ready_for_review", "engine", {})
    with cases.connect() as db:
        row = cases.require(db, case)
        assert condition_met(db, row, "", "ready_for_review")
        assert not condition_met(db, row, "", "approved")


@pytest.mark.parametrize(("category", "phase"), [("feature", "prd_discovery"), ("configuration", "config_change")])
def test_reopen_and_rejected_validation_resume_matching_path(setup, category, phase):
    _, cases, case = setup
    workflow = Workflow(cases)
    cases.classify(case, {"type": category, "confidence": 1, "reasoning": "Evidence."})
    with cases.connect(write=True) as db:
        db.execute("UPDATE cases SET phase='validation' WHERE id=?", (case,))
    confirm(workflow, case, "requester-1", False, "More work needed.")
    with cases.connect(write=True) as db:
        assert cases.require(db, case)["phase"] == phase
        db.execute("UPDATE cases SET status='closed' WHERE id=?", (case,))
    assert reopen(workflow, case, "requester-1", "Needs another look.")["phase"] == phase


def test_fix_failure_and_refutation_require_fresh_support(setup):
    settings, cases, case = setup
    workflow = Workflow(cases)
    registry = case_tools.tools()
    playbook = load_playbook(settings, "bug_investigation")
    first = cases.add_item(case, "hypothesis", {"text": "Timezone"}, source="ledger", status="supported")
    cases.event(case, "fix_failed", "engine", {})
    with cases.connect() as db:
        assert not condition_met(db, cases.require(db, case), "fix_attempt", "supported_hypothesis")
    result = dispatch(cases, case, ToolCall("refute_hypothesis", {
        "text": "Timezone-only change failed the reversal test.", "source": "test log", "supersedes": first,
    }), registry, playbook, workflow=workflow, actor="requester-1")
    assert result[0] == "allowed" and "[refuted]" in cases.render(case)
    cases.add_item(case, "hypothesis", {"text": "Reversal posting day"}, source="rules", status="supported")
    with cases.connect() as db:
        assert condition_met(db, cases.require(db, case), "fix_attempt", "supported_hypothesis")


def test_bug_investigation_also_requires_authoritative_grounding(setup):
    settings, cases, case = setup
    workflow = Workflow(cases)
    playbook = load_playbook(settings, "bug_investigation")
    with cases.connect(write=True) as db:
        db.execute("UPDATE cases SET phase='bug_investigation' WHERE id=?", (case,))
    cases.classify(case, {"type": "not_a_bug", "confidence": 1, "reasoning": "Calling window."})
    assert not transition(workflow, case, "requester-1", playbook, "not_a_bug", "No policy")
    cases.event(case, "tool_result", "engine", {"tool": "search_knowledge", "result": {
        "matches": [{"authority": "sources"}],
    }})
    assert transition(workflow, case, "requester-1", playbook, "not_a_bug", "Rule verified")


def test_dispatch_reports_pending_approval_and_runtime_errors(setup):
    import sqlite3
    from subprocess import TimeoutExpired

    settings, cases, case = setup
    workflow = Workflow(cases)
    playbook = load_intake(settings)
    base = conversation.tools()["send_update"]
    registry = {"send_update": replace(base, needs_approval=True)}
    workflow.request_approval(case, "requester-1", "send_update", "engineer", {"text": "First"})
    call = ToolCall("send_update", {"text": "Second"})
    result = dispatch(cases, case, call, registry, playbook, workflow=workflow, actor="requester-1")
    assert result[0] == "tool_error" and "pending approval" in result[1]["error"]
    for error in (TimeoutExpired("git", 1), sqlite3.OperationalError("database is locked"), OSError()):
        def fail(*_):
            raise error

        outcome, info, ends = dispatch(cases, case, call, {"send_update": replace(base, handler=fail)}, playbook)
        assert outcome == "tool_error" and info["error"] and not ends
