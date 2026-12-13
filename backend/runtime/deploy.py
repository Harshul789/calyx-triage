import json
from pathlib import Path
from time import monotonic, sleep
from uuid import uuid4

from backend.connectors.git_ops import git
from backend.connectors.sandbox import Sandbox
from backend.memory.artifacts import atomic_write


class Deployer:
    def __init__(self, settings, restart=None):
        self.runtime = settings.runtime
        self.root = self.runtime / "sandbox"
        self.supervised = restart is None
        self.restart = restart or self.restart_supervised

    def restart_supervised(self, commit):
        status_path = self.runtime / "sandbox-status.json"
        if not status_path.exists():
            raise ValueError("Start the sandbox supervisor before deploying.")
        token = uuid4().hex
        atomic_write(self.runtime / "sandbox-restart.json", json.dumps({"token": token, "commit": commit}))
        deadline = monotonic() + 18
        while monotonic() < deadline:
            status = json.loads(status_path.read_text(encoding="utf-8"))
            if status.get("token") == token:
                if status.get("commit") == commit and status.get("ok"):
                    return
                raise ValueError("Restart failed its health check.")
            sleep(.2)
        raise ValueError("Sandbox supervisor did not acknowledge the restart.")

    def merge(self, base, commit, *, fail=False):
        if git(self.root, "status", "--porcelain"):
            raise ValueError("The sandbox checkout is dirty.")
        current = git(self.root, "rev-parse", "HEAD")
        if self.supervised:
            status = self.runtime / "sandbox-status.json"
            if not status.is_file():
                raise ValueError("Start the sandbox supervisor before deploying.")
            observed = json.loads(status.read_text(encoding="utf-8"))
            if not observed.get("ok") or observed.get("commit") != current:
                raise ValueError("The supervisor has not confirmed the current sandbox revision.")
        if current == commit:
            self.restart(commit)
            return commit
        if current != base or git(self.root, "rev-list", "--count", f"{base}..{commit}") != "1":
            raise ValueError("The sandbox base changed. Open a new tested proposal.")
        git(self.root, "merge", "--ff-only", commit)
        try:
            if fail:
                raise ValueError("Injected deployment failure.")
            self.restart(commit)
        except (ValueError, OSError) as error:
            git(self.root, "revert", "--no-edit", commit)
            try:
                self.restart(git(self.root, "rev-parse", "HEAD"))
            except (ValueError, OSError) as rollback_error:
                raise ValueError(f"Sandbox commit reverted. Restart of the restored version failed: {rollback_error}") from None
            raise ValueError(f"Deployment failed and the sandbox commit was reverted: {error}") from None
        return commit
