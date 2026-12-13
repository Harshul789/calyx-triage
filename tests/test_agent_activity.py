from types import SimpleNamespace

from google.genai import types

from backend.engine.loop import intake
from backend.llm.client import Reply, Request
from backend.llm.gemini import Gemini
from test_intake import Scripted, setup


def test_gemini_extracts_summary_separately_from_answer_and_preserves_native_content():
    native = types.Content(role="model", parts=[
        types.Part(text="Check the business-day policy.", thought=True, thought_signature=b"opaque"),
        types.Part(text="Reporting uses IST."),
    ])
    response = SimpleNamespace(candidates=[SimpleNamespace(content=native)], usage_metadata=None,
                               model_version="gemini-3.5-flash-lite")
    client = Gemini.__new__(Gemini)
    client.model = "gemini-flash-lite-latest"

    def generate_content(**kwargs):
        thinking = kwargs["config"].thinking_config
        assert thinking.include_thoughts is True
        assert thinking.thinking_level == "LOW"
        return response

    client.client = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    reply = client.generate(Request("Workspace policy", [{"role": "user", "text": "Which reporting day?"}], [], 100))
    assert reply.thought_summary == "Check the business-day policy."
    assert reply.text == "Reporting uses IST."
    assert reply.native is native


def test_worker_records_context_and_summary_without_adding_summary_to_chat(setup):
    settings, cases, case_id = setup
    model = Scripted(Reply("fake", text="Reporting uses IST.", thought_summary="Checked the workspace policy."))
    intake(settings, cases, model, case_id, "Which reporting day?")
    events = cases.timeline(case_id)
    context = next(event for event in events if event["type"] == "agent_context")
    summary = next(event for event in events if event["type"] == "thought_summary")
    assert context["id"] < summary["id"]
    assert "Active phase playbook" in context["payload"]["sources"]
    assert summary["payload"]["text"] == "Checked the workspace policy."
    assert [msg["text"] for msg in cases.recent_messages(case_id) if msg["role"] == "agent"] == ["Reporting uses IST."]
