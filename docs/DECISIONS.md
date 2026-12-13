# Implementation decisions

## Phase 0

- Kept the existing application history and put platform code alongside the sandbox. The sandbox keeps its separate runtime Git repository.
- Used one Gemini adapter with native function declarations and disabled SDK tool execution. Fake and replay calls make no model requests. Recording is explicit and stays in the ignored runtime directory.
- Reserved spend with a SQLite write transaction before each billable request. Settled estimates use the served model and reported token counts, including thinking. Calls with missing usage or ambiguous transport failures retain their reservation.
- Used Google's published Standard rates for the served Flash version, with a conservative configured fallback for an unknown model behind the alias. Costs are estimates, including for keys on the free tier. [Gemini pricing](https://aistudio.google.com/docs/pricing#gemini-3.8-flash)

## Phase 1

- Stored case items and events as append-only rows. Item revisions link to the preceding row. Authorised resolution of agreed requirements and decisions belongs to the later product workflow.
- Kept case views derived from SQLite. A write regenerates the view through an atomic file replacement, and reading through the CLI regenerates it from the current data.
- Gave runtime knowledge its own Git history and limited its loader to workspace runtime Markdown. Platform historical knowledge remains in the seed documentation until Phase 7.

## Phase 2

- Used one playbook allowlist for both Gemini's tool declarations and a default-deny execution gate. Unknown or out-of-phase calls and invalid arguments produce distinct events and limits. The engine supplies tool results to Gemini and retains its native function-call content during a turn.
- Kept requester questions explicit through the `ask_user` tool. It persists the message and stops the turn. A new CLI message resumes intake using the recorded case and recent messages.
- Used conservative UTF-8 byte bounds for prompt layers. If case memory exceeds its layer budget, the turn stops with an audit event while the full evidence remains available in SQLite and `case.md`.
- Kept the model spend ledger across demo resets so repeated trials share the same global cap.
- Retried transient Gemini responses with bounded backoff. Every attempt has its own stored usage record or reservation and counts toward the run's step cap. Tool execution waits for a successful response.

## Phase 3

- Extended the existing allowlist gate with actor roles, action invariants and approval routing. Approval persists the original tool, arguments, phase and requester. The worker rechecks that action after the authorised decision.
- Used a SQLite queue and leased single active runs per case. Expired leases are recovered with an audit event. Timers use the stored simulated clock, and the CLI can drive queued work without a persistent server.

## Phase 4

- Restricted investigation to registered sandbox sources, read-only bounded SQL, and allowlisted loopback GET requests. Test POST actions require a separate synthetic execution path because WhatsApp writes a delivery row.
- Bound PR promotion to the tested commit and live base revision. Used a sandbox process supervisor to acknowledge restart and health checks. Deployment failure triggers a Git revert and restart of the reverted revision.
- Ran trusted backend tests directly for static edits. Testing agent-edited Python requires an operator-configured isolated executable so candidate code cannot inherit access to the platform workspace or secrets.

## Phase 5

- Versioned structured PRD sections and bound review to the latest version and its digest. Ticket creation depends on that approved version.
- Shared cases require explicit stakeholder membership. Conflicting requirements wait for a Product Owner decision, which appends a superseding item and keeps the original in the case record.

## Phase 6

- Used the simulated clock for pending approval reminders and ticket blocker reminders. A timer sends a local notification and preserves the existing approval wait.
- Added requester confirmation, rejected validation and reopening with the original case history. Ticket delivery readiness requires all generated tickets to be done.

## Phase 7

- Indexed the registered product's sources, historical cases, wiki and approved lessons using local FTS5. The runtime keeps the seeded wiki's historical wording and indexes the business policy separately with higher authority.
- Kept candidate lessons out of retrieval until Admin approval. Approved lessons and wiki changes are committed with provenance in the runtime knowledge repository, while the audit remains in SQLite.

## Phase 8

- Exposed the durable queue and audit over a localhost FastAPI API. Case visibility is checked for every case-scoped route, including events and artifacts. The selectable header identity is a demo control.
- Kept sandbox rebuild separate from the HTTP platform reset to avoid deleting an active application checkout.

## Phase 9

- Scored persisted case evidence using explicit criteria for classification, matching indicators and resolution events. Keyword indicators are advisory. Correct intake classification alone does not count as a completed resolution.
- Segregated development, rehearsal and interview issues. Captured full traces and generated scores under the ignored evaluator runtime. The agent receives no access to the issue manifest or answer key.

## Phase 10

- Built four React screens for cases, approvals, insights, and knowledge. The case workspace combines conversation, record, timeline and delivery details. Approval cards expose the exact proposed action before the operator decides.
- Served the production build from the localhost API origin. The client uses the case event stream for updates and the same role-scoped endpoints as other clients.

## Phase 11

- Added an integration test that drives a cosmetic issue through the actual policy gate, passing tests, exact PR approval, deployment and requester confirmation in a temporary sandbox. Restart is simulated in the integration harness.
- Required supervisor read-back before modifying the live sandbox Git checkout. A bug confirmation uses a reproduction check newer than its most recent delivery or reopening.
- Added a bounded synthetic dialer probe and a read-only provider template lookup. They support diagnosis without writing WhatsApp delivery records.
- Documented the five walkthrough scenarios and recorded a short tour of the live UI. The live evaluation report only credits observed intake and does not report end-to-end Gemini resolutions.
- Required an authoritative knowledge result before intake can move to expected behavior. A live calling-hours run showed why the agent must cite the sandbox policy instead of inferring regulatory guidance.
