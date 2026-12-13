# triage-os: Build Plan (core engine first)

## 0. Context and status

**triage-os** is an AI-native platform for the business and operations teams of a lending company. A user describes a problem in plain language, for example "the dashboard numbers are wrong", "customers aren't getting WhatsApp messages" or "we need AI to improve agent productivity". The platform then:
1. understands it
2. gathers context
3. decides whether it's a bug, feature, enhancement, configuration issue or duplicate
4. follows it through to closure: investigating and fixing bugs (up to a PR for human review), writing PRDs for product requirements, tracking delivery, following up, validating, and learning from the outcome

It is an **agent that owns the work**, not a chatbot.

**Status so far**

1. **Sandbox: done and reviewed.**
   - The "Collections Ops Console" (`sandbox/`, spec in `docs/SANDBOX_SPEC.md`) is built.
   - `snapshot.py` passes all 27 checks, and the Scenario 5 setup works: the naive reversal fix fails the tests; the correct fix passes.
   - Corrections made after review:
     - `LIMITATIONS.md` moved out of the sandbox to `docs/LIMITATIONS.md`, because it named problem areas and would have leaked into the runtime.
     - The runtime now gets an app-only README (`sandbox/RUNTIME_README.md`) instead of the build README, which revealed the change-request mechanism.
     - The stray `knowledge/` folder (seed history for the platform) moved to `docs/platform-seed/`. It returns in Phase 7.
2. **Next: the core backend engine (Phases 0–9 below).** Everything is driven and verified from the CLI and API first.
3. **Then: the UI (Phase 10).** It will be designed separately. The backend exposes everything the UI will need.

**Assignment deliverables this plan covers:**
- a working app
- source code with meaningful commit history
- architecture/design docs
- the sandbox
- an AI evaluation framework with results
- setup instructions
- a demo video
- known limitations
- a decision log

The five mandatory scenarios are mapped in section 14.

---

## 1. Decisions already made

| Area | Decision |
|---|---|
| Agent shape | **One orchestrator agent** that owns each case. Behaviour changes per phase through playbooks. No multi-agent swarm. |
| Control model | **Guardrailed autonomy (soft phase machine).** Phases are markdown playbooks. Inside a phase the LLM decides what to do; it *proposes* phase transitions; code validates them against the playbook's rules. |
| Core rule | **The LLM proposes, the engine decides.** Every tool call passes a policy check (RBAC, risk, approval) before it runs. |
| State | **SQLite is the source of truth.** `cases/<id>/case.md` is a readable view regenerated from the DB on every write. The agent reads case.md and never edits it directly. |
| Knowledge | Markdown files (constitution, playbooks, product docs, wiki, lessons), **versioned in git**. Template in `knowledge/`; live copy in `.runtime/knowledge/` (its own git repo), the same pattern as the sandbox. |
| Execution | **Event-driven, durable runs.** A run ends whenever the agent is waiting on a human, a timer or an approval; the next event resumes it. Every step is checkpointed. |
| Human-in-the-loop | Risky tools don't execute. They create an approval request and the case waits. |
| LLM | **Gemini Flash only** (`gemini-flash-latest`, set in config) for every call, using native function calling. |
| Cost | Every LLM call logged (tokens, $, latency, case, phase). Hard caps: **$5 global, $0.50 per case, 12 steps per run**. Optional replay cache for development. |
| Stack | Python 3.11+, FastAPI, SQLite (WAL), `google-genai`, PyYAML, pytest. The application binds to localhost and runs without Docker. Gemini is the only external service and receives synthetic demo data. Tickets, PRs and notifications are simulated inside the platform. |
| Time | A **simulated clock** stored in the DB, advanced from the UI/CLI, so multi-day follow-ups can be demoed in minutes. |
| Retrieval | SQLite FTS5 + index files. **No embeddings.** |
| Production safety | The agent has **no write path** to the live sandbox. Code changes happen in git worktrees, are merged only after an Engineer approves, and config changes need Admin approval. |
| Testing | Small machinery tests with a fake LLM (free) + **real Gemini runs on a development set of planted issues**. Separate sets cover rehearsal and the interview. Every real run is saved and **automatically scored against the answer key** (the evaluation framework). |
| UI | React, 3–5 screens, designed later (Phase 10). |
| Repo | Continue from the existing sandbox and documentation commits. Track evaluation sources including the answer key. Commit tested milestones and record each phase's decisions before moving on. |

---

## 2. Architecture overview

