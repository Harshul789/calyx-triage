# Calyx

Calyx is an AI-assisted triage workspace for lending operations. Describe a problem in plain language and Calyx gathers evidence from a synthetic Collections Ops Console, explains what it finds, and can prepare a tested change or a product requirements document for review.

The policy gate can stop actions prompted by an inappropriate request when the action falls outside the active playbook, the user's role, or the approval rules. This workspace uses synthetic data and local demo accounts.

## Run locally

Use Git, Python 3.11 or later, and Node.js 20 or later. Run these commands in PowerShell from the repository root.

```powershell
Copy-Item .env.example .env
# Open .env and set GOOGLE_API_KEY for live Gemini requests.
python -m venv .runtime/venv
$python = (Resolve-Path .runtime/venv/Scripts/python.exe).Path
& $python -m pip install -r requirements.txt
npm --prefix calyx-frontend ci
npm --prefix calyx-frontend run build:connected
& $python -m backend.cli init
& $python sandbox/scripts/build.py
& $python scripts/start_all.py --api
```

The supervisor starts the [Collections Ops Console](http://127.0.0.1:8100) and [Calyx with its FastAPI backend](http://127.0.0.1:8200). For frontend development, open another terminal, set `$env:CALYX_API_ORIGIN = 'http://127.0.0.1:8200'`, and run `npm --prefix calyx-frontend run dev`. Vite serves the UI at [port 5174](http://127.0.0.1:5174).

To run the sandbox by itself after building it, stop the supervisor and run `& $python sandbox/scripts/run.py`. Use the supervisor for deployments because it restarts the sandbox and checks its health.

## Try and test it

1. Sign in as **Asha Rao**, a Requester who reports issues and confirms outcomes. Start a chat and ask Calyx to make the Dialer Call button dark purple with white text while preserving Send reminder. Ask it to run the sandbox tests and request engineering review.
2. Switch to **Ravi Kumar**, the Engineer, to review the exact tested change in **Approvals**. **Meera Shah**, the Product Owner, reviews feature requirements. **Ananya Shah**, the Admin, oversees the demo workspace.
3. After deployment, refresh the sandbox and check both buttons. Switch back to the requester and choose **Confirm resolution**.

Run these checks from the repository root. They use local test fixtures.

```powershell
& $python -m pytest tests
npm --prefix calyx-frontend test
Push-Location .runtime/sandbox
& $python -m pytest
Pop-Location
```

[Architecture overview](ARCHITECTURE.md) · [Detailed setup](docs/SETUP.md) · [Demo scenarios](docs/FUTURE_TEST_CASES.md) · [Known limitations](docs/LIMITATIONS.md)
