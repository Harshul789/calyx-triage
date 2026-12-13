from fastapi.testclient import TestClient

from backend.api.main import create_app
from backend.runtime.workflow import Workflow
from test_intake import Scripted, reply, setup


def user(actor):
    return {"X-User": actor}


def test_workflow_sse_case_scope_and_artifact_access(setup):
    settings, cases, existing = setup
    response_model = Scripted(reply(("ask_user", {"questions": ["Which date?"]})))
    from backend.connectors.git_ops import git

    root = settings.runtime / "knowledge"
    git(root, "init", "--quiet")
    with TestClient(create_app(settings, lambda: response_model)) as client:
        result = client.post("/api/cases", json={"title": "API intake", "text": "The totals look incorrect."},
                             headers=user("requester-1"))
        assert result.status_code == 201
        case = result.json()["id"]
        assert client.get(f"/api/cases/{case}", headers=user("requester-2")).status_code == 403
        assert client.get(f"/api/cases/{case}/events?once=true", headers=user("requester-2")).status_code == 403
        stream = client.get(f"/api/cases/{case}/events?once=true", headers=user("requester-1"))
        assert "text/event-stream" in stream.headers["content-type"]
        assert "run_finished" in stream.text
        assert any(msg["text"] == "1. Which date?" for msg in
                   client.get(f"/api/cases/{case}/messages", headers=user("requester-1")).json())
        artifact = cases.add_artifact(existing, "Evidence")
        assert client.get(f"/api/cases/{case}/artifacts/{artifact}", headers=user("requester-1")).status_code == 404


def test_approval_and_admin_routes_enforce_roles(setup):
    settings, cases, case = setup
    approval_id = Workflow(cases).request_approval(case, "requester-1", "approve_prd", "product_owner", {})
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/products", headers=user("missing")).status_code == 401
        assert client.post(f"/api/approvals/{approval_id}", headers=user("engineer"),
                           json={"approved": False}).status_code == 403
        assert client.post(f"/api/approvals/{approval_id}", headers=user("product-owner"),
                           json={"approved": False}).status_code == 200
        assert client.post("/api/clock", headers=user("requester-1"), json={"hours": 1}).status_code == 403
        assert client.post("/api/clock", headers=user("admin"), json={"hours": 1}).status_code == 200
        assert client.put("/api/admin/fault/llm", headers=user("engineer")).status_code == 403