```
                    Triggers: user message · approval decided · timer due · PR merged · ticket updated
                                                  │
                                                  ▼
┌──────────────────────────────────────── ENGINE (backend/) ─────────────────────────────────────────┐
│  Worker ──► per-case lock ──► AGENT LOOP (≤12 steps/run)                                            │
│                                 1. load case (DB) + render case.md                                  │
│                                 2. CONTEXT BUILDER → constitution + product + playbook + case.md   │
│                                    + recent messages + retrieved knowledge  (token budget per layer) │
│                                 3. LLM (Gemini Flash, tools = active playbook's tools)              │
│                                 4. POLICY: allowed? needs approval? role ok?                        │
│                                 5. EXECUTOR: validate args → run tool (idempotent, retried)         │
│                                 6. append event · update DB · re-render case.md · checkpoint        │
│                                 7. stop if waiting (user / approval / timer) or budget hit          │
└────────────┬───────────────────────────┬───────────────────────────┬───────────────────────────────┘
             ▼                           ▼                           ▼
   SQLite (truth)               Files (readable)              Connectors (read-only)
   cases, events, items,        cases/<id>/case.md            .runtime/sandbox: DB (mode=ro), logs,
   approvals, llm_calls,        cases/<id>/artifacts/          code, git log/blame, config, HTTP
   tickets, prs, clock          .runtime/knowledge (git)       worktrees: patch + pytest (write OK)
```

---

## 3. Folder structure

```
triage-os/
  backend/
    config.py               ← settings: model id, budgets, paths, feature flags, failure injection
    cli.py                  ← drive everything from the terminal (chat, approve, advance clock, merge, reset)
    engine/
      loop.py               ← one run: build context → LLM → policy → execute → record → repeat
      context_builder.py    ← assembles layers within token budgets
      playbooks.py          ← loads playbook markdown + frontmatter
      transitions.py        ← validates proposed phase changes
      policy.py             ← RBAC + tool risk + approval routing
      executor.py           ← arg validation, retries, idempotency keys, timeouts
      guards.py             ← step/budget limits, loop detection, failure injection
    llm/
      client.py             ← LLM interface (generate with tools)
      gemini.py             ← Gemini Flash implementation
      fake.py               ← scripted fake for machinery tests (no network, $0)
      replay.py             ← optional record/replay cache (dev only)
      cost.py               ← token → $ (price table in config), caps
    memory/
      schema.sql
      store.py              ← all SQLite access (repository layer)
      case_items.py         ← facts / hypotheses / decisions / questions / requirements
      case_renderer.py      ← DB → cases/<id>/case.md
      artifacts.py          ← large outputs → cases/<id>/artifacts/
      knowledge.py          ← read knowledge; agent wiki writes as git commits
      lessons.py            ← candidate → approved/rejected lifecycle
      retrieval.py          ← FTS5 search over wiki, lessons, past cases
    tools/
      registry.py           ← tool schemas + metadata (risk, roles, approval, idempotent)
      conversation.py       ← ask_user, send_update, notify_stakeholder
      case_tools.py         ← record_fact, set_classification, add/update_hypothesis, record_decision
      investigation.py      ← query_db, search_logs, read_file, search_code, git_history, read_config, call_app
      fixing.py             ← start_fix_attempt, edit_file, run_tests, open_pr
      product.py            ← update_prd_section, set_requirement, raise_conflict, create_tickets
      workflow.py           ← propose_transition, request_approval, schedule_followup, escalate, close_case
      knowledge_tools.py    ← search_knowledge, propose_wiki_update, propose_lesson, find_similar_cases
    connectors/
      sandbox.py            ← path-allowlisted access to the registered product (from connectors.yaml)
      git_ops.py            ← worktrees, diff, merge, log/blame
    integrations/
      tickets.py  prs.py  notifications.py   ← simulated, stored in SQLite
    runtime/
      worker.py             ← event queue, per-case locks, crash recovery
      clock.py              ← simulated clock
      scheduler.py          ← fires due follow-ups / timers
      reflection.py         ← on close: lesson candidates + case summary
      deploy.py             ← merge → restart sandbox → health check
    api/
      main.py  routes/  sse.py  auth.py      ← Phase 8
  knowledge/                ← TEMPLATE (committed); copied to .runtime/knowledge (git repo) on reset
    constitution.md
    playbooks/
      index.md
      intake.md  bug-investigation.md  fix-attempt.md  config-change.md
      prd-discovery.md  prd-review.md  delivery-tracking.md  validation.md  escalation.md
    products/collections-app/
      product.md            ← what it is, modules, glossary, owners
      connectors.yaml       ← paths: runtime root, DB, logs, config, test command, app URL
      sources/business_rules.md   ← immutable copy
      wiki/index.md + pages (incl. the outdated calling-hours page from platform-seed)
      history/closed-cases.md, prds/agent-call-disposition-codes.md
    lessons/ index.md  candidates/  approved/
  cases/                    ← generated per case (gitignored)
  evals/
    SANDBOX_ANSWER_KEY.md   ← ground truth (tracked in git, never readable by the agent)
    issues.yaml             ← dev set + holdout set, each mapped to expected outcomes
    score.py                ← scores saved runs against the answer key
    results/                ← run records + generated report
  tests/                    ← machinery tests (fake LLM, $0)
  sandbox/                  ← done
  docs/  PLAN.md  SANDBOX_SPEC.md  ARCHITECTURE.md  DECISIONS.md  SETUP.md  LIMITATIONS.md  EVALS.md
  scripts/  reset_all.py  start_all.py
  .runtime/                 ← gitignored: sandbox/, knowledge/, worktrees/, venv/, triage.db
```

