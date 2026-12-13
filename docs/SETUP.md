# Triage OS local setup

Run the commands below from the workspace root using Windows PowerShell and Python 3.11 or newer.

```powershell
python -m venv .runtime/venv
$python = '.runtime/venv/Scripts/python.exe'
& $python -m pip install -r requirements.txt
Set-Location calyx-frontend
npm ci
npm run build:connected
Set-Location ..
& $python -m backend.cli init
& $python sandbox/scripts/build.py
& $python scripts/start_all.py --api
```

Open http://127.0.0.1:8200 for Triage OS and http://127.0.0.1:8100 for the Collections Ops Console. Run the CLI in a second terminal while the supervisor is running. Set `GOOGLE_API_KEY` in the local `.env` or the environment for Gemini. Use synthetic reports.

If the default Gemini Flash model is rate-limited, set `$env:TRIAGE_GEMINI_MODEL = 'gemini-flash-lite-latest'` before starting the API to select Flash-Lite for that process.

Agent runs have no fixed step count, app-imposed Gemini request size or response token limit, or spend cap by default. Calyx still records estimated spend. Google applies the selected model's quotas and limits. For a scripted demo, set `$env:TRIAGE_DEMO_MAX_STEPS = '12'` before starting the API to limit each phase run. Optional `TRIAGE_GLOBAL_CAP_USD` and `TRIAGE_CASE_CAP_USD` settings turn on spend enforcement with a 1,536-token response allowance so Calyx can reserve an estimated amount before each call.

The API loads the Calyx build at startup. Restart the API if it was started before the connected build existed. The Calyx UI uses the seeded platform members and localhost role headers. Port 5174 is an optional Vite preview and proxies the same API. For an API running on 8200, set `$env:CALYX_API_ORIGIN = 'http://127.0.0.1:8200'` before starting Vite. Its default target in this workspace is 8201.

```powershell
& $python -m backend.cli ping
& $python -m backend.cli chat 'The collection dashboard is showing incorrect numbers.'
& $python -m backend.cli chat --case CASE_ID 'The date was 10 December and the branch was Pune.'
& $python -m backend.cli show CASE_ID
& $python -m backend.cli timeline CASE_ID
& $python -m backend.cli cost
```

Use the returned case ID in place of `CASE_ID`. The Markdown view is also available under `cases/<case-id>/case.md`. Run `& $python -m backend.cli work --case CASE_ID --limit 6` to process queued phases from the CLI. The supervisor is required for an approved deployment to the sandbox.

Run local tests without calling Gemini.

```powershell
& $python -m pytest tests
```

Use the [sandbox instructions](../sandbox/README.md) to run the Collections Ops Console. To reset generated cases and knowledge and rebuild the sandbox, stop the sandbox server and run `& $python scripts/reset_all.py`. The reset preserves the model spend ledger.

## Testing candidate Python

Set `TRIAGE_ISOLATED_TEST_RUNNER` to the absolute path of a trusted executable if you have an isolated runner available. It receives the candidate worktree path as its only argument and returns the test result as its exit code. Configure it to copy only the candidate source into a disposable environment and to deny access to platform files, secrets, and external network connections. Static changes can run the trusted baseline backend tests without this setting.

For a trusted synthetic demo on your own machine, set `$env:TRIAGE_TRUSTED_LOCAL_SANDBOX = '1'` in PowerShell before starting the backend. Python fixes then use local pytest in the candidate worktree with the same stripped environment and 120-second test timeout. The external runner takes precedence when configured. Local pytest executes candidate code with your OS permissions.

## Capture the interface walkthrough

```powershell
& $python -m pip install imageio-ffmpeg==0.8.2
& $python scripts/capture_demo.py
```
