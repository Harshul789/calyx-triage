import argparse
from pathlib import Path
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.config import Settings
from backend.memory.artifacts import case_directory
from backend.memory.knowledge import initialise_knowledge
from backend.memory.store import Store


def reset_platform(settings):
    initialise_knowledge(settings, reset=True)
    store = Store(settings.db)
    store.initialise()
    with store.connect(write=True) as db:
        case_ids = [row["id"] for row in db.execute("SELECT id FROM cases")]
        for table in ("queue", "approvals", "followups", "runs", "events", "messages", "case_stakeholders", "lessons",
                      "conflicts", "notifications", "prd_versions", "tickets", "case_items", "prs", "fix_attempts", "artifacts",
                      "cases", "runtime_settings", "knowledge_fts", "cases_fts"):
            db.execute(f"DELETE FROM {table}")
        db.execute("UPDATE clock SET current_time='2026-12-10T09:00:00+05:30'")
    for case_id in case_ids:
        directory = case_directory(settings.root, case_id)
        if directory.exists():
            shutil.rmtree(directory)


def main():
    parser = argparse.ArgumentParser(description="Rebuild generated local sandbox and platform state.")
    parser.add_argument("--changes", default="all")
    options = parser.parse_args()
    settings = Settings.load()
    subprocess.run([sys.executable, str(ROOT / "sandbox/scripts/build.py"), "--changes", options.changes],
                   cwd=ROOT, check=True)
    reset_platform(settings)
    print("Platform cases and knowledge reset. The Gemini spend ledger was retained.")


if __name__ == "__main__":
    main()
