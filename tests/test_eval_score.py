from evals.score import report, score


def test_scorer_distinguishes_intake_and_resolution():
    spec = {"split": "development", "classifications": ["bug"], "indicators": ["utc"],
            "evidence_events": ["validation_passed"]}
    data = {
        "case": {"id": "case", "classification": '{"type":"bug","reasoning":"Check UTC"}'},
        "events": [{"type": "tool_call", "payload": {"tool": "ask_user", "arguments": {"questions": ["What date?"]}}},
                   {"type": "policy_denied", "payload": {}}, {"type": "classified", "payload": {"type": "bug"}}],
        "facts": [], "runs": [{"steps": 3}], "prds": [],
        "llm_calls": [{"cost_nanos": 2000000, "latency_ms": 100}],
    }
    first = score("S1", spec, data)
    assert first["classification_correct"] and not first["resolution_evidence_complete"]
    assert first["indicator_count"] == 1 and first["questions"] == 1 and first["estimated_usd"] == .002
    assert first["policy_denials"] == 1 and first["recorded_policy_violations"] == 0
    data["events"].append({"type": "validation_passed", "payload": {}})
    second = score("S1", spec, data)
    assert report([first, second])["completed_resolution_paths"] == 1
