import argparse
import json
from pathlib import Path
import subprocess
import sys
from time import monotonic, sleep

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.config import Settings
from backend.connectors.git_ops import git
from backend.connectors.sandbox import Sandbox
from backend.memory.artifacts import atomic_write


def stop(child):
    if child and child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=6)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait(timeout=4)


def supervise(settings, api=False):
    sandbox = settings.runtime / "sandbox"
    status_path = settings.runtime / "sandbox-status.json"
    request_path = settings.runtime / "sandbox-restart.json"
    http = Sandbox(sandbox)
    try:
        healthy = http.call("/api/health")
    except ValueError:
        healthy = None
    if healthy:
        raise SystemExit("Port 8100 already has a service. Stop its launcher before starting this supervisor.")
    revision = git(sandbox, "rev-parse", "HEAD")
    request_path.unlink(missing_ok=True)
    child = None
    server = None
    token = None
    try:
        if api:
            server = subprocess.Popen([sys.executable, "-m", "uvicorn", "backend.api.main:app",
                                       "--host", "127.0.0.1", "--port", "8200"], cwd=settings.root)
        while True:
            stop(child)
            child = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app",
                                      "--host", "127.0.0.1", "--port", "8100"], cwd=sandbox)
            deadline = monotonic() + 12
            ok = False
            while monotonic() < deadline and child.poll() is None:
                try:
                    if http.call("/api/health")["status"] == 200:
                        ok = True
                        break
                except ValueError:
                    pass
                sleep(.3)
            atomic_write(status_path, json.dumps({"token": token, "commit": revision, "ok": ok}))
            if token is None and not ok:
                raise SystemExit("The sandbox failed its initial health check.")
            while True:
                if request_path.exists():
                    request = json.loads(request_path.read_text(encoding="utf-8"))
                    if request["token"] != token:
                        token, revision = request["token"], request["commit"]
                        if git(sandbox, "rev-parse", "HEAD") != revision:
                            atomic_write(status_path, json.dumps({"token": token, "commit": revision, "ok": False}))
                            continue
                        break
                sleep(.25)
    except KeyboardInterrupt:
        pass
    finally:
        stop(server)
        stop(child)
        status_path.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Supervise the local collections sandbox.")
    parser.add_argument("--api", action="store_true", help="Also serve the platform API once installed.")
    options = parser.parse_args()
    supervise(Settings.load(), api=options.api)
