from backend.engine.loop import work_one
from backend.runtime.deploy import Deployer
from backend.runtime.fixes import Fixes
from backend.runtime.validation import confirm
from backend.runtime.workflow import Workflow
from test_fixes import product
from test_intake import Scripted, reply, setup


def test_cosmetic_case_reaches_requester_confirmation(product, monkeypatch):
    settings, cases, case, root = product
    workflow = Workflow(cases)
    deployed = []
    monkeypatch.setattr("backend.tools.fixing.Fixes",
                        lambda settings, flow: Fixes(settings, flow, Deployer(settings, deployed.append)))

    def run(*calls):
        result = work_one(settings, cases, Scripted(reply(*calls)), case)
        assert result and result["status"] == "done"
        return result

    def phase(target, reason="Evidence collected"):
        return ("propose_transition", {"target": target, "reason": reason})

    workflow.submit(case, "The Call button uses hard-to-read text.")
    run(("set_classification", {"type": "bug", "confidence": .9, "reasoning": "Button has low contrast."}),
        phase("bug_investigation"))
    run(("support_hypothesis", {"text": "White text on a pale button", "source": "app/static/styles.css"}),
        phase("fix_attempt"))
    run(("start_fix_attempt", {"hypothesis": "White text on a pale button"}),
        ("edit_file", {"attempt": 1, "relative": "app/static/styles.css", "before": "white", "after": "black"}),
        ("run_tests", {"attempt": 1}), ("open_pr", {"attempt": 1, "title": "Improve contrast"}),
        phase("pr_review"))
    with cases.connect() as db:
        pr = db.execute("SELECT * FROM prs").fetchone()
    result = run(("merge_pr", {"pr_id": pr["id"], "commit": pr["commit_sha"]}))
    assert result["reason"] == "waiting for approval"
    assert "white" in (root / "app/static/styles.css").read_text()
    with cases.connect() as db:
        approval = db.execute("SELECT id FROM approvals WHERE status='pending'").fetchone()["id"]
    workflow.decide(approval, "engineer", True)
    run(phase("delivery_tracking", "The approved commit was deployed"))
    run(phase("validation", "Deployment health check passed"))
    assert deployed == [pr["commit_sha"]]
    assert "black" in (root / "app/static/styles.css").read_text()
    cases.event(case, "reproduction_checked", "engineer", {"passed": True, "source": "style read-back"})
    confirm(workflow, case, "requester-1", True, "The corrected contrast is visible")
    assert cases.timeline(case)[-2]["type"] == "validation_passed"
