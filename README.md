# Calyx

Calyx helps lending operations teams turn a plain-language report into an explanation, a tested fix, or a feature proposal with a record of what happened.

## Run locally

Use Git, Python 3.11+, and Node.js 20+. Create a Gemini API key, copy `.env.example` to `.env`, and set `GOOGLE_API_KEY` in your local `.env`. [Get a Gemini API key](https://ai.google.dev/gemini-api/docs/api-key)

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

| Service | Local address |
| --- | --- |
| Calyx frontend and FastAPI backend | `http://127.0.0.1:8200` |
| Collections Ops Console sandbox | `http://127.0.0.1:8100` |
| Optional Vite frontend | `http://127.0.0.1:5174` |

For the separate frontend, open a second PowerShell terminal, set `$env:CALYX_API_ORIGIN = 'http://127.0.0.1:8200'`, and run `npm --prefix calyx-frontend run dev`. The recording uses Vite on port `5174` and a separate FastAPI process on `8201`.

## Try the leaderboard demo

I built the **Collections Ops Console** as a separate lending operations sandbox with synthetic payments, a dashboard, a dialer, and an agent leaderboard.

On **10 December 2026**, **Talk time ↓** put **9:05** above **83:23**. Calyx found that the table compared the displayed durations as text. Its change sorts by elapsed seconds while keeping the `m:ss` display. After deployment, **83:23** comes first and **7:50** comes last.

| Before the fix | After deployment |
| :---: | :---: |
| <a href="docs/images/leaderboard-before.png"><img src="docs/images/leaderboard-before.png" alt="Descending leaderboard before the fix, showing 9:05 ahead of 83:23" width="360"></a> | <a href="docs/images/leaderboard-after.png"><img src="docs/images/leaderboard-after.png" alt="Descending leaderboard after deployment, with 83:23 first and 7:50 last" width="360"></a> |

1. As **Asha Rao**, start a new chat and ask Calyx to reproduce the Talk time bug, fix both sort directions, and run the sandbox tests.
2. As **Ravi Kumar**, review the tested PR in **Approvals** and approve the merge.
3. After deployment, refresh the sandbox, check both sort directions, then return to the Case Room as Asha to confirm the result.

| Request sent | PR approved and deployed | Case Room and validation |
| :---: | :---: | :---: |
| <a href="docs/images/leaderboard-request.png"><img src="docs/images/leaderboard-request.png" alt="Asha's leaderboard report and the agent's investigation and fix updates" width="235"></a> | <a href="docs/images/leaderboard-pr-approved.png"><img src="docs/images/leaderboard-pr-approved.png" alt="Approval granted and local PR 4 merged and deployed" width="235"></a> | <a href="docs/images/leaderboard-case-room.png"><img src="docs/images/leaderboard-case-room.png" alt="Case Room timeline and the request to verify the deployed fix" width="235"></a> |

[Watch the complete seven-minute demo](https://github.com/Harshul789/calyx-triage/releases/tag/demo-v1).

## Workspace roles and tests

The demo has one seeded workspace. **Requesters** Asha Rao and Nikhil Das report and verify issues. **Engineer** Ravi Kumar reviews code changes. **Product Owner** Meera Shah reviews feature requirements. **Admin** Ananya Shah oversees the demo. Use **Switch account** to try each role. Adding users to a newly connected workspace is part of the planned setup flow.

Run `& $python -m pytest tests` for the backend tests and `npm --prefix calyx-frontend test` for the frontend tests. The detailed setup covers running the sandbox tests separately.

[Business overview (PDF)](output/pdf/Calyx-Assignment-Documentation.pdf) · [Architecture overview](ARCHITECTURE.md) · [Detailed setup](docs/SETUP.md) · [Demo scenarios](docs/FUTURE_TEST_CASES.md) · [Known limitations](docs/LIMITATIONS.md)
