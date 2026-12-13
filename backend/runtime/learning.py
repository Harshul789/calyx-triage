import json
import re

import yaml

from backend.connectors.git_ops import git
from backend.memory.artifacts import atomic_write
from backend.memory.cases import encode, now
from backend.memory.retrieval import refresh


def save_candidate(cases, case_id, text, tags, actor="agent"):
    with cases.connect(write=True) as db:
        cases.require(db, case_id)
        lesson_id = db.execute("""
            INSERT INTO lessons (case_id,text,tags,created_at) VALUES (?,?,?,?)
            """, (case_id, text, encode(tags), now())).lastrowid
        cases._event(db, case_id, "lesson_proposed", actor, {"lesson_id": lesson_id})
    cases.render(case_id)
    return lesson_id


def decide(settings, workflow, lesson_id, actor, accepted):
    with workflow.cases.connect(write=True) as db:
        if workflow.role(db, actor) != "admin":
            raise ValueError("Lessons require Admin approval.")
        lesson = db.execute("SELECT * FROM lessons WHERE id=? AND status='candidate'", (lesson_id,)).fetchone()
        if not lesson:
            raise ValueError("Unknown pending lesson.")
        status = "approved" if accepted else "rejected"
        if accepted:
            root = settings.runtime / "knowledge"
            path = root / "lessons" / "approved" / f"{lesson_id}.md"
            if path.resolve() != path:
                raise ValueError("Lesson path must be inside runtime knowledge.")
            frontmatter = yaml.safe_dump({"case": lesson["case_id"], "approved_by": actor,
                                          "tags": json.loads(lesson["tags"])}, sort_keys=True)
            atomic_write(path, "---\n" + frontmatter + "---\n\n" + lesson["text"] + "\n")
            git(root, "add", "--", str(path))
            if git(root, "status", "--porcelain", "--", str(path)):
                git(root, "commit", "--only", "-m", f"docs(learning): approve lesson {lesson_id}", "--", str(path))
        db.execute("UPDATE lessons SET status=?,decided_by=? WHERE id=?", (status, actor, lesson_id))
        workflow.cases._event(db, lesson["case_id"], "lesson_" + status, actor, {"lesson_id": lesson_id})
    refresh(settings, workflow.cases)
    return {"id": lesson_id, "status": status}


def publish_wiki(settings, cases, case_id, slug, body, source):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,59}", slug):
        raise ValueError("Use a lowercase wiki slug.")
    if not source.strip() or body.startswith("---"):
        raise ValueError("Describe the source. Provenance is supplied by the engine.")
    root = settings.runtime / "knowledge"
    path = root / "products/collections-app/wiki" / (slug + ".md")
    if path.resolve() != path:
        raise ValueError("Wiki write is outside the registered wiki.")
    with cases.connect(write=True) as db:
        cases.require(db, case_id)
        clock = db.execute('SELECT "current_time" FROM clock').fetchone()[0]
        provenance = yaml.safe_dump({"case": case_id, "source": source, "date": clock[:10]}, sort_keys=True)
        atomic_write(path, "---\n" + provenance + "---\n\n" + body + "\n")
        git(root, "add", "--", str(path))
        if git(root, "status", "--porcelain", "--", str(path)):
            git(root, "commit", "--only", "-m", f"docs(wiki): update {slug}", "--", str(path))
        cases._event(db, case_id, "wiki_updated", "agent", {"slug": slug, "source": source})
    refresh(settings, cases)
    return {"path": path.relative_to(root).as_posix()}


def close_reflection(db, cases, case_id):
    case = cases.require(db, case_id)
    evidence = []
    for row in db.execute("SELECT payload FROM case_items WHERE case_id=? AND kind='fact' ORDER BY id DESC LIMIT 5",
                          (case_id,)):
        evidence.append(json.loads(row["payload"]).get("text", ""))
    summary = " ".join([case["title"], case["problem"] or "", *reversed(evidence)]).strip()
    db.execute("DELETE FROM cases_fts WHERE source=?", (case_id,))
    db.execute("INSERT INTO cases_fts(source,body) VALUES (?,?)", (case_id, summary))
    cases._event(db, case_id, "case_summary_saved", "engine", {"summary": summary})
    if evidence:
        db.execute("INSERT INTO lessons(case_id,text,tags,created_at) VALUES (?,?,?,?)",
                   (case_id, "Evidence to review after resolution: " + evidence[0],
                    encode([case["product_id"], case["phase"]]), now()))


def override_classification(workflow, case_id, actor, category, reason):
    if category not in ("bug", "configuration", "feature", "enhancement", "not_a_bug", "duplicate", "unknown"):
        raise ValueError("Unsupported classification.")
    if not reason.strip():
        raise ValueError("Explain the correction.")
    cases = workflow.cases
    with cases.connect(write=True) as db:
        if workflow.role(db, actor) not in ("product_owner", "admin"):
            raise ValueError("Classification overrides require Product Owner or Admin.")
        case = cases.require(db, case_id)
        previous = json.loads(case["classification"] or "{}")
        changed = {"type": category, "confidence": 1, "reasoning": reason}
        db.execute("UPDATE cases SET classification=? WHERE id=?", (encode(changed), case_id))
        cases._event(db, case_id, "human_override", actor, {"prior": previous, "classification": changed})
        lesson = db.execute("INSERT INTO lessons(case_id,text,tags,created_at) VALUES (?,?,?,?)",
                            (case_id, f"Classification corrected to {category}: {reason}",
                             encode([case["product_id"], case["phase"], category]), now())).lastrowid
    cases.render(case_id)
    return {"lesson_id": lesson}
