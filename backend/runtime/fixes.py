import os
from pathlib import Path
import shutil
import subprocess
import sys

import yaml

from backend.connectors.git_ops import Worktrees, git
from backend.memory.cases import now
from .deploy import Deployer


class Fixes:
    def __init__(self, settings, workflow, deployer=None):
        self.settings = settings
        self.workflow = workflow
        self.cases = workflow.cases
        self.trees = Worktrees(settings)
        self.deployer = deployer or Deployer(settings)

    def attempt(self, case_id, hypothesis, max_attempts):
        with self.cases.connect(write=True) as db:
            self.cases.require(db, case_id)
            if db.execute("SELECT COUNT(*) FROM fix_attempts WHERE case_id=?", (case_id,)).fetchone()[0] >= max_attempts:
                raise ValueError("This case exhausted the allowed fix attempts.")
            cursor = db.execute("INSERT INTO fix_attempts(case_id,hypothesis,created_at) VALUES(?,?,?)",
                                (case_id, hypothesis, now()))
            attempt = cursor.lastrowid
            path, branch, base = self.trees.create(case_id, attempt)
            db.execute("UPDATE fix_attempts SET branch=?,base_commit=? WHERE id=?", (branch, base, attempt))
            self.cases._event(db, case_id, "fix_attempt_started", "agent",
                              {"attempt": attempt, "branch": branch, "hypothesis": hypothesis})
        self.cases.render(case_id)
        return {"attempt": attempt, "branch": branch}

    def get_attempt(self, db, case, attempt):
        row = db.execute("SELECT * FROM fix_attempts WHERE id=? AND case_id=?", (attempt, case)).fetchone()
        if not row:
            raise ValueError("Unknown fix attempt for this case.")
        return row

    def path(self, case_id, attempt):
        root = self.trees.base / case_id / str(attempt)
        if root.resolve() != root or not root.is_dir():
            raise ValueError("Fix worktree is unavailable.")
        return root

    def edit(self, case_id, attempt, relative, before, after, *, new_file=False):
        with self.cases.connect(write=True) as db:
            row = self.get_attempt(db, case_id, attempt)
            if row["status"] == "review":
                raise ValueError("Open a new attempt after a reviewed commit.")
            self.trees.edit(self.path(case_id, attempt), relative, before, after, new_file=new_file)
            db.execute("UPDATE fix_attempts SET test_commit=NULL,status='editing' WHERE id=?", (attempt,))
            self.cases._event(db, case_id, "worktree_edit", "agent", {"attempt": attempt, "file": relative})
        self.cases.render(case_id)
        return {"file": relative, "attempt": attempt}

    def _test_command(self, root, changed):
        external = os.environ.get("TRIAGE_ISOLATED_TEST_RUNNER")
        if any(path.endswith(".py") for path in changed):
            if not external:
                raise ValueError("Python edits require a configured isolated test runner. No candidate code was executed.")
            executable = Path(external)
            if not executable.is_absolute() or not executable.is_file() or executable.suffix.lower() in (".ps1", ".cmd", ".bat"):
                raise ValueError("Configure TRIAGE_ISOLATED_TEST_RUNNER as the absolute path of a trusted executable.")
            return [str(executable), str(root)]
        return [sys.executable, "-m", "pytest", "-q", "--basetemp", str(root / ".pytest_cache" / "triage")]

    def tests(self, case_id, attempt):
        with self.cases.connect() as db:
            row = self.get_attempt(db, case_id, attempt)
            if row["status"] == "review":
                raise ValueError("This attempt is already in review.")
        root = self.path(case_id, attempt)
        git(root, "add", "--all")
        changed = git(root, "diff", "--cached", "--name-only", row["base_commit"]).splitlines()
        if not changed:
            raise ValueError("Make a change before testing.")
        command = self._test_command(root, changed)
        forced = self.workflow.consume_fault("tests")
        environment = {key: value for key, value in os.environ.items()
                       if key.lower() in ("path", "systemroot", "windir", "comspec", "pathext", "temp", "tmp", "lang")}
        environment.update(PYTHONUTF8="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
        try:
            completed = None if forced else subprocess.run(
                command, cwd=root, env=environment, capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=120,
            )
            passed = bool(completed and completed.returncode == 0)
            output = (completed.stdout + completed.stderr)[:30000] if completed else "Injected test failure."
            if passed and any(path.endswith(".js") for path in changed) and shutil.which("node"):
                for filename in changed:
                    if filename.endswith(".js"):
                        js = subprocess.run(["node", "--check", filename], cwd=root, env=environment,
                                            capture_output=True, text=True, timeout=10)
                        passed = passed and js.returncode == 0
                        output += js.stdout + js.stderr
        except subprocess.TimeoutExpired:
            passed, output = False, "Test command exceeded its time limit."
        artifact = self.cases.add_artifact(case_id, output)
        commit = self.trees.snapshot(root, "fix: address reported collections issue") if passed else None
        if commit:
            # Collapse revisions to the original base so promotion and rollback operate on one commit.
            base = row["base_commit"]
            if git(root, "rev-list", "--count", f"{base}..{commit}") != "1":
                git(root, "reset", "--soft", base)
                commit = self.trees.snapshot(root, "fix: address reported collections issue")
        with self.cases.connect(write=True) as db:
            db.execute("UPDATE fix_attempts SET status=?,test_commit=?,test_artifact=? WHERE id=?",
                       ("tested" if passed else "failed", commit, artifact, attempt))
            self.cases._event(db, case_id, "tests_passed" if passed else "fix_failed", "engine",
                              {"attempt": attempt, "commit": commit, "artifact_id": artifact})
        self.cases.render(case_id)
        return {"passed": passed, "artifact_id": artifact, "preview": output[-900:], "commit": commit}

    def open_pr(self, case_id, attempt, title):
        with self.cases.connect(write=True) as db:
            row = self.get_attempt(db, case_id, attempt)
            root = self.path(case_id, attempt)
            commit = row["test_commit"]
            if row["status"] not in ("tested", "review") or not commit or git(root, "status", "--porcelain") or (
                git(root, "rev-parse", "HEAD") != commit
            ):
                raise ValueError("The current worktree must match the exact commit that passed tests.")
            existing = db.execute("SELECT id FROM prs WHERE attempt_id=?", (attempt,)).fetchone()
            if existing:
                return {"pr_id": existing[0], "commit": commit}
            diff = git(root, "diff", row["base_commit"], commit)
        artifact = self.cases.add_artifact(case_id, diff)
        with self.cases.connect(write=True) as db:
            db.execute("""
                INSERT OR IGNORE INTO prs (case_id,attempt_id,title,base_commit,commit_sha,diff_artifact,test_artifact)
                VALUES (?,?,?,?,?,?,?)
                """, (case_id, attempt, title, row["base_commit"], commit, artifact, row["test_artifact"]))
            pr_id = db.execute("SELECT id FROM prs WHERE attempt_id=?", (attempt,)).fetchone()[0]
            db.execute("UPDATE fix_attempts SET status='review' WHERE id=?", (attempt,))
            self.cases._event(db, case_id, "ready_for_review", "agent", {"pr_id": pr_id, "commit": commit})
        self.cases.render(case_id)
        return {"pr_id": pr_id, "commit": commit, "diff_artifact": artifact}

    def merge_pr(self, case_id, pr_id, commit):
        with self.cases.connect() as db:
            pr = db.execute("SELECT * FROM prs WHERE id=? AND case_id=? AND commit_sha=?",
                            (pr_id, case_id, commit)).fetchone()
        if not pr or pr["status"] not in ("open", "merged"):
            raise ValueError("Approval does not match an open PR and its tested commit.")
        if pr["status"] == "merged":
            return {"merged": True, "commit": commit}
        try:
            self.deployer.merge(pr["base_commit"], commit, fail=self.workflow.consume_fault("deploy"))
        except ValueError as error:
            with self.cases.connect(write=True) as db:
                db.execute("UPDATE prs SET status='failed' WHERE id=?", (pr_id,))
                db.execute("UPDATE cases SET phase='bug_investigation',status='escalated' WHERE id=?", (case_id,))
                self.cases._event(db, case_id, "deploy_failed", "engine", {"pr_id": pr_id, "reason": str(error)})
            raise
        with self.cases.connect(write=True) as db:
            db.execute("UPDATE prs SET status='merged' WHERE id=?", (pr_id,))
            for event in ("approved", "delivery_ready"):
                self.cases._event(db, case_id, event, "engine", {"pr_id": pr_id, "commit": commit})
        self.cases.render(case_id)
        return {"merged": True, "commit": commit}

    def configure(self, case_id, current, replacement, base):
        if git(self.trees.root, "rev-parse", "HEAD") != base:
            raise ValueError("Config approval no longer matches the live revision.")
        config = self.trees.root / "config.yaml"
        state = yaml.safe_load((self.trees.root / "data" / "provider_state.json").read_text(encoding="utf-8"))
        old = yaml.safe_load(config.read_text(encoding="utf-8"))["whatsapp"]["reminder_template"]
        if old != current or current == replacement or replacement not in state.get("approved_templates", []):
            raise ValueError("Current value or provider approval does not match the requested change.")
        attempt = self.attempt(case_id, "Approved WhatsApp template update", 20)["attempt"]
        work = self.path(case_id, attempt)
        path = work / "config.yaml"
        text = path.read_text(encoding="utf-8")
        original = "  reminder_template: " + current
        if text.count(original) != 1:
            raise ValueError("The expected config line could not be located.")
        path.write_text(text.replace(original, "  reminder_template: " + replacement), encoding="utf-8", newline="\n")
        commit = self.trees.snapshot(work, "fix(config): update approved WhatsApp reminder template")
        self.deployer.merge(base, commit, fail=self.workflow.consume_fault("deploy"))
        self.cases.event(case_id, "approved", "engine", {"commit": commit, "template": replacement})
        return {"updated": True, "commit": commit}