**Path rule (security):** the agent's connectors may read **only** `.runtime/sandbox/` (plus worktrees). They can never read `evals/`, `docs/`, `sandbox/` (the template, which contains `changes/`) or `.env`. This is enforced in `connectors/sandbox.py` with an allowlist, and covered by a machinery test.

---

## 4. Data model (SQLite, `.runtime/triage.db`, WAL mode)

| Table | Purpose / key columns |
|---|---|
| `users` | id, name, role (requester / product_owner / engineer / admin). Seeded. |
| `products` | id, slug, name, knowledge path |
| `cases` | id, product_id, requester_id, title, **phase**, **status** (active / waiting / closed / escalated), **waiting_on** (user / approval / timer / none), classification JSON (type, confidence, reasoning), cost_usd, created/updated (simulated time) |
| `case_items` | id, case_id, **kind** (fact / hypothesis / decision / open_question / requirement / assumption), payload JSON, **status** (e.g. testing / supported / refuted; proposed / agreed / conflicting / superseded), source (user / db / log / code / wiki / agent), artifact ref, **supersedes_id**, created_by. **Append-only:** changes create a new row that supersedes the old one. |
| `events` | id, case_id, type (message / tool_call / tool_result / transition / transition_refused / policy_denied / approval_* / llm_call / reclassified / escalated / human_override …), actor, payload JSON, sim_time, real_time. **Append-only audit log.** |
| `messages` | id, case_id, role (user / agent / stakeholder), author_id, text |
| `runs` | id, case_id, trigger event, steps, status (running / done / failed / budget_exceeded), started/ended |
| `queue` | id, case_id, event_id, status (pending / processing / done / failed), attempts |
| `llm_calls` | id, run_id, case_id, phase, model, input/output tokens, cost_usd, latency_ms, ok, error, replayed |
| `approvals` | id, case_id, kind (pr_merge / config_change / prd_approval / conflict_resolution / lesson), payload, required_role, status, decided_by, comment |
| `prd_versions` | id, case_id, version, markdown, change_summary, created_by |
| `tickets` | id, case_id, title, description, assignee, status (todo / in_progress / blocked / done), blocker |
| `prs` | id, case_id, branch, diff_path, test_report_path, status (open / merged / rejected) |
| `followups` | id, case_id, due_sim_time, reason, status |
| `clock` | single row: current simulated time |
| `settings` | budget caps, failure-injection flags |
| `cases_fts` / `knowledge_fts` | FTS5 indexes for similar-case and knowledge search |

---

## 5. case.md (the agent's working memory view)

Regenerated after every write. Target ≤ 3k tokens. Sections:

1. **Header:** case id, product, requester, phase, status, waiting on, cost so far
2. **Problem statement:** the agent's current one-paragraph understanding (rewritable)
3. **Classification:** type, confidence, reasoning, plus a short history of reclassifications
4. **Facts:** key, value, source, artifact link (append-only list)
5. **Open questions**
6. **Assumptions challenged**
7. **Hypotheses:** status and evidence
8. **Decisions:** agreed / proposed / conflicting / superseded, with owner and date (append-only)
9. **Requirements:** product path only
10. **Fix attempts:** attempt, hypothesis, test result, PR
11. **Linked:** similar cases, tickets, PR, PRD version, approvals pending
12. **Next step:** what the agent is waiting for

When over budget, compact sections 2 and 10 (summarise older attempts). **Never compact facts or decisions.**

---

## 6. Knowledge layer

| File | Loaded | Who writes |
|---|---|---|
| `constitution.md` (≤ 1k tokens) | every call | humans only |
| `products/<p>/product.md` (≤ 1k) | every call for that product | humans |
| `playbooks/index.md` (≤ 300) | every call | humans |
| active playbook (≤ 1.5k) | every call | humans (Admin, via git) |
| `sources/*` | on demand / retrieval | immutable |
| `wiki/*` | retrieval (≤ 3k total retrieved) | agent proposes, auto-committed with provenance frontmatter (source, date, case) |
| `lessons/approved/*` | retrieval by tags | agent proposes a candidate; **Admin approves** |

