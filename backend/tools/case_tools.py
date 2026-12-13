from .registry import TEXT, Tool, arguments


def record_item(kind, status):
    def handle(cases, case_id, args):
        item_id = cases.add_item(case_id, kind, {"text": args["text"].strip()}, source=args["source"].strip(),
                                 status=status, supersedes=args.get("supersedes"))
        return {"item_id": item_id, "kind": kind, "text": args["text"].strip()}
    return handle


def check_item(args):
    if not args["text"].strip() or not args["source"].strip():
        return "Text and source must contain non-whitespace content."
    return None


def classify(cases, case_id, args):
    cases.classify(case_id, args)
    return {"classification": args["type"], "confidence": args["confidence"]}


def set_problem(cases, case_id, args):
    cases.set_problem(case_id, args["text"])
    return {"problem": args["text"]}


def tools():
    item = arguments({"text": TEXT, "source": TEXT})
    hypothesis = {"text": TEXT, "source": TEXT, "supersedes": {"type": "integer", "minimum": 1}}
    return {
        "record_fact": Tool("Record an observed fact with its provenance, such as a requester message.",
                            item, record_item("fact", "observed"), check_item),
        "add_open_question": Tool("Save an unresolved evidence gap in case memory.",
                                  item, record_item("open_question", "open"), check_item),
        "add_hypothesis": Tool("Record a hypothesis distinct from established facts.",
                               item, record_item("hypothesis", "proposed"), check_item),
        "support_hypothesis": Tool("Record a supported hypothesis with the specific evidence and its source.",
                                   arguments(hypothesis, ["text", "source"]),
                                   record_item("hypothesis", "supported"), check_item),
        "refute_hypothesis": Tool("Mark a prior hypothesis refuted. Pass its item ID in supersedes and cite the evidence.",
                                  arguments(hypothesis), record_item("hypothesis", "refuted"), check_item),
        "record_decision": Tool("Record a proposed decision with provenance.",
                                item, record_item("decision", "proposed"), check_item),
        "set_problem": Tool("Update the current one-paragraph understanding of the problem.",
                            arguments({"text": TEXT}), set_problem),
        "set_classification": Tool(
            "Record a provisional or revised classification with reasoning grounded in available evidence.",
            arguments({"type": {"type": "string", "enum": [
                "bug", "feature", "enhancement", "configuration", "duplicate", "not_a_bug", "unknown",
            ]}, "confidence": {"type": "number", "minimum": 0, "maximum": 1}, "reasoning": TEXT}),
            classify,
        ),
    }
