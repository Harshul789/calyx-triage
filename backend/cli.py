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
    advance = commands.add_parser("advance")
    advance.add_argument("hours", type=int)
    advance.add_argument("--actor", default="admin")
    approval = commands.add_parser("approve")
    approval.add_argument("id", type=int)
    approval.add_argument("--actor", required=True)
    approval.add_argument("--reject", action="store_true")
    approval.add_argument("--comment", default="")
    work = commands.add_parser("work")
    work.add_argument("--case", dest="case_id")
    work.add_argument("--limit", type=int, default=1)
    retry = commands.add_parser("retry")
    retry.add_argument("case_id")
    retry.add_argument("--actor", default="requester-1")
    fault = commands.add_parser("fault")
    fault.add_argument("name")
    fault.add_argument("--off", action="store_true")
    fault.add_argument("--actor", default="admin")
    validation = commands.add_parser("validate")
    validation.add_argument("case_id")
    validation.add_argument("--actor", default="requester-1")
    validation.add_argument("--reject", action="store_true")
    validation.add_argument("--comment", default="")
    invite = commands.add_parser("invite")
    invite.add_argument("case_id")
    invite.add_argument("stakeholder")
    invite.add_argument("--actor", default="requester-1")
    agree = commands.add_parser("agree-requirement")
    agree.add_argument("case_id")
    agree.add_argument("key")
    agree.add_argument("--actor", default="product-owner")
    resolve = commands.add_parser("resolve-conflict")
    resolve.add_argument("id", type=int)
    resolve.add_argument("resolution")
    resolve.add_argument("reason")
    resolve.add_argument("--actor", default="product-owner")
    prd = commands.add_parser("prd")
    prd.add_argument("case_id")
    prd.add_argument("--diff", nargs=2, type=int)
    ticket = commands.add_parser("ticket")
    ticket.add_argument("id", type=int)
    ticket.add_argument("status")
    ticket.add_argument("--blocker", default="")
    ticket.add_argument("--actor", default="engineer")
    reopen = commands.add_parser("reopen")
    reopen.add_argument("case_id")
    reopen.add_argument("detail")
    reopen.add_argument("--actor", default="requester-1")
    search = commands.add_parser("search")
    search.add_argument("query")
    search.add_argument("--similar", action="store_true")
    lesson = commands.add_parser("lesson")
    lesson.add_argument("id", type=int)
    lesson.add_argument("--reject", action="store_true")
    lesson.add_argument("--actor", default="admin")
    override = commands.add_parser("override")
    override.add_argument("case_id")
    override.add_argument("category")
    override.add_argument("reason")
    override.add_argument("--actor", default="product-owner")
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
        elif args.command in ("chat", "work"):
            from .engine.loop import work_one
            from .runtime.workflow import Workflow

            model = Metered(model_client(settings, getattr(args, "mode", "gemini")), store, settings)
            initialise_knowledge(settings)
            cases = Cases(settings)
            case_id = args.case_id
            if args.command == "chat":
                case_id = case_id or cases.create(args.title or args.text[:100], args.requester)
                Workflow(cases).submit(case_id, args.text, args.requester)
            for _ in range(min(30, max(1, getattr(args, "limit", 1)))):
                result = work_one(settings, cases, model, case_id)
                if not result:
                    break
                print(json.dumps(result, ensure_ascii=True, indent=2))
                if result["status"] != "done":
                    return 1
        elif args.command in ("advance", "approve", "retry", "fault", "validate"):
            from .runtime.workflow import Workflow

            workflow = Workflow(Cases(settings))
            if args.command == "advance":
                print(json.dumps(workflow.advance(args.actor, args.hours)))
            elif args.command == "approve":
                print(workflow.decide(args.id, args.actor, not args.reject, args.comment))
            elif args.command == "retry":
                workflow.retry(args.case_id, args.actor)
            elif args.command == "validate":
                from .runtime.validation import confirm

                print(json.dumps(confirm(workflow, args.case_id, args.actor, not args.reject, args.comment)))
            else:
                workflow.set_fault(args.actor, args.name, not args.off)
        elif args.command in ("invite", "agree-requirement", "resolve-conflict", "prd"):
            from .runtime.product import ProductWork
            from .runtime.workflow import Workflow

            product = ProductWork(Workflow(Cases(settings)))
            if args.command == "invite":
                product.invite(args.case_id, args.actor, args.stakeholder)
            elif args.command == "agree-requirement":
                print(product.agree(args.case_id, args.actor, args.key))
            elif args.command == "resolve-conflict":
                print(json.dumps(product.resolve(args.id, args.actor, args.resolution, args.reason)))
            elif args.diff:
                print(product.diff(args.case_id, *args.diff), end="")
            else:
                versions = product.versions(args.case_id)
                if versions:
                    print(versions[-1]["markdown"], end="")
        elif args.command in ("ticket", "reopen"):
            from .runtime.ownership import reopen as reopen_case, update_ticket
            from .runtime.workflow import Workflow

            workflow = Workflow(Cases(settings))
            result = (update_ticket(workflow, args.id, args.actor, args.status, args.blocker)
                      if args.command == "ticket" else reopen_case(workflow, args.case_id, args.actor, args.detail))
            print(json.dumps(result))
        elif args.command in ("search", "lesson", "override"):
            from .memory.retrieval import lookup, refresh
            from .runtime.learning import decide, override_classification
            from .runtime.workflow import Workflow

            cases = Cases(settings)
            initialise_knowledge(settings)
            workflow = Workflow(cases)
            if args.command == "search":
                refresh(settings, cases)
                result = lookup(cases, args.query, similar=args.similar)
            elif args.command == "lesson":
                result = decide(settings, workflow, args.id, args.actor, not args.reject)
            else:
                result = override_classification(workflow, args.case_id, args.actor, args.category, args.reason)
            print(json.dumps(result, ensure_ascii=True))
    except (ValueError, RuntimeError, BudgetExceeded) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
