from pathlib import Path
import shutil
import stat
import subprocess


def _remove_readonly(function, path, error):
    if not isinstance(error[1], PermissionError):
        raise error[1]
    Path(path).chmod(stat.S_IWRITE)
    function(path)


def initialise_knowledge(settings, *, reset=False):
    template = settings.root / "knowledge"
    destination = settings.runtime / "knowledge"
    if destination.resolve() != destination:
        raise ValueError("Knowledge must stay within the local runtime.")
    if destination.exists():
        if not reset:
            if not (destination / ".git").is_dir():
                raise ValueError("Runtime knowledge directory is missing its Git repository.")
            return destination
        shutil.rmtree(destination, onerror=_remove_readonly)
    shutil.copytree(template, destination)
    subprocess.run(["git", "init", "--quiet", "--initial-branch=main"], cwd=destination, check=True)
    subprocess.run(["git", "add", "--all"], cwd=destination, check=True)
    subprocess.run(["git", "-c", "user.name=Triage OS", "-c", "user.email=triage@example.com",
                    "-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "chore: seed triage knowledge"],
                   cwd=destination, check=True)
    return destination


def read_knowledge(settings, relative_path):
    root = settings.runtime / "knowledge"
    if root.resolve() != root:
        raise ValueError("Knowledge must stay within its runtime repository.")
    target = (root / relative_path).resolve()
    if not target.is_relative_to(root) or ".git" in target.relative_to(root).parts or target.suffix != ".md":
        raise ValueError("Read only Markdown within runtime knowledge.")
    return target.read_text(encoding="utf-8")
