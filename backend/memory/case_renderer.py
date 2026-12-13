import json


def clip(text, byte_limit):
    encoded = text.encode("utf-8")
    if len(encoded) <= byte_limit:
        return text
    return encoded[:byte_limit - 3].decode("utf-8", errors="ignore") + "…"


def render_case(case, items, links, tail, *, compact=False):
    classification = json.loads(case["classification"] or "{}")
    status = case["status"]
    waiting = case["waiting_on"] or "none"
    lines = [
        f"# Case {case['id']} · {clip(case['title'], 180) if compact else case['title']}",
        f"{case['product_id']} · requester {case['requester_id']} · {case['phase']} · {status} · waiting on {waiting}",
        f"Estimated model cost ${case['cost_nanos'] / 1e9:.8f}",
        "", "## Problem statement", (clip(case["problem"] or case["title"], 320)
                                     if compact else case["problem"] or case["title"]), "", "## Classification",
        (f"{classification['type']} ({classification['confidence']:.0%}) — {classification['reasoning']}"
         if classification else "Unclassified."),
    ]
    if compact:
        lines[-1] = clip(lines[-1], 230)
    for event in ([] if compact else tail):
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
        section = [item for item in items if item["kind"] == kind]
        if compact and not section:
            continue
        lines += ["", f"## {title}"]
        if compact:
            keep = 4 if kind in ("fact", "hypothesis") else 1
            if len(section) > keep:
                lines.append(f"- {len(section) - keep} older entries in the full case record.")
            section = section[-keep:]
        for item in section:
            payload = json.loads(item["payload"])
            state = "superseded" if item["id"] in superseded else item["status"]
            text = payload.get("text", json.dumps(payload, ensure_ascii=False))
            provenance = (clip(item["source"], 40) if compact else
                          f"{item['source']} · {item['created_by']} · {item['created_at']}")
            ref = f" · [artifact {item['artifact_id']}](artifacts/{item['artifact_path']})" if item["artifact_path"] else ""
            if compact:
                ref = f" · artifact {item['artifact_id']}" if item["artifact_id"] else ""
                lines.append(clip(f"- #{item['id']} [{state}] {clip(text, 115)} ({provenance}){ref}", 175))
            else:
                lines.append(f"- #{item['id']} [{state}] {text} ({provenance}){ref}")
    lines += ["", "## Linked"]
    if compact:
        related = case.get("related", ())
        lines.extend("- " + clip(item, 105) for item in related[:2])
        if links:
            lines.append(f"- {len(links)} artifacts saved. Latest IDs: " + ", ".join(str(link["id"]) for link in links[-3:]))
    else:
        lines.extend("- " + item for item in case.get("related", ()))
        for link in links:
            lines.append(f"- [Artifact {link['id']}](artifacts/{link['filename']})")
    lines += ["", "## Next step", f"Waiting on {waiting}." if waiting != "none" else "Continue in " + case["phase"] + "."]
    return "\n".join(lines) + "\n"
