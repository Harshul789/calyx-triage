import hashlib
import json
from dataclasses import asdict, replace

from .client import Reply, ToolCall


def request_data(request):
    return {
        "system": request.system, "messages": request.messages, "tools": request.tools,
        "max_output_tokens": request.max_output_tokens, "force_tool": request.force_tool,
        "exchanges": [{"text": step.reply.text, "calls": [asdict(call) for call in step.reply.calls],
                       "results": step.results} for step in request.exchanges],
    }


class Replay:
    def __init__(self, directory, source=None):
        self.directory = directory
        self.source = source
        self.billable = source is not None and source.billable

    def generate(self, request):
        data = json.dumps(request_data(request), sort_keys=True, ensure_ascii=False)
        path = self.directory / (hashlib.sha256(data.encode()).hexdigest() + ".json")
        if self.source is not None:
            reply = self.source.generate(request)
            saved = asdict(replace(reply, native=None))
            self.directory.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
            return reply
        if not path.is_file():
            raise ValueError("No recorded response matches this request.")
        saved = json.loads(path.read_text(encoding="utf-8"))
        saved["calls"] = [ToolCall(**call) for call in saved["calls"]]
        return replace(Reply(**saved), replayed=True)
