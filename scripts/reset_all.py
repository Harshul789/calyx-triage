import argparse
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.config import Settings
from backend.memory.knowledge import initialise_knowledge
from backend.memory.store import Store


def main():
    parser = argparse.ArgumentParser(description="Rebuild generated local sandbox and platform state.")
    parser.add_argument("--changes", default="all")
    options = parser.parse_args()
    settings = Settings.load()
    subprocess.run([sys.executable, str(ROOT / "sandbox/scripts/build.py"), "--changes", options.changes],
                   cwd=ROOT, check=True)
    initialise_knowledge(settings, reset=True)
    for suffix in ("", "-wal", "-shm"):
        settings.db.with_name(settings.db.name + suffix).unlink(missing_ok=True)
    Store(settings.db).initialise()
    print("Platform database and knowledge reset.")


if __name__ == "__main__":
    main()
