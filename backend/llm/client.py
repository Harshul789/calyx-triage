from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class ToolCall:
    name: str
    args: dict
    call_id: str | None = None


@dataclass
class Reply:
    model: str
    text: str = ""
    calls: list[ToolCall] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    native: object = None
    replayed: bool = False
    thought_summary: str = ""


@dataclass
class Exchange:
    reply: Reply
    results: list[dict]


@dataclass
class Request:
    system: str
    messages: list[dict]
    tools: list[dict]
    max_output_tokens: int | None
    exchanges: list[Exchange] = field(default_factory=list)
    force_tool: bool = False


class Client(Protocol):
    billable: bool

    def generate(self, request: Request) -> Reply:
        ...
