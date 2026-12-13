# Calyx

Calyx helps lending operations teams report problems in plain language. If a dashboard number looks wrong or a screen behaves unexpectedly, a requester can describe what they see in chat. Calyx checks the application and its business rules, explains what it found, and prepares a tested fix or a feature proposal for the team to review. The case keeps the conversation, evidence, and decisions together so the requester can check how the issue was resolved.

## Recorded demo

I created a **Demo Workspace** and connected it to the **Collections Ops Console**, a separate local lending operations sandbox with synthetic payments, a dashboard, a dialer, and an agent leaderboard. The walkthrough follows a leaderboard sorting bug from the first report through engineering approval and verification. Click the landing page below to [watch the recorded demo](https://github.com/Harshul789/calyx-triage/releases/tag/demo-v1).

[![Calyx landing page. Click to watch the recorded demo.](docs/images/calyx-landing-demo-preview.png)](https://github.com/Harshul789/calyx-triage/releases/tag/demo-v1)

## Run locally

Use Git, Python 3.11+, and Node.js 20+. Copy `.env.example` to `.env` and set `GOOGLE_API_KEY` there for live Gemini requests. [Get a Gemini API key](https://ai.google.dev/gemini-api/docs/api-key)

From the repository root in PowerShell, run:

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
# Set GOOGLE_API_KEY in .env before starting the backend.
python -m venv .runtime/venv
$python = (Resolve-Path .runtime/venv/Scripts/python.exe).Path
& $python -m pip install -r requirements.txt
npm --prefix calyx-frontend ci
npm --prefix calyx-frontend run build:connected
& $python -m backend.cli init
& $python sandbox/scripts/build.py
& $python scripts/start_all.py --api
```

Calyx serves the **frontend** at `http://127.0.0.1:8200`, the **FastAPI backend** under `http://127.0.0.1:8200/api`, and the **Collections Ops Console** at `http://127.0.0.1:8100`.

## Try and test it

The demo workspace has four personas. A **Requester** (Asha Rao or Nikhil Das) reports issues and verifies outcomes. An **Engineer** (Ravi Kumar) reviews and approves tested fixes. A **Product Owner** (Meera Shah) reviews feature requirements. An **Admin** (Ananya Shah) oversees the demo workspace.

1. Sign in as a **Requester**, start a chat, and paste a prompt from the [demo scenarios and future test cases](docs/FUTURE_TEST_CASES.md). Open **Agent activity** to follow what Calyx checks.
2. For a proposed fix, use **Switch account** to become the **Engineer** (Ravi Kumar). Review the tests and approve the merge under **Approvals**. For a feature request, switch to the **Product Owner** to review the requirements.
3. For a deployed fix, refresh the sandbox, verify the result, and switch back to the **Requester** to confirm the resolution in the Case Room.

### What changed in the recording

On **10 December 2026**, the leaderboard showed **9:05** above **83:23** even though it was sorted by longest Talk time first. Calyx found that the table compared durations as text. The fix sorts by elapsed seconds and preserves the minutes-and-seconds display. After deployment, **83:23** appears first and **7:50** appears last.

**Before and after the fix**

<p>
  <a href="docs/images/leaderboard-before.png"><img src="docs/images/leaderboard-before.png" alt="Before the fix, 9:05 ranks above 83:23" width="360"></a>
  <a href="docs/images/leaderboard-after.png"><img src="docs/images/leaderboard-after.png" alt="After the fix, 83:23 is first and 7:50 is last" width="360"></a>
</p>

**Requester report → Engineer approval → Case Room verification**

<p>
  <a href="docs/images/leaderboard-request.png"><img src="docs/images/leaderboard-request.png" alt="Requester submits the leaderboard issue and Calyx starts investigating" width="235"></a>
  <a href="docs/images/leaderboard-pr-approved.png"><img src="docs/images/leaderboard-pr-approved.png" alt="Engineer approves the tested change and the PR is deployed" width="235"></a>
  <a href="docs/images/leaderboard-case-room.png"><img src="docs/images/leaderboard-case-room.png" alt="The Case Room records deployment and asks the requester to verify the fix" width="235"></a>
</p>

Run `& $python -m pytest tests` for the backend tests and `npm --prefix calyx-frontend test` for the frontend tests. See the detailed setup for the sandbox tests.

[Business overview (PDF)](output/pdf/Calyx-Assignment-Documentation.pdf) · [Architecture overview](ARCHITECTURE.md) · [Detailed setup](docs/SETUP.md) · [Demo scenarios](docs/FUTURE_TEST_CASES.md) · [Known limitations](docs/LIMITATIONS.md)
