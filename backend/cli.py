import argparse
import json
from pathlib import Path
import sys

from .config import Settings
from .llm.client import Request
from .llm.cost import Metered
from .memory.store import BudgetExceeded, Store
from .memory.cases import Cases, ITEM_KINDS
from .memory.knowledge import initialise_knowledge


def model_client(settings, mode, fake=None):
    from .llm.replay import Replay

    if mode == "fake":
        return fake
    if mode == "replay":
        return Replay(settings.runtime / "replay")
    from .llm.gemini import Gemini

    model = Gemini(settings.api_key, settings.model)
    return Replay(settings.runtime / "replay", model) if mode == "record" else model


def ping(settings, store, mode):
    from .llm.fake import fake_ping

    client = Metered(model_client(settings, mode, fake_ping()), store, settings)
    schema = {"type": "object", "properties": {"value": {"type": "string"}}, "required": ["value"]}
    request = Request(
        "Run a synthetic connectivity check. Call echo with the value ready.",
        [{"role": "user", "text": "Check the synthetic model connection."}],
        [{"name": "echo", "description": "Echo a test value.", "parameters": schema}],
        max_output_tokens=settings.max_output_tokens, force_tool=True,
    )
    reply, cost, call_id = client.generate(request, phase="ping")
    if len(reply.calls) != 1 or reply.calls[0].name != "echo" or reply.calls[0].args != {"value": "ready"}:
        raise RuntimeError("The model did not return the expected echo tool call.")
    print(json.dumps({"model": reply.model, "tool": "echo", "input_tokens": reply.input_tokens,
                      "output_tokens": reply.output_tokens, "estimated_usd": cost / 1e9, "call_id": call_id}))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Triage OS local command line")
    commands = parser.add_subparsers(dest="command", required=True)
    ping_args = commands.add_parser("ping")
    ping_args.add_argument("--mode", choices=("gemini", "fake", "record", "replay"), default="gemini")
    commands.add_parser("cost")
    commands.add_parser("init")
    new = commands.add_parser("new")
    new.add_argument("title")
    new.add_argument("--requester", default="requester-1")
    show = commands.add_parser("show")
    show.add_argument("case_id")
    item = commands.add_parser("add-item")
    item.add_argument("case_id")
    item.add_argument("kind", choices=sorted(ITEM_KINDS))
    item.add_argument("text")
    item.add_argument("--source", required=True)
    item.add_argument("--status", default="proposed")
    item.add_argument("--supersedes", type=int)
    item.add_argument("--artifact", type=int)
    artifact = commands.add_parser("attach")
    artifact.add_argument("case_id")
    artifact.add_argument("path", type=Path)
    chat = commands.add_parser("chat")
    chat.add_argument("text")
    chat.add_argument("--case", dest="case_id")
    chat.add_argument("--title")
    chat.add_argument("--requester", default="requester-1")
    chat.add_argument("--mode", choices=("gemini", "record", "replay"), default="gemini")
    timeline = commands.add_parser("timeline")
    timeline.add_argument("case_id")
    args = parser.parse_args(argv)
    settings = Settings.load()
    store = Store(settings.db)
    store.initialise()
    try:
        if args.command == "ping":
            ping(settings, store, args.mode)
        elif args.command == "cost":
            totals = store.cost()
            print(json.dumps({**totals, "estimated_usd": totals["cost_nanos"] / 1e9,
                              "reserved_usd": totals["reserved_nanos"] / 1e9}, indent=2))
        elif args.command == "init":
            print(initialise_knowledge(settings))
        elif args.command == "new":
            print(Cases(settings).create(args.title, args.requester))
        elif args.command == "show":
            print(Cases(settings).render(args.case_id), end="")
        elif args.command == "add-item":
            print(Cases(settings).add_item(
                args.case_id, args.kind, {"text": args.text}, source=args.source, actor="operator",
                status=args.status, supersedes=args.supersedes, artifact=args.artifact,
            ))
        elif args.command == "attach":
            print(Cases(settings).add_artifact(args.case_id, args.path.read_text(encoding="utf-8")))
        elif args.command == "timeline":
            print(json.dumps(Cases(settings).timeline(args.case_id), ensure_ascii=True, indent=2))
        elif args.command == "chat":
            from .engine.loop import intake

            model = Metered(model_client(settings, args.mode), store, settings)
            initialise_knowledge(settings)
            cases = Cases(settings)
            case_id = args.case_id or cases.create(args.title or args.text[:100], args.requester)
            result = intake(settings, cases, model, case_id, args.text)
            print(json.dumps(result, ensure_ascii=True, indent=2))
            return int(result["status"] != "done")
    except (ValueError, RuntimeError, BudgetExceeded) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
