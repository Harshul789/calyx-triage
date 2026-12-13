import pytest

from backend.memory.retrieval import lookup, refresh
from backend.runtime.learning import decide, override_classification, publish_wiki
from backend.runtime.workflow import Workflow
from backend.connectors.git_ops import git
from test_intake import setup


def test_seed_history_and_authoritative_policy_are_retrieved(setup):
    settings, cases, _ = setup
    refresh(settings, cases)
    matches = lookup(cases, "month end collection dashboard mismatch", similar=True)
    assert any("COL-204" in row["excerpt"] for row in matches)
    rules = lookup(cases, "calling hours callbacks")
    assert rules[0]["authority"] == "sources"
    assert any(row["authority"] == "wiki" for row in rules)


def test_human_override_candidates_and_wiki_commit_provenance(setup):
    settings, cases, case = setup
    workflow = Workflow(cases)
    root = settings.runtime / "knowledge"
    git(root, "init", "--quiet")
    git(root, "add", ".")
    git(root, "commit", "-m", "Knowledge seed")
    lesson = override_classification(workflow, case, "product-owner", "configuration",
                                     "Use the Winterberry template approval.")
    refresh(settings, cases)
    assert not lookup(cases, "Winterberry")
    with pytest.raises(ValueError, match="Admin"):
        decide(settings, workflow, lesson["lesson_id"], "engineer", True)
    decide(settings, workflow, lesson["lesson_id"], "admin", True)
    assert lookup(cases, "Winterberry")[0]["authority"] == "lesson"
    wiki = publish_wiki(settings, cases, case, "template-checks", "Check approved provider templates.",
                        "business rules")
    text = (root / wiki["path"]).read_text(encoding="utf-8")
    assert case in text and "source: business rules" in text
    assert git(root, "rev-list", "--count", "HEAD") == "3"
