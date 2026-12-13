import yaml
from fastapi.testclient import TestClient

from app.main import create_app
from app.settings import load_settings


def test_approved_template_sends(client):
    result = client.post("/api/whatsapp/send", json={"loan_id": "L1"}).json()
    assert result["status"] == "sent"


def test_unapproved_template_is_logged(app_root):
    settings = load_settings(app_root)
    settings["whatsapp"]["reminder_template"] = "payment_reminder_v2"
    (app_root / "config.yaml").write_text(yaml.safe_dump(settings), encoding="utf-8")
    with TestClient(create_app(app_root)) as client:
        result = client.post("/api/whatsapp/send", json={"loan_id": "L1"}).json()
        latest = client.get("/api/whatsapp/log").json()[0]
    assert result["provider_code"] == 132001
    assert latest["status"] == "failed"
