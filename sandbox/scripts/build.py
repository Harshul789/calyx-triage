import argparse
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import yaml


TEMPLATE = Path(__file__).resolve().parents[1]
DEFAULT_OUT = TEMPLATE.parent / ".runtime" / "sandbox"
CHANGES = TEMPLATE / "changes"
# (template file, runtime name): the template README documents the build and stays out of the runtime
FILES = (("RUNTIME_README.md", "README.md"), ("requirements.txt", "requirements.txt"),
         ("config.yaml", "config.yaml"), ("business_rules.md", "business_rules.md"))
DIRECTORIES = ("app", "tests", "seed")
MARKER = "collections-sandbox-runtime"


def git(cwd, *args, identity=None):
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    if identity:
        author, email, date = identity
        env.update(GIT_AUTHOR_NAME=author, GIT_AUTHOR_EMAIL=email, GIT_AUTHOR_DATE=date,
                   GIT_COMMITTER_NAME=author, GIT_COMMITTER_EMAIL=email, GIT_COMMITTER_DATE=date)
    subprocess.run(["git", *args], cwd=cwd, env=env, check=True)


def commit(out, message, author, date):
    first, last = author.lower().split()
    git(out, "add", "--all")
    git(out, "-c", "commit.gpgsign=false", "commit", "--quiet", "-m", message,
        identity=(author, f"{first}.{last[0]}@example.com", f"{date}T12:00:00+05:30"))


def remove_readonly(function, path, error):
    if not isinstance(error[1], PermissionError):
        raise error[1]
    os.chmod(path, stat.S_IWRITE)
    function(path)


def selected_changes(selection):
    changes = yaml.safe_load((CHANGES / "changes.yaml").read_text(encoding="utf-8"))
    if selection == "all":
        return changes
    if selection == "none":
        return []
    requested = {value.strip().upper() for value in selection.split(",")}
    unknown = requested - {change["id"] for change in changes}
    if unknown:
        raise ValueError("Unknown change IDs: " + ", ".join(sorted(unknown)))
    return [change for change in changes if change["id"] in requested]


def build(out, selection):
    changes = selected_changes(selection)
    out = out.resolve()
    if out == TEMPLATE or out.is_relative_to(TEMPLATE) or TEMPLATE.is_relative_to(out):
        raise ValueError(f"Runtime must be outside the template and its parents: {out}")
    if out.exists():
        if not out.is_dir():
            raise ValueError(f"Runtime output must be a directory: {out}")
        if any(out.iterdir()) and not (out / ".git" / MARKER).is_file():
            raise ValueError(f"Will only replace an existing generated runtime: {out}")
        shutil.rmtree(out, onerror=remove_readonly)
    out.mkdir(parents=True)
    for source, target in FILES:
        shutil.copyfile(TEMPLATE / source, out / target)
    for dirname in DIRECTORIES:
        shutil.copytree(TEMPLATE / dirname, out / dirname,
                        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    (out / ".gitignore").write_text("/data/\n/logs/\n__pycache__/\n.pytest_cache/\n", encoding="utf-8", newline="\n")

    git(out, "init", "--quiet", "--initial-branch=main", "--template=", "--object-format=sha1")
    (out / ".git" / MARKER).touch()
    for key, value in (("user.name", "Collections Engineering"), ("user.email", "collections.eng@example.com"),
                       ("core.autocrlf", "false")):
        git(out, "config", "--local", key, value)
    commit(out, "feat: collections ops console v1", "Collections Engineering", "2026-11-01")
    git(out, "tag", "v1")

    for change in changes:
        git(out, "apply", "--whitespace=error", str(CHANGES / (change["id"] + ".patch")))
        commit(out, change["message"], change["author"], change["date"])
    git(out, "tag", "pristine")

    for module in ("seed.seed_data", "seed.generate_logs"):
        subprocess.run([sys.executable, "-m", module], cwd=out, check=True)
    print(f"Built {out} with {len(changes) + 1} commits (v1, pristine).")


def main():
    parser = argparse.ArgumentParser(description="Build the Collections Ops Console runtime.")
    parser.add_argument("--changes", default="all", help="all, none, or comma-separated CR IDs")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    try:
        build(args.out, args.changes)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Build failed: {error}\n")


if __name__ == "__main__":
    main()
