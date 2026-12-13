import os
from pathlib import Path
import subprocess

from backend.memory.artifacts import case_directory


def git(root, *arguments):
    environment = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    environment.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0")
    result = subprocess.run(
        ["git", "-c", "core.hooksPath=" + os.devnull, "-c", "commit.gpgsign=false",
         "-c", "user.name=Triage OS", "-c", "user.email=triage@example.com", *arguments],
        cwd=root, env=environment, encoding="utf-8", errors="replace", capture_output=True, timeout=30,
    )
    if result.returncode:
        raise ValueError(f"Git {arguments[0]} failed: {result.stderr.strip()[:350]}")
    return result.stdout.strip()


class Worktrees:
    def __init__(self, settings):
        self.root = settings.runtime / "sandbox"
        self.base = settings.runtime / "worktrees"

    def create(self, case_id, attempt):
        case_directory(self.root.parent.parent, case_id)
        branch = f"triage/{case_id}/{attempt}"
        path = self.base / case_id / str(attempt)
        if path.resolve() != path or path.exists():
            raise ValueError("Invalid or occupied worktree path.")
        path.parent.mkdir(parents=True, exist_ok=True)
        before = git(self.root, "rev-parse", "HEAD")
        git(self.root, "worktree", "add", "-b", branch, str(path), before)
        return path, branch, before

    @staticmethod
    def edit(root, relative, old, new, *, new_file=False):
        path = Path(relative)
        target = root / path
        if (path.is_absolute() or not path.parts or path.parts[0] not in ("app", "tests")
                or target.resolve() != target or ".." in path.parts
                or path.suffix not in (".py", ".js", ".css", ".html")):
            raise ValueError("Only application or test source files in this worktree can be edited.")
        if len(new.encode("utf-8")) > 24000:
            raise ValueError("Replacement exceeds the edit limit.")
        if new_file:
            if target.exists() or path.parts[0] != "tests" or not path.name.startswith("test_"):
                raise ValueError("Only a new test file can be created.")
            target.write_text(new, encoding="utf-8", newline="\n")
            return
        source = target.read_text(encoding="utf-8")
        if not old or source.count(old) != 1:
            raise ValueError("The search text must match exactly once.")
        target.write_text(source.replace(old, new, 1), encoding="utf-8", newline="\n")

    @staticmethod
    def snapshot(root, message):
        git(root, "add", "--all")
        if git(root, "status", "--porcelain"):
            git(root, "commit", "--quiet", "-m", message)
        return git(root, "rev-parse", "HEAD")
