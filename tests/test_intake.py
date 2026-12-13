from dataclasses import replace
import shutil

import pytest

from backend.config import ROOT, Settings
from backend.engine.context_builder import ContextLimit, build_request
from backend.engine.loop import intake
from backend.engine.playbooks import load_intake
from backend.llm.client import Reply, ToolCall
from backend.llm.cost import Metered, ModelRequestError
from backend.llm.fake import Fake
from backend.memory.cases import Cases
from backend.tools import case_tools, conversation
from backend.tools.registry import Tool, arguments


@pytest.fixture
def setup(tmp_path):
    settings = Settings(tmp_path, None)
    shutil.copytree(ROOT / "knowledge", settings.runtime / "knowledge")
    cases = Cases(settings)
    cases.initialise()
    case = cases.create("Synthetic intake")
    return settings, cases, case


class Scripted:
    def __init__(self, *replies):
        self.fake = Fake(replies)

    def generate(self, request, **_):
        response = self.fake.generate(request)
        if isinstance(response, Exception):
            raise response
        return response, 0, 1


def reply(*calls):
    return Reply("fake", calls=[ToolCall(name, args) for name, args in calls])


def event_types(cases, case):
    return [event["type"] for event in cases.timeline(case)]


def test_allowed_tools_wait_and_resume(setup):
    settings, cases, case = setup
    model = Scripted(reply(
        ("record_fact", {"text": "Dashboard looks wrong", "source": "requester"}),
        ("ask_user", {"questions": ["Which reporting date?"]}),
        ("record_fact", {"text": "Record the remaining fact before asking", "source": "requester"}),
    ))
    result = intake(settings, cases, model, case, "Dashboard looks wrong")
    assert result["messages"] == ["1. Which reporting date?"]
    assert result["steps"] == 1
    assert "waiting on user" in cases.render(case)
    assert "Record the remaining fact before asking" in cases.render(case)
    model = Scripted(reply(("set_classification", {"type": "bug", "confidence": .6, "reasoning": "Reported mismatch"})),
                     Reply("fake", text="I have a concrete example."))
    result = intake(settings, cases, model, case, "The date is 10 December.")
    assert result["steps"] == 2
    assert "bug (60%)" in cases.render(case)
    assert event_types(cases, case).count("run_finished") == 2
    assert model.fake.requests[0].messages[-1]["text"] == "The date is 10 December."


def test_out_of_phase_and_invented_tools_are_audited_without_running(setup):
    settings, cases, case = setup
    file = settings.root / "untouched.txt"
    registry = {**case_tools.tools(), **conversation.tools(), "edit_file": Tool(
        "Test fixture", arguments({}), lambda *_: file.write_text("unexpected"),
    )}
    model = Scripted(reply(("edit_file", {}), ("made_up", {})), Reply("fake", text="I will continue intake."))
    result = intake(settings, cases, model, case, "Please fix it", registry)
    assert result["status"] == "done" and not file.exists()
    first, second = [event for event in cases.timeline(case) if event["type"] == "policy_denied"]
    assert "active playbook" in first["payload"]["reason"]
    assert "Unknown" in second["payload"]["reason"]
    assert "record_fact" in model.fake.requests[-1].exchanges[0].results[0]["result"]["available_tools"]
    assert "edit_file" not in [tool["name"] for tool in model.fake.requests[0].tools]


def test_invalid_arguments_are_correctable_and_limited(setup):
    settings, cases, case = setup
    invalid = reply(("record_fact", {"text": "Without a source"}))
    valid = reply(("record_fact", {"text": "Observed", "source": "requester"}))
    result = intake(settings, cases, Scripted(invalid, valid, Reply("fake", text="Recorded.")), case, "Check figures")
    assert result["status"] == "done"
    assert "Observed" in cases.render(case)
    result = intake(settings, cases, Scripted(invalid, invalid, invalid), case, "Please continue")
    assert result["status"] == "escalated"
    assert event_types(cases, case).count("tool_args_invalid") == 4


def test_ask_user_rejects_more_than_three_questions(setup):
    settings, cases, case = setup
    four = reply(("ask_user", {"questions": ["One?", "Two?", "Three?", "Four?"]}))
    final = reply(("ask_user", {"questions": ["One?", "Two?"]}))
    result = intake(settings, cases, Scripted(four, final), case, "Help")
    assert result["messages"] == ["1. One?\n2. Two?"]
    assert "tool_args_invalid" in event_types(cases, case)


def test_third_policy_denial_stops_batch(setup):
    settings, cases, case = setup
    mixed = reply(("one", {}), ("two", {}), ("three", {}),
                  ("ask_user", {"questions": ["Must never be asked?"]}))
    result = intake(settings, cases, Scripted(mixed), case, "Investigate")
    assert result["status"] == "escalated" and result["steps"] == 1
    assert not result["messages"]
    assert event_types(cases, case).count("policy_denied") == 3


def test_step_cap_and_context_limits(setup):
    settings, cases, case = setup
    registry = case_tools.tools()
    with pytest.raises(ContextLimit):
        build_request(replace(settings, context_tokens=40), cases, case, load_intake(settings), registry, [])
    result = intake(replace(settings, max_steps=1), cases,
                    Scripted(reply(("record_fact", {"text": "Test", "source": "requester"}))), case, "Investigate")
    assert result["status"] == "budget_exceeded"
    assert result["steps"] == 1


