from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Tool:
    description: str
    schema: dict
    handler: Callable
    check: Callable | None = None
    risk: str = "low"
    allowed_roles: tuple[str, ...] = ("requester", "product_owner", "engineer", "admin")
    needs_approval: bool = False
    approval_role: str = "engineer"
    invariant: Callable | None = None
    idempotent: bool = False
    ends_run: bool = False

    def declaration(self, name):
        return {"name": name, "description": self.description, "parameters": self.schema}


def arguments(properties, required=None):
    return {"type": "object", "properties": properties, "required": list(properties if required is None else required),
            "additionalProperties": False}


TEXT = {"type": "string", "minLength": 1, "maxLength": 600}
