import sqlite3

import pytest

from backend.connectors.git_ops import git
from backend.connectors.sandbox import Sandbox
from backend.runtime.deploy import Deployer
from backend.runtime.fixes import Fixes
from backend.runtime.workflow import Workflow
from test_intake import setup


@pytest.fixture
def product(setup):
    settings, cases, case_id = setup
    root = settings.runtime / "sandbox"
    (root / "app" / "static").mkdir(parents=True)
    (root / "data").mkdir()
    (root / "tests").mkdir()
    (root / "app/static/styles.css").write_text("button { color: white; }", encoding="utf-8")
    (root / "app/main.py").write_text("value = 1\n", encoding="utf-8")
    (root / "tests/test_smoke.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    (root / ".gitignore").write_text("/data/\n.pytest_cache/\n__pycache__/\n", encoding="utf-8")
    with sqlite3.connect(root / "data/collections.db") as db:
        db.executescript("CREATE TABLE payments (amount INTEGER); INSERT INTO payments VALUES (20);")
    git(root, "init", "--quiet", "--initial-branch=main")
    git(root, "add", ".")
    git(root, "commit", "--quiet", "-m", "baseline")
    return settings, cases, case_id, root


def test_connector_blocks_paths_writes_functions_and_unknown_routes(product):
    _, _, _, root = product
    sandbox = Sandbox(root)
    assert sandbox.query("SELECT sum(amount) amount FROM payments")["rows"] == [{"amount": 20}]
    for sql in ("DELETE FROM payments", "SELECT load_extension('x')", "SELECT amount FROM payments; SELECT 2"):
        with pytest.raises(ValueError):
            sandbox.query(sql)
    for path in ("../../evals/SANDBOX_ANSWER_KEY.md", ".env", ".git/config"):
        with pytest.raises(ValueError):
            sandbox.read(path)
    with pytest.raises(ValueError):
        sandbox.call("/api/whatsapp/send")


def test_style_fix_binds_tested_revision_and_reverts_failed_deploy(product):
    settings, cases, case, root = product
    restart = []
    service = Fixes(settings, Workflow(cases), Deployer(settings, restart.append))
    attempt = service.attempt(case, "Contrast", 3)["attempt"]
    with pytest.raises(ValueError, match="passed tests"):
        service.open_pr(case, attempt, "Adjust contrast")
    service.edit(case, attempt, "app/static/styles.css", "white", "black")
    assert "white" in (root / "app/static/styles.css").read_text()
    assert service.tests(case, attempt)["passed"]
    pr = service.open_pr(case, attempt, "Adjust contrast")
    assert service.merge_pr(case, pr["pr_id"], pr["commit"])["merged"]
    assert restart == [pr["commit"]] and "black" in (root / "app/static/styles.css").read_text()
    other = service.attempt(case, "Other change", 3)["attempt"]
    service.edit(case, other, "app/static/styles.css", "black", "grey")
    assert service.tests(case, other)["passed"]
    second = service.open_pr(case, other, "Other change")
    service.workflow.set_fault("admin", "deploy", True)
    with pytest.raises(ValueError, match="reverted"):
        service.merge_pr(case, second["pr_id"], second["commit"])
    assert "black" in (root / "app/static/styles.css").read_text()


def test_python_edits_require_isolated_runner(product, monkeypatch):
    monkeypatch.delenv("TRIAGE_ISOLATED_TEST_RUNNER", raising=False)
    settings, cases, case, root = product
    service = Fixes(settings, Workflow(cases))
    attempt = service.attempt(case, "Backend change", 3)["attempt"]
    service.edit(case, attempt, "app/main.py", "value = 1", "value = 2")
    with pytest.raises(ValueError, match="isolated test runner"):
        service.tests(case, attempt)
    assert (root / "app/main.py").read_text().strip() == "value = 1"


def test_synthetic_probes_use_only_the_registered_paths(product, monkeypatch):
    _, _, _, root = product
    sandbox = Sandbox(root)
    monkeypatch.setattr(sandbox, "_send", lambda *args, **kwargs: (args, kwargs))
    route, data = sandbox.simulate_dialer("LN-1001", "collection", "19:30")
    assert route == ("POST", "/api/dialer/call") and data["json"]["at"] == "19:30"
    with pytest.raises(ValueError, match="explicit IST"):
        sandbox.simulate_dialer("LN-1001", "collection", "now")
    (root / "data/provider_state.json").write_text('{"approved_templates":["payment_reminder_v3"]}', encoding="utf-8")
    assert sandbox.approved_templates()["approved_templates"] == ["payment_reminder_v3"]
