import argparse
import subprocess
import sys
from pathlib import Path

import yaml

from build import DEFAULT_OUT


def main():
    parser = argparse.ArgumentParser(description="Run the Collections Ops Console.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--reload", action="store_true")
    args = parser.parse_args()
    runtime = args.out.resolve()
    if not (runtime / "config.yaml").is_file():
        parser.exit(1, f"Build the runtime first: {runtime}\n")
    settings = yaml.safe_load((runtime / "config.yaml").read_text(encoding="utf-8"))
    command = [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
               "--port", str(settings["app"]["port"])]
    if args.reload:
        command.append("--reload")
    try:
        return subprocess.run(command, cwd=runtime).returncode
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
