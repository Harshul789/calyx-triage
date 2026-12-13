from collections import deque

from .client import Reply, ToolCall


class Fake:
    billable = False

    def __init__(self, replies=()):
        self.replies = deque(replies)
        self.requests = []

    def generate(self, request):
        self.requests.append(request)
        if not self.replies:
            raise RuntimeError("No scripted model reply remains.")
        return self.replies.popleft()


def fake_ping():
    return Fake([Reply("fake", calls=[ToolCall("echo", {"value": "ready"})], input_tokens=30, output_tokens=10)])
