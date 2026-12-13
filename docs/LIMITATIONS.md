# Known limitations

## Sandbox (Collections Ops Console)

- **No automated UI checks.** The sandbox has backend tests and API checks only. Behaviour that lives purely in the page (leaderboard sorting, the KPI branch filter, currency display, button contrast, KPI tile layout) has no automated visual test. Fixes in these areas are validated by checking the API responses or JavaScript logic and then confirming the display in a browser. A headless-browser check could cover this later.
- **Simulated external services.** The WhatsApp provider and the DND registry are local modules; the DND registry's latency is simulated with a fixed delay.
- **Fixed data window.** Seed data covers 2026-12-04 to 2026-12-10 only.

This file is kept outside `sandbox/` on purpose: anything inside `sandbox/` (except `changes/` and `scripts/`) is copied into the runtime the agent investigates.

## Platform verification scope

- This build serves synthetic data on localhost. The role switcher is for demonstrating role policy. The outbound model calls use the configured Gemini key, and the displayed cost is an estimate from recorded usage.
- By default, agent-edited Python requires an isolated test executable. An operator can opt into local pytest for a trusted synthetic sandbox. The stripped environment and timeout do not isolate the filesystem, network, or subprocesses from the operator's OS account.
- The live evaluator covers intake for S1 and S2 and intake with human correction and dialer probes for S3. Deterministic tests cover the full static workflow, PRD conflict, reminders, and rollback. Keep real development, rehearsal, and interview results separate.
- The interface walkthrough shows the running product screens. [Demo notes](DEMO.md) describe the five workflow demonstrations and their prerequisites.