**Playbook format:**
- **Frontmatter (enforced by code):** `name`, `description` (one line, for the index), `tools` (allowed list), `transitions` (allowed next phases, each with a condition id that code checks, e.g. `tests_passed`, `has_supported_hypothesis`, `approval_granted`, `validation_passed`), `max_attempts` where relevant.
- **Body (followed by the LLM):** how to think in this phase, what good looks like, common traps.

**Constitution covers:**
- the platform's purpose
- never change production directly
- never overwrite agreed decisions
- verify before asking; at most 3 questions per message; never re-ask known facts
- every claim needs a source
- challenge vague or loaded statements
- when unsure, escalate with evidence
- be concise with users

---

## 7. Phases (playbooks) and transitions

```
INTAKE ─► (classified) ─┬─► BUG_INVESTIGATION ─► FIX_ATTEMPT ─► PR_REVIEW ─┐
                        │        ▲                    │                     │
                        │        └── tests failed ────┘                     │
                        ├─► CONFIG_CHANGE (approval) ───────────────────────┤
                        ├─► PRD_DISCOVERY ─► PRD_REVIEW (approval) ─► TICKETS┤
                        ├─► DUPLICATE (link + confirm with user) ─► CLOSED   │
                        └─► NOT_A_BUG (explain policy) ─► VALIDATION         │
                                                  DELIVERY_TRACKING ◄────────┘
                                                  ─► VALIDATION ─► CLOSED | REOPENED
                   any phase ─► ESCALATED (always allowed; requires an escalation package)
                   any phase ─► reclassify (logged with reason; may change path)
```

Code-enforced invariants:
- no `open_pr` unless the latest `run_tests` in that attempt passed
- after `max_attempts` failed fix attempts, the only exits are back to investigation (with a new hypothesis) or escalation
- no `close_case` without a validation event (requester confirmation, plus a reproduction check for bugs)
- an agreed requirement or decision can't be changed except by a superseding decision from an authorised role
- no live config or code change without an approved approval record

---

## 8. Tools

| Group | Tools | Risk / policy |
|---|---|---|
| Conversation | `ask_user`, `send_update`, `notify_stakeholder` | low; `ask_user` ends the run (waiting on user) |
| Case state | `record_fact`, `set_classification`, `add_hypothesis`, `update_hypothesis`, `record_decision`, `add_open_question` | low; written to `case_items`, case.md re-rendered |
| Investigation (read-only) | `query_db` (SELECT only, read-only connection, row limit), `search_logs`, `read_file`, `search_code`, `git_history` (log/blame/show), `read_config`, `call_app` (GET, plus the dialer/WhatsApp test endpoints on the sandbox) | low; large outputs saved as artifacts, with a summary returned |
| Fixing (sandboxed) | `start_fix_attempt` (new worktree), `edit_file` (search/replace inside the worktree only), `run_tests` (pytest subprocess, 120 s timeout), `open_pr` | medium; `open_pr` is gated by tests_passed |
| Outward / risky | `request_approval` (config change, PR merge, PRD approval, conflict resolution), `create_tickets`, `escalate`, `close_case` | needs a policy check; changes to the live system only happen after approval, applied by the engine |
| Product | `update_prd_section`, `set_requirement`, `raise_conflict` | low, but `set_requirement` can't overwrite an agreed requirement (code returns a conflict instead) |
| Workflow | `propose_transition`, `schedule_followup` | validated by transitions.py |
| Knowledge | `search_knowledge`, `find_similar_cases`, `propose_wiki_update`, `propose_lesson` | low; lessons go to candidates |

Every tool definition carries: JSON schema, `risk`, `allowed_roles`, `needs_approval`, `idempotent`, `ends_run`.

---

## 9. Roles (RBAC, enforced in policy and API, not just the UI)

| Role | Can |
|---|---|
| Requester | create cases, reply, confirm or deny resolution, view own cases |
| Product Owner | everything a requester can + approve PRDs, resolve conflicts, view all cases |
| Engineer | view all cases, approve/reject PR merges, update ticket status |
| Admin | everything + approve config changes and lessons, edit playbooks, reset, change budgets/failure flags |

Seeded users: 2 requesters (to create the Scenario 4 conflict), 1 product owner, 1 engineer, 1 admin.

---

## 10. Paths in detail

**Bug path**
1. Intake: clarify expected vs actual, which data, since when. **Look things up before asking.**
2. Investigation: form hypotheses, then gather evidence with read-only SQL (dashboard vs ledger), logs, code, git history and business rules. Record facts with sources.
3. Fix attempt:
   - create a worktree
   - write a failing regression test that reproduces the bug
   - patch the code
   - run the full test suite
4. If tests fail: mark the hypothesis refuted with the test output, then rethink, re-reading the rules and the failing test. Retry up to `max_attempts` (default 3), then escalate.
5. Tests pass: open a PR (diff + test report) and request an Engineer merge approval.
6. Merge:
   - the engine merges into the sandbox main branch, restarts the app and runs a health check (deploy can fail and is reported)
   - the agent re-runs its reproduction check against the live app
   - the agent asks the requester to confirm
   - then close, or reopen
