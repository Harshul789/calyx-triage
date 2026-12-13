from pathlib import Path
import subprocess

import pytest

from backend.config import Settings
from backend.memory.artifacts import atomic_write
from backend.memory.cases import Cases
from backend.memory.knowledge import initialise_knowledge, read_knowledge
from scripts.reset_all import reset_platform


@pytest.fixture
def workspace(tmp_path):
    settings = Settings(tmp_path, None)
    cases = Cases(settings)
    cases.initialise()
    return settings, cases


def test_case_view_tracks_superseded_items_and_artifacts(workspace):
    settings, cases = workspace
    case_id = cases.create("Check dashboard totals")
    original = cases.add_item(case_id, "decision", {"text": "Compare weekly totals"}, source="operator")
    artifact = cases.add_artifact(case_id, "Expected daily ledger extract")
    successor = cases.add_item(case_id, "decision", {"text": "Compare daily totals"}, source="requester",
                               supersedes=original, artifact=artifact)
    directory = settings.root / "cases" / case_id
    view = (directory / "case.md").read_text(encoding="utf-8")
    assert f"#{original} [superseded] Compare weekly totals" in view
    assert f"#{successor} [proposed] Compare daily totals" in view
    assert f"[artifact {artifact}](artifacts/" in view
    assert next((directory / "artifacts").iterdir()).read_text() == "Expected daily ledger extract"


def test_cannot_overwrite_agreed_decision_or_link_other_case(workspace):
    _, cases = workspace
    first = cases.create("First case")
    second = cases.create("Second case")
    agreed = cases.add_item(first, "decision", {"text": "Agreed"}, source="requester", status="agreed")
    artifact = cases.add_artifact(second, "Other case")
    with pytest.raises(ValueError, match="authorised"):
        cases.add_item(first, "decision", {"text": "Change"}, source="agent", supersedes=agreed)
    with pytest.raises(ValueError, match="belong"):
        cases.add_item(first, "fact", {"text": "Other item"}, source="agent", artifact=artifact)


def test_knowledge_has_its_own_history_and_blocks_external_files(workspace):
    settings, _ = workspace
    template = settings.root / "knowledge"
    template.mkdir()
    (template / "README.md").write_text("# Knowledge", encoding="utf-8")
    destination = initialise_knowledge(settings)
    assert read_knowledge(settings, "README.md") == "# Knowledge"
    assert subprocess.check_output(["git", "rev-list", "--count", "HEAD"], cwd=destination).strip() == b"1"
    with pytest.raises(ValueError, match="runtime knowledge"):
        read_knowledge(settings, "../../outside.md")


def test_generated_state_reset_preserves_the_global_spend_ledger(workspace):
    settings, cases = workspace
    template = settings.root / "knowledge"
    template.mkdir()
    (template / "README.md").write_text("# Knowledge", encoding="utf-8")
    case_id = cases.create("Reset")
    call_id = cases.reserve_call(run_id=None, case_id=case_id, phase="intake", model="fake",
                                 amount=10, global_cap=100, case_cap=100)
    cases.finish_call(call_id, status="ok", latency=5, cost=8)
    reset_platform(settings)
    assert cases.cost()["cost_nanos"] == 8
    assert not (settings.root / "cases" / case_id).exists()
    with pytest.raises(ValueError, match="does not exist"):
        cases.render(case_id)


def test_atomic_view_write_recovers_from_transient_file_lock(tmp_path, monkeypatch):
    path = tmp_path / "case.md"
    path.write_text("old")
    original = Path.replace
    attempts = 0

    def transient_lock(source, target):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise PermissionError("temporary sharing violation")
        return original(source, target)

    monkeypatch.setattr(Path, "replace", transient_lock)
    atomic_write(path, "new")
    assert attempts == 2 and path.read_text() == "new"
