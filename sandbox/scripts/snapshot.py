import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from time import sleep

from build import DEFAULT_OUT, TEMPLATE, remove_readonly, selected_changes


def run(cwd, *args):
    result = subprocess.run([sys.executable, *args], cwd=cwd, capture_output=True, text=True,
                            encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    return result.stdout


def verify_runtime(root):
    from fastapi.testclient import TestClient

    sys.path.insert(0, str(root))
    from app.main import create_app

    with TestClient(create_app(root), raise_server_exceptions=False) as client:
        dec10 = {"date": "2026-12-10"}
        kpis = client.get("/api/kpis", params=dec10).json()
        ledger10 = client.get("/api/ledger", params={**dec10, "page_size": 100}).json()
        ledger09 = client.get("/api/ledger", params={"date": "2026-12-09"}).json()
        daily09 = client.get("/api/daily", params={"end_date": "2026-12-09", "days": 1}).json()[0]
        dpd = client.get("/api/dpd-buckets").status_code
        pune = client.get("/api/kpis", params={**dec10, "branch": "Pune"}).json()
        page1 = client.get("/api/ledger", params=dec10).json()["rows"]
        page2 = client.get("/api/ledger", params={**dec10, "page": 2}).json()["rows"]
        body = {"loan_id": "LN-1001"}
        sent = client.post("/api/whatsapp/send", json=body).raise_for_status().json()
        evening = client.post("/api/dialer/call", json={
            **body, "at": "20:00", "call_type": "customer_callback",
        }).raise_for_status().json()
        normal = client.post("/api/dialer/call", json={
            **body, "at": "18:00", "call_type": "collection",
        }).raise_for_status().json()

    diff10 = kpis["today_collection"] - ledger10["net_total"]
    diff09 = daily09["net_collection"] - ledger09["net_total"]
    return [
        ("10 Dec KPI minus ledger", diff10 == -31000, f"{diff10:,}"),
        ("09 Dec daily minus ledger", diff09 == 56000, f"{diff09:,}"),
        ("Collection efficiency below 10%", kpis["collection_efficiency"] < 10, f"{kpis['collection_efficiency']}%"),
        ("DPD returns HTTP 500", dpd == 500, str(dpd)),
        ("Non-DND call latency above 3,000 ms", normal["latency_ms"] > 3000, f"{normal['latency_ms']} ms"),
        ("Customer callback at 20:00 is blocked", not evening["allowed"], evening["reason"]),
        ("Collection call at 18:00 is allowed", normal["allowed"], normal["reason"]),
        ("WhatsApp provider code", sent["provider_code"] == 132001, str(sent["provider_code"])),
        ("Ledger page 2 skips one row", len(page1) == 20 and bool(page2) and
         page1[-1] == ledger10["rows"][19] and page2[0] == ledger10["rows"][21], "compare with a single full page"),
        ("KPI API applies Pune filter", pune != kpis, f"{pune['today_collection']:,} vs {kpis['today_collection']:,}"),
    ]


def main():
    DEFAULT_OUT.parent.mkdir(parents=True, exist_ok=True)
    results = []
    path = Path(tempfile.mkdtemp(prefix="sandbox-snapshot-", dir=DEFAULT_OUT.parent))
    try:

        def check(label, operation):
            try:
                operation()
            except Exception as error:
                results.append((label, False, str(error).strip()))
                return False
            results.append((label, True, ""))
            return True

        def build(selection, destination):
            run(TEMPLATE, str(TEMPLATE / "scripts" / "build.py"), "--changes", selection, "--out", str(destination))

        def tests(runtime):
            output = run(runtime, "-m", "pytest", "-q", "--basetemp", str(path / (runtime.name + "-tests")))
            if "20 passed" not in output:
                raise RuntimeError(output)

        baseline, final = path / "baseline", path / "final"
        if check("Build v1", lambda: build("none", baseline)):
            check("v1 backend tests (20)", lambda: tests(baseline))

        for change in selected_changes("all"):
            change_id = change["id"]
            check(f"{change_id} applies on its own", lambda: build(change_id, path / change_id))

        if check("Build with all changes", lambda: build("all", final)):
            check("Final backend tests (20)", lambda: tests(final))
            try:
                results.extend(json.loads(run(TEMPLATE, __file__, "--verify-runtime", str(final))))
            except Exception as error:
                results.append(("Runtime API checks", False, str(error)))
    finally:
        for attempt in range(8):
            try:
                shutil.rmtree(path, onerror=remove_readonly)
                break
            except PermissionError as error:
                if attempt == 7:
                    print(f"Could not remove temporary snapshot directory {path}: {error}", file=sys.stderr)
                else:
                    sleep(0.25)

    print(f"{'Check':<42} {'Result':<7} Detail")
    for label, ok, detail in results:
        print(f"{label:<42} {'PASS' if ok else 'FAIL':<7} {detail}")
    return 0 if all(ok for _, ok, _ in results) else 1


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--verify-runtime":
        print(json.dumps(verify_runtime(Path(sys.argv[2]))))
        sys.exit(0)
    sys.exit(main())
