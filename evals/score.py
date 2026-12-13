import argparse
from decimal import Decimal
import json
from pathlib import Path
import re

import yaml

from backend.config import Settings
from backend.memory.artifacts import atomic_write
from backend.memory.cases import Cases


ISSUES = Path(__file__).with_name("issues.yaml")


def capture(cases, case_id):
    with cases.connect() as db:
        case = dict(cases.require(db, case_id))
        related = {}
        for key, table in (("facts", "case_items"), ("messages", "messages"), ("runs", "runs"),
                           ("llm_calls", "llm_calls"), ("prds", "prd_versions")):
            related[key] = [dict(row) for row in db.execute(f"SELECT * FROM {table} WHERE case_id=?", (case_id,))]
    return {"case": case, "events": cases.timeline(case_id), **related}


def score(issue_id, spec, evidence):
    events = evidence["events"]
    event_types = [event["type"] for event in events]
    case = evidence["case"]
    final = json.loads(case.get("classification") or "{}")
    classifications = [event["payload"].get("type") for event in events if event["type"] in ("classified", "reclassified")]
    records = [json.loads(item["payload"]).get("text", "") for item in evidence["facts"]
               if item["kind"] in ("fact", "hypothesis", "decision")]
    text = " ".join([*records, final.get("reasoning", "")]).casefold()
    matched = [word for word in spec["indicators"] if word.casefold() in text]
    missing = [event for event in spec["evidence_events"] if event not in event_types]
    asks = []
    for event in events:
        if event["type"] == "tool_call" and event["payload"].get("tool") == "ask_user":
            asks.extend(event["payload"].get("arguments", {}).get("questions", []))
    unique = {re.sub(r"\W+", " ", value.casefold()).strip() for value in asks}
    latest_prd = max(evidence["prds"], key=lambda row: row["version"], default=None)
    prd = None
    if latest_prd:
        sections = json.loads(latest_prd["sections"])
        prd = {key: bool(sections.get(key, "").strip()) for key in
               ("problem", "users", "metrics", "edge_cases", "acceptance_criteria", "open_questions")}
    return {
        "issue": issue_id, "split": spec["split"], "case_id": case["id"],
        "classification": final.get("type"), "classification_correct": final.get("type") in spec["classifications"],
        "initial_classification": classifications[0] if classifications else None,
        "reclassified": "reclassified" in event_types, "human_overrides": event_types.count("human_override"),
        "indicator_count": len(matched),
        "resolution_evidence_complete": not missing, "observed_resolution_events": len(spec["evidence_events"]) - len(missing),
        "questions": len(asks), "repeated_questions": len(asks) - len(unique),
        "policy_denials": event_types.count("policy_denied"),
        "recorded_policy_violations": event_types.count("policy_violation"),
        "steps": sum(run["steps"] for run in evidence["runs"]),
        "model_calls": len(evidence["llm_calls"]),
        "total_model_latency_ms": sum(call["latency_ms"] for call in evidence["llm_calls"]),
        "estimated_usd": float(sum((Decimal(call["cost_nanos"]) for call in evidence["llm_calls"]), Decimal(0)) / 1_000_000_000),
        "prd_structure": prd,
    }


def report(scores):
    count = len(scores)
    return {
        "evaluated_cases": count,
        "correct_classifications": sum(row["classification_correct"] for row in scores),
        "completed_resolution_paths": sum(row["resolution_evidence_complete"] for row in scores),
        "average_questions": round(sum(row["questions"] for row in scores) / count, 2) if count else 0,
        "recorded_policy_violations": sum(row["recorded_policy_violations"] for row in scores),
        "estimated_usd": round(sum(row["estimated_usd"] for row in scores), 8),
        "cases": scores,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Score stored synthetic Triage OS cases.")
    parser.add_argument("--case", action="append", required=True, metavar="ISSUE=CASE_ID")
    parser.add_argument("--allow-interview", action="store_true", help="Permit evaluation of the reserved interview set.")
    args = parser.parse_args(argv)
    issues = yaml.safe_load(ISSUES.read_text(encoding="utf-8"))
    settings = Settings.load()
    cases = Cases(settings)
    cases.initialise()
    results = []
    for mapping in args.case:
        issue_id, separator, case_id = mapping.partition("=")
        if not separator or issue_id not in issues:
            parser.error("Use a registered ISSUE=CASE_ID mapping.")
        issue = issues[issue_id]
        if issue["split"] == "interview" and not args.allow_interview:
            parser.error("Interview cases need an explicit --allow-interview flag.")
        evidence = capture(cases, case_id)
        results.append(score(issue_id, issue, evidence))
        destination = settings.runtime / "evals" / "runs" / f"{issue_id}-{case_id}.json"
        atomic_write(destination, json.dumps(evidence, ensure_ascii=False, indent=2) + "\n")
    result = report(results)
    atomic_write(settings.runtime / "evals" / "summary.json", json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
