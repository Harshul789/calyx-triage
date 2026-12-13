import pytest

from backend.runtime.product import ProductWork, SECTIONS
from backend.runtime.workflow import Workflow
from test_intake import setup


def test_approved_prd_has_version_diff_and_idempotent_tickets(setup):
    _, cases, case = setup
    service = ProductWork(Workflow(cases))
    first = service.draft(case, {"problem": "Manual summaries"}, "requester-1")
    sections = {section: "An initial plan for " + section for section in SECTIONS}
    second = service.draft(case, sections, "requester-1")
    assert first["version"] == 1 and second["version"] == 2
    assert "-Manual summaries" in service.diff(case, 1, 2)
    tickets = [{"title": "Measure wrap-up time", "description": "Baseline analysis", "assignee": "engineer"}]
    with pytest.raises(ValueError, match="approved"):
        service.tickets(case, tickets)
    with pytest.raises(ValueError, match="latest"):
        service.approve(case, first["version"], first["digest"])
    service.approve(case, second["version"], second["digest"])
    assert service.tickets(case, tickets) == service.tickets(case, tickets)
    assert "PRD v2 · approved" in cases.render(case)


def test_conflicting_requester_input_preserves_agreed_history(setup):
    _, cases, case = setup
    workflow = Workflow(cases)
    service = ProductWork(workflow)
    with pytest.raises(ValueError, match="another requester"):
        workflow.submit(case, "Alternative", "requester-2")
    service.invite(case, "requester-1", "requester-2")
    workflow.submit(case, "Alternative", "requester-2")
    service.set_requirement(case, "requester-1", "format", "CSV only", "product-owner")
    service.agree(case, "product-owner", "format")
    with pytest.raises(ValueError, match="agreed requirement"):
        service.set_requirement(case, "requester-2", "format", "Excel only", "product-owner")
    conflict = service.raise_conflict(case, "requester-2", "format", "Excel only", "requester-2")
    assert workflow.claim(case) is None
    with pytest.raises(ValueError, match="Product Owner"):
        service.resolve(conflict["conflict_id"], "requester-2", "Excel", "Reporting")
    service.resolve(conflict["conflict_id"], "product-owner", "CSV and Excel", "Finance and operations both need access")
    view = cases.render(case)
    assert "[superseded] CSV only" in view and "[agreed] CSV and Excel" in view
    with cases.connect() as db:
        assert {row[0] for row in db.execute("SELECT recipient FROM notifications")} == {
            "requester-1", "requester-2", "product-owner",
        }