def test_long_case_uses_compact_prompt_and_keeps_audit_history(setup):
    settings, cases, case = setup
    for number in range(22):
        cases.add_item(case, "fact", {"text": f"Observation {number}: " + "data " * 30}, source="ledger")
    for number in range(6):
        cases.add_artifact(case, f"Artifact {number}")
    request = build_request(settings, cases, case, load_intake(settings), case_tools.tools(), [])
    assert "Observation 21" in request.system
    assert "18 older entries" in request.system and "6 artifacts saved" in request.system
    assert "Observation 0" in cases.render(case) and "Observation 0" not in request.system


def test_failed_provider_call_releases_reserved_budget(setup):
    settings, cases, case = setup
    (settings.root / "backend").mkdir()
    shutil.copy(ROOT / "backend" / "pricing.yaml", settings.root / "backend" / "pricing.yaml")

    class Unavailable(Exception):
        code = 503

    class Provider:
        billable = True

        def generate(self, _request):
            raise Unavailable()

    request = build_request(settings, cases, case, load_intake(settings), case_tools.tools(), [])
    meter = Metered(Provider(), cases, settings)
    for _ in range(6):
        with pytest.raises(ModelRequestError, match="503"):
            meter.generate(request, phase="intake", case_id=case)
    assert cases.cost()["reserved_nanos"] == 0


def test_transient_model_failure_retries_without_replaying_case_writes(setup, monkeypatch):
    settings, cases, case = setup
    monkeypatch.setattr("backend.engine.loop.sleep", lambda _: None)
    model = Scripted(
        ModelRequestError("ServerError HTTP 503", 17, True),
        reply(("ask_user", {"questions": ["Which reporting date?"]})),
    )
    result = intake(settings, cases, model, case, "Dashboard mismatch")
    # The failed provider call is retried but does not use up one of the run's steps.
    assert result["status"] == "done" and result["steps"] == 1
    timeline = cases.timeline(case)
    assert [event["payload"]["call_id"] for event in timeline if event["type"] == "llm_call_failed"] == [17]
    assert [message["role"] for message in cases.recent_messages(case)] == ["user", "agent"]


def case_row(cases, case):
    with cases.connect() as db:
        return cases.require(db, case)


def agent_messages(cases, case):
    return [message["text"] for message in cases.recent_messages(case) if message["role"] == "agent"]


def test_run_that_stops_silently_tells_the_requester(setup):
    settings, cases, case = setup
    result = intake(replace(settings, max_steps=1), cases,
                    Scripted(reply(("record_fact", {"text": "Test", "source": "requester"}))), case, "Investigate")
    assert result["status"] == "budget_exceeded"
    [notice] = agent_messages(cases, case)
    assert "step cap" in notice and "passed it to the team" in notice


def test_escalation_posts_the_reason_in_chat(setup):
    settings, cases, case = setup
    model = Scripted(reply(("escalate", {"reason": "Product and Compliance disagree on calling hours.",
                                         "evidence": "Two conflicting decisions.", "owner": "the Product owner"})))
    result = intake(settings, cases, model, case, "Change the calling window")
    assert result["messages"] and case_row(cases, case)["status"] == "escalated"
    [notice] = agent_messages(cases, case)
    assert "the Product owner" in notice and "calling hours" in notice


def test_transition_targets_are_declared_and_announced(setup):
    settings, cases, case = setup
    model = Scripted(reply(
        ("set_classification", {"type": "enhancement", "confidence": .9, "reasoning": "Low-contrast Call button"}),
        ("propose_transition", {"target": "bug_investigation", "reason": "A colour change to an existing control."}),
    ))
    result = intake(settings, cases, model, case, "The Call button is hard to read")
    declaration = next(tool for tool in model.fake.requests[0].tools if tool["name"] == "propose_transition")
    assert "bug_investigation" in declaration["parameters"]["properties"]["target"]["enum"]
    assert case_row(cases, case)["phase"] == "bug_investigation"
    assert any("bug investigation" in text for text in result["messages"])
    # The agent spoke last; the next phase's request must still end on a user turn (Gemini rejects otherwise).
    request = build_request(settings, cases, case, load_intake(settings), case_tools.tools(), [])
    assert request.messages[-2]["role"] == "agent" and request.messages[-1]["role"] == "user"


def test_tool_results_stay_whole_until_the_budget_needs_room(setup):
    from backend.llm.client import Exchange
    settings, cases, case = setup
    settings = replace(settings, context_tokens=40_000)
    def history(words):
        big = {"matches": [{"excerpt": "ledger " * words}]}
        return big, [Exchange(reply(("search_knowledge", {"query": f"q{n}"})),
                              [{"name": "search_knowledge", "id": None, "result": big}]) for n in range(8)]
    big, exchanges = history(60)
    request = build_request(settings, cases, case, load_intake(settings), case_tools.tools(), exchanges)
    assert all(step.results[0]["result"] == big for step in request.exchanges)
    big, exchanges = history(900)
    request = build_request(settings, cases, case, load_intake(settings), case_tools.tools(), exchanges)
    assert len(request.exchanges) == 8
    assert "earlier_result" in request.exchanges[0].results[0]["result"]
    assert all(step.results[0]["result"] == big for step in request.exchanges[-2:])
