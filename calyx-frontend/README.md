# Calyx standalone demo

This is a browser-local frontend prototype. It uses synthetic data and scripted responses. It runs independently of the Triage OS and Collections Ops services.

## Run locally

From this directory, use Node.js 20 or later.

```powershell
npm ci
npm run dev
```

Open http://127.0.0.1:5174. Choose **Demo Workspace**, then click **Sign in to workspace** or **Create demo account** to enter as the demo requester. The app stores the selected demo role for the tab and stores demo case activity in this browser.

Try the collection dashboard report, stale payoff quote, and split ACH examples on Start. A WhatsApp reminder template report exercises the Admin setting-change path. Submit a clarification answer to see a proposal, then switch to the matching reviewer in the header. Generic reports follow a clarification flow.

Admins can advance the simulated time, review lessons, edit demo working instructions, and apply temporary faults. **Insights → Controls → Reset demo** restores the fixtures. Working instructions are editable demo records. Scripted replies remain predictable for walkthroughs.

## Verify

```powershell
npm test
npm run build
npm run test:browser
```

Run the browser walkthrough while the app is serving on port 5174. It uses the installed Microsoft Edge browser on Windows. Set `CALYX_BROWSER` to a different Chromium executable or `CALYX_URL` to a different preview address. Screenshots go to the ignored `test-results/` folder.

The landing page bundles Crimson Pro, Commissioner, and the Three.js flower locally. Reduced-motion users see the open bloom. Browsers without WebGL display a still exported from the same scene.
