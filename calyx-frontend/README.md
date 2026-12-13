# Calyx desktop frontend

Calyx uses the Triage OS API for workspace members, chat, case evidence, approvals, and recorded model spend. Example prompts only fill the composer. Submitting one starts an API-backed case.

## Run locally

Use Node.js 20 or later and follow [Triage OS local setup](../docs/SETUP.md) to run the backend. Then run these commands from this directory:

```powershell
npm ci
npm run build:connected
```

The backend serves the build at its localhost address. For local frontend development and Vite preview on port 5174, API calls are forwarded to `http://127.0.0.1:8201` by default. Set `CALYX_API_ORIGIN` before starting Vite if the backend runs on a different local port.

Sign in with a seeded platform member. The tab stores the selected role, while the backend stores case history. The account switcher is for the localhost pilot.

Open **Agent activity** in a conversation to see the phase and context categories, tools used, source titles, and recorded decisions. When Gemini returns a thought summary, it appears here separately from the chat reply. The panel updates from the case timeline API while a run is active.

## Verify

```powershell
npm test
npm run test:browser
```

The desktop browser check uses the installed Microsoft Edge on Windows. Set `CALYX_BROWSER` for another Chromium executable or `CALYX_URL` for a different app address. Set `CALYX_RUN_LIVE=1` for an explicit paid-model smoke test that submits one synthetic question and verifies the stored Gemini call.

Calyx bundles Crimson Pro and the landing flower locally. Reduced-motion users see the open bloom. Browsers without WebGL display a still exported from the same scene.
