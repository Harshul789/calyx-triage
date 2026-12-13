# Known limitations

## Sandbox (Collections Ops Console)

- **No automated UI checks.** The sandbox has backend tests and API checks only. Behaviour that lives purely in the page (leaderboard sorting, the KPI branch filter, currency display, button contrast, KPI tile layout) has no automated visual test. Fixes in these areas are validated by checking the API responses or JavaScript logic and then confirming the display in a browser. A headless-browser check could cover this later.
- **Simulated external services.** The WhatsApp provider and the DND registry are local modules; the DND registry's latency is simulated with a fixed delay.
- **Fixed data window.** Seed data covers 2026-12-04 to 2026-12-10 only.

This file is kept outside `sandbox/` on purpose: anything inside `sandbox/` (except `changes/` and `scripts/`) is copied into the runtime the agent investigates.
