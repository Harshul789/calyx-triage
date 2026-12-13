import json
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from app.db import connect, initialise
from app.main import create_app
from app.settings import load_settings


@pytest.fixture
def app_root(tmp_path):
    settings = load_settings(Path(__file__).resolve().parents[1])
    settings["dnd"]["lookup_latency_ms"] = 0
    settings["whatsapp"]["reminder_template"] = "payment_reminder_v3"
    (tmp_path / "config.yaml").write_text(yaml.safe_dump(settings), encoding="utf-8")
    db_path = tmp_path / settings["app"]["db_path"]
    initialise(db_path)
    (db_path.parent / "provider_state.json").write_text(
        json.dumps({"approved_templates": ["payment_reminder_v3", "otp_v1"]}), encoding="utf-8"
    )
    with connect(db_path) as db:
        db.executemany("INSERT INTO branches VALUES (?, ?)", [(1, "Hyderabad"), (2, "Pune"), (3, "Chennai")])
        db.executemany("INSERT INTO agents VALUES (?, ?, ?, ?)", [(1, "Aditi Rao", 1, 1), (2, "Isha Patil", 2, 1)])
        db.executemany("INSERT INTO loans VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [
            ("L1", "Ananya Rao", "8100004321", 1, 1, 500000, 400000, 40000, 1, 10, "active"),
            ("L2", "Ravi Patil", "8200001234", 2, 2, 500000, 400000, 40000, 1, 44, "active"),
        ])
        db.executemany("INSERT INTO payments VALUES (?, ?, ?, ?, ?, ?)", [
            (1, "L1", 20000, "success", "2026-12-08T06:30:00Z", "upi"),
            (2, "L1", 3000, "success", "2026-12-10T06:30:00Z", "cash"),
            (3, "L2", 5000, "success", "2026-12-10T07:00:00Z", "nach"),
            (4, "L2", 9000, "failed", "2026-12-09T08:00:00Z", "cash"),
        ])
        db.execute("INSERT INTO reversals VALUES (1, 1, 20000, '2026-12-10T05:30:00Z', 'cheque bounce')")
        db.executemany("INSERT INTO call_attempts VALUES (?, ?, ?, ?, ?, ?, ?)", [
            (index, 1, "L1", f"2026-12-10T06:{index:02d}:00Z", 900,
             "ptp" if index <= 2 else "connected", "collection") for index in range(1, 6)
        ])
        db.executemany("INSERT INTO dnd_list (phone) VALUES (?)", [
            ("8300000001",), ("8200001234",), ("8300000003",),
        ])
    return tmp_path


@pytest.fixture
def client(app_root):
    with TestClient(create_app(app_root)) as http:
        yield http
