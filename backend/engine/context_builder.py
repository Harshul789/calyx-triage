import json

from backend.llm.client import Request
from backend.llm.replay import request_data
from backend.memory.case_renderer import clip
from backend.memory.knowledge import read_knowledge


class ContextLimit(ValueError):
    pass


def size(text):
    # UTF-8 bytes are a conservative estimate for these text-only prompt layers.
    return len(text.encode("utf-8"))


def build_request(settings, cases, case_id, playbook, registry, exchanges, *, system=None, messages=None, trigger=None):
    if system is None:
        layers = (
            ("Constitution", read_knowledge(settings, "constitution.md"), 1000),
            ("Product", read_knowledge(settings, "products/collections-app/product.md"), 1000),
            ("Playbook index", read_knowledge(settings, "playbooks/index.md"), 300),
            ("Active playbook", playbook.body, 1500),
            ("Case record", clip(cases.render(case_id, compact=True), 3000), 3000),
        )
        for heading, body, limit in layers:
            if settings.context_tokens is not None and size(body) > limit:
                raise ContextLimit(f"{heading} exceeds its prompt budget.")
        system = "\n\n".join(f"## {heading}\n{body}" for heading, body, _ in layers)
        if trigger and trigger["event_type"] != "message":
            detail = json.dumps(trigger["payload"], ensure_ascii=False)
            system += "\n\n## Engine event\n" + trigger["event_type"] + " " + detail[:700]
    if messages is None:
        messages = cases.recent_messages(case_id)
        while settings.context_tokens is not None and len(messages) > 1 and sum(size(msg["text"]) for msg in messages) > 3000:
            messages.pop(0)
        if not messages:
            messages = [{"role": "user", "text": "Continue processing the recorded case event."}]
    declarations = [registry[name].declaration(name) for name in playbook.tools if name in registry]
    recent = list(exchanges)
    while True:
        request = Request(system, messages, declarations, settings.max_output_tokens, recent)
        if settings.context_tokens is None or size(json.dumps(request_data(request), ensure_ascii=False)) <= settings.context_tokens:
            return request
        if not recent:
            raise ContextLimit("Intake context exceeds the per-call budget.")
        if len(recent) == 1:
            raise ContextLimit("The latest tool exchange exceeds the per-call budget.")
        recent.pop(0)
