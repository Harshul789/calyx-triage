import json


def send(template, state_path):
    state = json.loads(state_path.read_text(encoding="utf-8"))
    if template not in state["approved_templates"]:
        return 132001, "template not found or not approved"
    return 0, "accepted"