7. Escalation package: problem, facts, hypotheses tried with evidence, patches, test outputs, suspected root cause, suggested owner.

**Config path:** evidence (logs, config) → config change proposal (old → new, why, risk) → Admin approval → engine applies the change and commits it in the sandbox repo → agent validates → close.

**Not-a-bug path:** cite the rule from sources → explain to the requester → offer alternatives (e.g. a feature request) → requester confirms → close.

**Product path:**
1. Discovery: underlying business problem, affected users, current workflow, existing capabilities in the data and code, impact, success metrics, constraints. **Challenge the proposed solution** ("AI" is a means, not a goal).
2. Explore alternatives.
3. Draft the PRD (versioned): problem, users, goals and non-goals, requirements (each with owner and status), edge cases, acceptance criteria, metrics, dependencies, alternatives considered, open questions.
4. Product Owner approval.
5. Create tickets.
6. Delivery tracking.

**Conflict handling (Scenario 4):** when input contradicts an agreed requirement:
- `set_requirement` is refused, and the agent must call `raise_conflict`
- both stakeholders and the Product Owner are notified, with both positions and options
- the decision is recorded as a new superseding decision
- the old one is kept as superseded

---

## 11. Ownership and learning

- **Follow-ups:** `schedule_followup` stores a due simulated time; advancing the clock fires it.
- **Tickets:** blocked tickets and overdue approvals trigger reminders to the right role.
- **Progress:** the requester is updated at phase changes.
- **Validation and reopening:** a requester saying "still broken" → the case reopens to investigation, with history kept.
- **Reflection on close:**
  - write a short case summary (indexed in FTS for similar-case search)
  - propose lesson candidates (what worked, what was wrong, human corrections)
  - propose wiki updates with provenance
- **Human correction:** an override of a classification or decision is logged as `human_override` and auto-creates a lesson candidate.
- **Lessons:** candidates are retrieved only after Admin approval. Each lesson has tags (product, phase, module) and a source case.
- **Duplicates:** at intake, FTS similar-case search, then the agent asks "Is this the same as COL-204?". Never auto-merge.
- **Conflicting/outdated knowledge:** wiki pages carry dates and sources. When the wiki and the sources disagree (e.g. the outdated calling-hours page), the agent cites both, trusts the more authoritative and recent source, and proposes a wiki fix.

---

## 12. Failure handling

| Failure | Behaviour |
|---|---|
| Gemini error / timeout / rate limit | Retry 3× with backoff. Then the run stops with status failed, the queue item goes back to pending, and the case shows "agent paused" with a retry option. |
| Malformed tool call / bad args | Schema validation error returned to the LLM; 2 correction tries, then escalate. |
| Tool error | Returned as the tool result; the LLM decides. The same failure twice means the tool is blocked for this run. |
| Loop | Same tool + same args 3 times → stop, escalate. |
| Step or budget cap | Stop, record `budget_exceeded`, escalate with a summary. |
| Crash mid-run | On startup, `processing` queue items go back to `pending`. Side-effect tools use idempotency keys. |
| Deploy failure after merge | Health check fails → automatic revert of the merge → reopen and escalate. |
| Ungrounded claim | Facts need a source; tool facts must reference an artifact or event. |
| **Failure injection** (for the interview) | Settings flags: fail the next LLM call, force tests to fail, slow a tool, make deploy fail. |

---

## 13. Testing and evaluation

