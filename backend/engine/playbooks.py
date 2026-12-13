from dataclasses import dataclass

import yaml

from backend.memory.knowledge import read_knowledge


@dataclass(frozen=True)
class Playbook:
    tools: tuple[str, ...]
    body: str


def load_intake(settings):
    document = read_knowledge(settings, "playbooks/intake.md")
    lines = document.splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        raise ValueError("Intake playbook is missing YAML frontmatter.")
    end = lines.index("---", 1)
    data = yaml.safe_load("\n".join(lines[1:end]))
    tools = data.get("tools") if isinstance(data, dict) else None
    if (not isinstance(tools, list) or not all(isinstance(tool, str) and tool for tool in tools)
            or len(set(tools)) != len(tools)):
        raise ValueError("Intake playbook needs a unique list of tool names.")
    return Playbook(tuple(tools), "\n".join(lines[end + 1:]).strip())
