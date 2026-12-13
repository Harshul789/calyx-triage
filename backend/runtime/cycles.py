import json


RESTART_PHASES = {
    "bug": "bug_investigation",
    "configuration": "config_change",
    "feature": "prd_discovery",
    # A change to existing behaviour (colour, spacing, formatting) is made in code; new capabilities need a PRD.
    "enhancement": "bug_investigation",
    "duplicate": "duplicate",
    "not_a_bug": "not_a_bug",
}


def restart_phase(case):
    return RESTART_PHASES.get(json.loads(case["classification"] or "{}").get("type"), "bug_investigation")


def latest_event(db, case_id, *types):
    placeholders = ",".join("?" for _ in types)
    return db.execute(f"SELECT COALESCE(MAX(id),0) FROM events WHERE case_id=? AND type IN ({placeholders})",
                      (case_id, *types)).fetchone()[0]


def cycle_start(db, case_id):
    return latest_event(db, case_id, "case_reopened", "validation_failed")