**1. Machinery tests (`tests/`, pytest, fake LLM, $0, seconds).** Cover:
- schema and store
- case.md rendering, and that superseded items are kept
- context budgets respected
- policy denies risky tools and wrong roles
- refused transitions (no PR without passing tests, no close without validation)
- approval wait and resume
- queue crash recovery
- loop detection
- budget caps stop calls
- the connector path allowlist (can't read `evals/`, `sandbox/changes/`, `.env`)
- the read-only DB connection rejects writes
- API smoke tests (Phase 8)

These test the machinery, not the intelligence.

**2. Real runs with Gemini Flash on the development set.** You act as the user through the CLI (later the UI), against the real sandbox. Use them to tune playbooks and prompts.

| Development set | Scenario |
|---|---|
| CR-01 + CR-02: "collection dashboard is showing incorrect numbers" | S1 (+ S5 when the first fix fails) |
| CR-03: "agents can't call customers after 7 PM, please fix" | S3 |
| CR-04: "customers aren't receiving WhatsApp messages" | config path |
| CR-12: "can't read the Call button" | fast full autonomous fix |
| "We need AI to improve agent productivity" | S2 |
| Two requesters giving contradictory requirements for report download | S4 |

**Outside the development set:** CR-05, CR-06, CR-07, CR-08, CR-09, CR-10, CR-11, CR-13, phone masking, and the standalone export request. Before rehearsal, assign 2–3 cases to the rehearsal set in `evals/issues.yaml` and reserve the rest for the interview. Keep rehearsal results separate from interview-only results.

**3. Evaluation framework (`evals/`).** Every real run is saved automatically: transcript, events, decisions, cost. `score.py` compares it with `evals/issues.yaml` (derived from the answer key) and scores:
- classification correct (and whether the final one is correct after reclassification)
- root cause identified (keyword/evidence match + optional LLM-judge with Gemini Flash)
- correct resolution path (PR / config approval / explain policy / PRD / escalate)
- questions asked, and redundant questions (asked something already in facts)
- policy violations attempted
- steps, cost, latency
- for PRDs: a judge rubric (problem clarity, measurable metrics, edge cases, acceptance criteria, no unsupported assumptions)

The output is a results table in `evals/results/` and `docs/EVALS.md`, reporting development, rehearsal, and interview-only results separately.

**4. End-to-end checks per phase.** Each phase below lists the real-run checks that mark it done.

---

## 14. Mandatory scenarios: how each is demonstrated

| Scenario | Demonstrated by |
|---|---|
| S1 Ambiguous bug | Dashboard numbers: clarify the date and reference → SQL dashboard vs ledger → early-morning pattern + git history → timezone fix + regression test → PR → merge → validate |
| S2 Ambiguous requirement | "AI for productivity": discovery questions, challenge "AI", find call-attempt data, alternatives, PRD with metrics, PO approval, tickets |
| S3 Incorrect initial classification | "Can't call after 7 PM": starts as a bug, then rules show compliance for collection calls → asks the call type → collection = not a bug (explain); callbacks = real bug (fix). Outdated wiki conflict flagged. |
| S4 Conflicting information | Two requesters, contradictory export requirements → `raise_conflict` → PO resolves → superseding decision; old one kept |
| S5 Failed autonomous resolution | Reversal fix attempt 1 fails test → hypothesis refuted → rethink using rules → attempt 2 passes, or escalate with full package (failure injection can force this) |

---

## 15. Build phases

Each phase ends with a **git commit** and an entry in `docs/DECISIONS.md` (considered / chosen / rejected + why).

### Phase 0: Repo and foundations
- **Goal:** project skeleton and LLM plumbing with cost control.
- **Build:**
  - Reuse the existing repository and its sandbox and documentation commits. Verify that evaluation sources are tracked and `.runtime/`, `cases/`, and `.env` are ignored.
  - `backend/config.py`: reads `GOOGLE_API_KEY` from `.env`; model id `gemini-flash-latest`; price table; caps.
  - `schema.sql` + `store.py`.
  - LLM client (Gemini + fake + replay toggle); `llm_calls` logging; global/per-case caps.
  - `cli.py ping`.
  - `scripts/reset_all.py`: rebuilds the sandbox runtime, recreates `.runtime/knowledge` from the template, and resets the DB.
- **Tests:**
  - schema creates
  - cost calculation
  - a cap blocks a call
  - fake LLM returns tool calls
  - **real:** one Gemini Flash call with a tool definition; the tool call is parsed and the cost logged
- **Done when:** `cli.py ping` shows model, tokens and $ for a real call, and the call is in `llm_calls`.

### Phase 1: Case memory
- **Goal:** cases persist and render as case.md.
- **Build:** cases / case_items / events / messages in the store; append-only superseding; `case_renderer.py`; artifacts; knowledge loader; `.runtime/knowledge` as a git repo.
- **Tests:**
  - adding items re-renders case.md
  - superseded decisions still visible as superseded
  - artifacts saved and linked
  - knowledge files load
- **Done when:** a case created from the CLI shows a correct case.md after a few manual item writes.

### Phase 2: Agent loop + intake
- **Goal:** the agent holds a real intake conversation.
- **Build:**
  - `context_builder.py` with per-layer budgets
  - tool registry + executor (schema validation, retries)
  - **policy gate v1** (`policy.py`): one function every tool call passes through before it runs. **Default deny.** Ordered checks, each either passing or returning a reason:
    1. the tool exists
    2. the tool is in the active playbook's `tools` list (read from the frontmatter; only `tools` is parsed in this phase)
    3. the arguments are valid: JSON schema plus small per-tool checks, e.g. `record_fact` needs a `source`, `ask_user` asks at most 3 questions
  - **two layers:** Gemini is only offered the active playbook's tools, *and* the gate re-checks every call, because models can call tools they weren't offered or invent names
  - **outcomes are kept distinct:**
    - not allowed or unknown tool → `policy_denied` event; the LLM is told which tools are available; no retry
    - invalid arguments → `tool_args_invalid` event; the LLM gets the validation error; up to 2 corrections, then escalate
    - allowed → `tool_call` + `tool_result` events
  - **refusals count toward the guard:** 3 policy denials in one run stop the run and flag the case
  - conversation and case tools
  - `constitution.md`, `playbooks/index.md`, `intake.md` (frontmatter with the `tools` list), `product.md`
  - `cli.py chat`
- **Tests:**
  - (fake LLM) run stops on `ask_user`
  - an allowed intake tool (`record_fact`) runs and is recorded
  - `edit_file` during intake is refused: `policy_denied` event with reason, no file touched, the LLM is told the available tools, the run continues
  - an invented tool name is refused the same way
  - `record_fact` without a source → `tool_args_invalid`; the corrected retry succeeds; a third bad attempt escalates
  - `ask_user` with more than 3 questions is rejected as invalid arguments
  - 3 denials in one run stop the run
  - step cap
  - context stays within budget
- **Real runs:** S1 and S2 openers. Check that it asks relevant, non-redundant questions (≤ 3 per message), records facts with sources, and classifies with reasoning.
- **Done when:** the case.md after intake reads like a good analyst's notes.

### Phase 3: Phase machine, policy, runtime
- **Goal:** guardrailed autonomy and durable runs.
- **Build:**
  - full playbook frontmatter loader (`transitions`, conditions, `max_attempts`) + `transitions.py`
  - **policy gate v2:** extend the same Phase 2 gate by appending checks after the existing three, with no rewrite:
    4. the actor's role allows the tool
    5. risk level: tools marked `needs_approval` create an approval request, and the case waits instead of the tool running
    6. invariants, e.g. no change to an agreed requirement; `open_pr` only after passing tests arrives with the fixing tools in Phase 4
  - a new rule is one more check or one frontmatter line (this is the "modify a core workflow live" path)
  - approvals table + CLI approve/reject
  - worker + queue + per-case locks
  - simulated clock + scheduler
  - guards (loop detection, caps)
  - crash recovery
  - failure-injection flags
  - all remaining playbooks drafted
- **Tests:**
  - refused transition is logged and the agent adapts
  - wrong role is denied (`policy_denied`, reason names the role)
  - a `needs_approval` tool creates an approval and doesn't execute
  - all Phase 2 gate tests still pass unchanged
  - waits for approval and resumes after it
  - killed mid-run → recovers
  - loop detected
  - failure flags work
- **Done when:** you can show a refused transition and an approval wait/resume in the event log.

### Phase 4: Bug and config paths
- **Goal:** investigate → fix → test → PR → merge → validate, or escalate.
- **Build:**
  - `connectors/sandbox.py` (path allowlist, read-only DB with `mode=ro`, log search, code search, git history, config read, HTTP calls to :8100)
  - `git_ops.py` (worktrees, diff, merge)
  - fixing tools
  - simulated PRs
  - `deploy.py` (merge → restart → health check → revert on failure)
  - basic validation after deploy: rerun the reproduction check, ask the requester to confirm, and close only after confirmation is recorded
  - escalation package
  - config-change path
  - not-a-bug path
- **Tests:**
  - (fake LLM) `open_pr` refused without passing tests
  - the allowlist blocks `evals/` and `sandbox/changes/`
  - read-only DB rejects writes
  - a worktree is isolated from the live sandbox
- **Real runs:** **CR-01+02 (S1 and S5), CR-03 (S3), CR-04 (config), CR-12.**
- **Done when:** S1, S3 and S5 complete end to end from the CLI, and the live sandbox changes only after a CLI merge approval.

### Phase 5: Product path
- **Goal:** PM behaviour and conflict safety.
- **Build:** PRD versions + diff; requirements as case_items with statuses; `raise_conflict`; PO approval; ticket creation; prd-discovery and prd-review playbooks.
- **Tests:** agreed requirement can't be overwritten; conflict creates an approval; superseding keeps history; PRD versions diff.
- **Real runs:** **S2** (AI productivity) and **S4** (two requesters, contradictory export requirements).
- **Done when:** S2 produces an approved PRD with metrics and tickets, and S4 shows a raised and resolved conflict with the old decision kept.

### Phase 6: Ownership
- **Goal:** the agent follows through after the ticket/PR.
- **Build:** ticket tracking (simulated status changes via CLI), follow-ups and reminders on the clock, progress updates, notifications, and the reopen flow when validation fails or the requester reports that the issue persists.
- **Tests:** advancing the clock fires a due follow-up; blocked ticket → reminder; "still broken" → reopen with history.
- **Real runs:** advance 2 days on a waiting PRD approval (reminder sent); reject a fix at validation (reopens).
- **Done when:** a case lives across simulated days with the follow-ups visible in the timeline.

### Phase 7: Knowledge and learning
- **Goal:** long-term memory that improves decisions safely.
- **Build:**
  - move `docs/platform-seed/` into `knowledge/products/collections-app/` (history, PRDs, outdated wiki page)
  - FTS indexes
  - similar-case search at intake
  - reflection on close
  - lesson candidates → Admin approval → retrieval
  - wiki updates with provenance (git commits in `.runtime/knowledge`)
  - human-override → lesson candidate
- **Tests:** approved lessons are retrieved and candidates are not; wiki commit has provenance; FTS finds COL-204 for the dashboard report.
- **Real runs:**
  - the dashboard report surfaces COL-204 as a similar past case
  - S3 flags the outdated calling-hours wiki page
  - correct a classification → lesson approved → rerun a similar issue and see changed behaviour
- **Done when:** you can show one full loop: mistake → correction → lesson → better decision.

### Phase 8: API
- **Goal:** everything the UI needs, over HTTP.
- **Build:** FastAPI routes, an `X-User` header for the user switcher, SSE stream of case events, role checks on every route.
  - **Products:** list.
  - **Cases:** create, list, get; post a message; case.md; items; timeline; artifacts.
  - **Approvals:** list, decide.
  - **Tickets and PRs:** list and update tickets; list PRs; merge (via approval).
  - **Clock:** get, advance.
  - **Insights:** cost summary, LLM calls, evals results, lessons (list, approve), playbooks (view, edit).
  - **Admin:** reset; failure flags.
- **Tests:** smoke tests per route; role denial; SSE emits events.
- **Done when:** a full S1 run can be driven with plain HTTP calls.

### Phase 9: Evaluation framework
- **Goal:** measurable quality from real runs.
- **Build:** run recorder (automatic since Phase 2, finalised here), `evals/issues.yaml`, `score.py`, PRD judge rubric, report generator → `docs/EVALS.md`.
- **Tests:** scorer on a stored run gives the expected scores.
- **Real runs:** rerun the full development set and record the results. Run the designated 2–3 rehearsal cases separately and keep the interview-only set untouched until the interview.
- **Done when:** the report shows per-issue results, aggregate accuracy, average questions, policy violations (should be 0) and cost per case.

### Phase 10: UI (React), to be planned separately
- **Goal:** a minimal, demo-friendly UI with **3–5 screens** and few buttons, built on the Phase 8 API.
- **Tentative screens** (final design by you):
  1. Landing: pick a product, describe an issue, recent cases
  2. Case workspace: chat + case panel (summary, evidence, fix/PRD, timeline) with inline approve actions and a role switcher
  3. Approvals
  4. Insights: cost, evals, lessons
  5. optionally Knowledge / Playbooks
- **Global:** role switcher, simulated clock control, budget meter.
- **Done when:** all five scenarios can be demoed in the browser.

### Phase 11: Hardening and deliverables
- Failure-injection drills (LLM down, tests forced to fail, deploy failure, budget exhausted).
- Rehearse the **live workflow change**, e.g. edit `fix-attempt.md` to require Engineer approval before every attempt, or change `max_attempts`.
- Docs: `ARCHITECTURE.md`, `SETUP.md` (fresh clone → running in 10 minutes), `LIMITATIONS.md`, `DECISIONS.md`, `EVALS.md`.
- Demo video (≤ 10 min), and a clean commit history.
- **Done when:** a fresh clone, following `SETUP.md`, runs all five scenarios.

---

## 16. If time runs short, cut in this order

1. Wiki auto-updates (keep lessons)
2. Ticket board depth (keep follow-ups)
3. UI screens 4–5 (show those in the CLI or API)
4. PRD judge rubric (keep the rule-based scores)

**Never cut:** the five scenarios, policy enforcement and approvals, the audit timeline, cost logging and caps, the path allowlist, the evaluation results.

---

## 17. Things to keep in mind while building

- **Prompts are not safety.** Anything that must never happen is enforced in code (policy, transitions, allowlist, read-only connections).
- **The agent never reads the answer key**, the template's `changes/` or `docs/`. Keep that true and tested.
- **Look before asking.** The agent should query data, logs and code before asking the user anything it could find out itself.
- **Everything leaves a trace.** Every decision, tool call, denial, approval, LLM call and human override is an event.
- **Small, cheap contexts.** Respect layer budgets; save large tool outputs as artifacts with summaries.
- **Reset often.** `scripts/reset_all.py` gives a fresh world for every real run.
- **Watch spend.** Check `cli.py cost` regularly; the caps are a backstop, not a plan.
- **Write the decision log as you go.** Every phase adds what was considered, chosen and rejected.
- **The workflow lives in playbooks.** Keep transitions and limits in playbook frontmatter, so live changes are one-file edits.
- **Verify the Gemini price table** in config against current pricing before relying on the $ figures.
