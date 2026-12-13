import sqlite3

import pytest

from backend.connectors.git_ops import git
from backend.connectors.sandbox import Sandbox
from backend.runtime.deploy import Deployer
from backend.runtime.fixes import Fixes
from backend.runtime.workflow import Workflow
from backend.tools.investigation import tools as investigation_tools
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
    (root / "tests/test_smoke.py").write_text("def test_ok(tmp_path):\n    assert tmp_path.is_dir()\n", encoding="utf-8")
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


def test_investigation_returns_small_source_files_in_full_and_supports_line_ranges(product):
    settings, cases, case_id, root = product
    stylesheet = (root / "app/static/styles.css")
    text = "/* Existing styling */\n" * 300 + "#dialer .btn-primary { color: white; }\n"
    stylesheet.write_text(text, encoding="utf-8")
    read_file = investigation_tools(settings)["read_file"].handler
    full = read_file(cases, case_id, {"path": "app/static/styles.css"})
    assert full["evidence"] == text
    assert full["artifact_id"]
    segment = read_file(cases, case_id, {"path": "app/static/styles.css", "start_line": 301, "end_line": 301})
    assert segment["evidence"] == "#dialer .btn-primary { color: white; }\n"
    with pytest.raises(ValueError, match="line range"):
        read_file(cases, case_id, {"path": "app/static/styles.css", "start_line": 301, "end_line": 300})


def test_large_results_keep_a_valid_utf8_preview_and_full_artifact(product):
    settings, cases, case_id, root = product
    text = "₹" * 10_000
    (root / "app/static/styles.css").write_text(text, encoding="utf-8")
    result = investigation_tools(settings)["read_file"].handler(cases, case_id, {"path": "app/static/styles.css"})
    assert result["truncated"]
    assert "�" not in result["preview"]
    assert 10_000 < len(result["preview"].encode("utf-8")) <= 12_000
    with cases.connect() as db:
        filename = db.execute("SELECT filename FROM artifacts WHERE id=?", (result["artifact_id"],)).fetchone()[0]
    artifact = settings.root / "cases" / case_id / "artifacts" / filename
    assert artifact.read_text(encoding="utf-8") == '"' + text + '"'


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
    monkeypatch.delenv("TRIAGE_TRUSTED_LOCAL_SANDBOX", raising=False)
    settings, cases, case, root = product
    service = Fixes(settings, Workflow(cases))
    attempt = service.attempt(case, "Backend change", 3)["attempt"]
    service.edit(case, attempt, "app/main.py", "value = 1", "value = 2")
    with pytest.raises(ValueError, match="isolated test runner"):
        service.tests(case, attempt)
    assert (root / "app/main.py").read_text().strip() == "value = 1"


def test_trusted_python_fix_reaches_pr_and_reopen_gets_new_attempts(product, monkeypatch):
    from backend.runtime.ownership import reopen

    settings, cases, case, _ = product
    monkeypatch.delenv("TRIAGE_ISOLATED_TEST_RUNNER", raising=False)
    monkeypatch.setenv("TRIAGE_TRUSTED_LOCAL_SANDBOX", "1")
    monkeypatch.setenv("TRIAGE_TEST_PRIVATE_VALUE", "should stay in the parent")
    service = Fixes(settings, Workflow(cases))
    old = service.attempt(case, "Old fix", 1)["attempt"]
    with cases.connect(write=True) as db:
        db.execute("UPDATE cases SET status='closed' WHERE id=?", (case,))
    reopen(service.workflow, case, "requester-1", "The result is incorrect again.")
    with pytest.raises(ValueError, match="earlier investigation cycle"):
        service.tests(case, old)
    attempt = service.attempt(case, "Fix arithmetic", 1)["attempt"]
    service.edit(case, attempt, "tests/test_value.py", "", """
import os
from pathlib import Path

def test_value():
    assert "TRIAGE_TEST_PRIVATE_VALUE" not in os.environ
    assert Path("app/main.py").read_text().strip() == "value = 2"
""", new_file=True)
    assert not service.tests(case, attempt)["passed"]
    service.edit(case, attempt, "app/main.py", "value = 1", "value = 2")
    tested = service.tests(case, attempt)
    assert tested["passed"]
    assert service.open_pr(case, attempt, "Fix arithmetic")["commit"] == tested["commit"]


def test_config_can_change_an_existing_numeric_setting(product):
    settings, cases, case, root = product
    config = root / "config.yaml"
    original = "app:\n  port: 8100\nledger:\n  page_size: 20 # default\n"
    config.write_text(original, encoding="utf-8")
    git(root, "add", "config.yaml")
    git(root, "commit", "-m", "Add settings")
    base = git(root, "rev-parse", "HEAD")
    service = Fixes(settings, Workflow(cases), Deployer(settings, lambda _: None))
    with pytest.raises(ValueError, match="operator"):
        service.configure(case, "8100", "8101", base, "app.port")
    assert service.configure(case, "20", "40", base, "ledger.page_size")["updated"]
    assert config.read_text() == original.replace("20 #", "40 #")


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
