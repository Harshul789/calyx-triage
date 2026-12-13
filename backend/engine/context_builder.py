import json

from backend.llm.client import Request
from backend.llm.replay import request_data
from backend.memory.knowledge import read_knowledge


class ContextLimit(ValueError):
    pass


def size(text):
    # UTF-8 bytes are a conservative estimate for these text-only prompt layers.
    return len(text.encode("utf-8"))


def build_request(settings, cases, case_id, playbook, registry, exchanges, *, system=None, messages=None):
    if system is None:
        layers = (
            ("Constitution", read_knowledge(settings, "constitution.md"), 1000),
            ("Product", read_knowledge(settings, "products/collections-app/product.md"), 1000),
            ("Playbook index", read_knowledge(settings, "playbooks/index.md"), 300),
            ("Active playbook", playbook.body, 1500),
            ("Case record", cases.render(case_id), 3000),
        )
        for heading, body, limit in layers:
            if size(body) > limit:
                raise ContextLimit(f"{heading} exceeds its prompt budget.")
        system = "\n\n".join(f"## {heading}\n{body}" for heading, body, _ in layers)
    if messages is None:
        messages = cases.recent_messages(case_id)
        while len(messages) > 1 and sum(size(msg["text"]) for msg in messages) > 3000:
            messages.pop(0)
    declarations = [registry[name].declaration(name) for name in playbook.tools if name in registry]
    request = Request(system, messages, declarations, settings.max_output_tokens, list(exchanges))
    if size(json.dumps(request_data(request), ensure_ascii=False)) > settings.context_tokens:
        raise ContextLimit("Intake context exceeds the per-call budget.")
    return request
