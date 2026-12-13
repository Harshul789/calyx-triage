import json


def render_case(case, items, links, tail):
    classification = json.loads(case["classification"] or "{}")
    status = case["status"]
    waiting = case["waiting_on"] or "none"
    lines = [
        f"# Case {case['id']} · {case['title']}",
        f"{case['product_id']} · requester {case['requester_id']} · {case['phase']} · {status} · waiting on {waiting}",
        f"Estimated model cost ${case['cost_nanos'] / 1e9:.8f}",
        "", "## Problem statement", case["problem"] or case["title"], "", "## Classification",
        (f"{classification['type']} ({classification['confidence']:.0%}) — {classification['reasoning']}"
         if classification else "Unclassified."),
    ]
    for event in tail:
        if event["type"] in ("classified", "reclassified"):
            detail = json.loads(event["payload"])
            lines.append(f"- {event['created_at']} · {detail['type']}")
    sections = (
        ("Facts", "fact"), ("Open questions", "open_question"), ("Assumptions challenged", "assumption"),
        ("Hypotheses", "hypothesis"), ("Decisions", "decision"), ("Requirements", "requirement"),
        ("Fix attempts", "fix_attempt"),
    )
    superseded = {item["supersedes_id"] for item in items if item["supersedes_id"]}
    for title, kind in sections:
        lines += ["", f"## {title}"]
        for item in (item for item in items if item["kind"] == kind):
            payload = json.loads(item["payload"])
            state = "superseded" if item["id"] in superseded else item["status"]
            text = payload.get("text", json.dumps(payload, ensure_ascii=False))
            provenance = f"{item['source']} · {item['created_by']} · {item['created_at']}"
            ref = f" · [artifact {item['artifact_id']}](artifacts/{item['artifact_path']})" if item["artifact_path"] else ""
            lines.append(f"- #{item['id']} [{state}] {text} ({provenance}){ref}")
    lines += ["", "## Linked"]
    lines.extend("- " + item for item in case.get("related", ()))
    for link in links:
        lines.append(f"- [Artifact {link['id']}](artifacts/{link['filename']})")
    lines += ["", "## Next step", f"Waiting on {waiting}." if waiting != "none" else "Continue in " + case["phase"] + "."]
    return "\n".join(lines) + "\n"
