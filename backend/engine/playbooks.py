from dataclasses import dataclass, field
import re

import yaml

from backend.memory.knowledge import read_knowledge


@dataclass(frozen=True)
class Playbook:
    tools: tuple[str, ...]
    body: str
    name: str = "intake"
    transitions: dict[str, str] = field(default_factory=dict)
    max_attempts: int = 3


def load_playbook(settings, name):
    if not re.fullmatch(r"[a-z][a-z_]*", name):
        raise ValueError("Invalid playbook name.")
    document = read_knowledge(settings, f"playbooks/{name.replace('_', '-')}.md")
    lines = document.splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        raise ValueError("Playbook is missing YAML frontmatter.")
    end = lines.index("---", 1)
    data = yaml.safe_load("\n".join(lines[1:end]))
    tools = data.get("tools") if isinstance(data, dict) else None
    if (not isinstance(tools, list) or not all(isinstance(tool, str) and tool for tool in tools)
            or len(set(tools)) != len(tools)):
        raise ValueError("Playbook needs a unique list of tool names.")
    transitions = data.get("transitions", {})
    if not isinstance(transitions, dict) or not all(
        isinstance(target, str) and isinstance(condition, str) for target, condition in transitions.items()
    ):
        raise ValueError("Playbook transitions must map phase names to condition IDs.")
    attempts = data.get("max_attempts", 3)
    if type(attempts) is not int or attempts < 1:
        raise ValueError("Playbook max_attempts must be a positive integer.")
    if data.get("name", name) != name:
        raise ValueError("Playbook name does not match its file.")
    return Playbook(tuple(tools), "\n".join(lines[end + 1:]).strip(), name, transitions, attempts)


def load_intake(settings):
    return load_playbook(settings, "intake")
