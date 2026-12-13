# Triage OS local setup

Run the commands below from the workspace root using Windows PowerShell and Python 3.11 or newer.

```powershell
python -m venv .runtime/venv
$python = '.runtime/venv/Scripts/python.exe'
& $python -m pip install -r requirements.txt
& $python -m backend.cli init
& $python -m backend.cli ping --mode fake
```

For the live intake demo, set `GOOGLE_API_KEY` in the local `.env` or in the environment. Use synthetic reports with Gemini.

```powershell
& $python -m backend.cli ping
& $python -m backend.cli chat 'The collection dashboard is showing incorrect numbers.'
& $python -m backend.cli chat --case CASE_ID 'The date was 10 December and the branch was Pune.'
& $python -m backend.cli show CASE_ID
& $python -m backend.cli timeline CASE_ID
& $python -m backend.cli cost
```

Use the returned case ID in place of `CASE_ID`. The Markdown view is also available under `cases/<case-id>/case.md`. The current CLI covers intake, case memory, the execution gate, and model accounting. Full workflow transitions and approvals belong to Phase 3.

Run local tests without calling Gemini.

```powershell
& $python -m pytest tests
```

Use the [sandbox instructions](../sandbox/README.md) to run the Collections Ops Console. To reset generated cases and knowledge and rebuild the sandbox, stop the sandbox server and run `& $python scripts/reset_all.py`. The reset preserves the model spend ledger.
