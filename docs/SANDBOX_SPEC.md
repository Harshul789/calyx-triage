# Sandbox Spec: "Collections Ops Console"

## 0. Context

I'm building **triage-os**, an AI-native platform for the business and operations teams of a lending company. Users describe problems or needs in plain language, for example "the dashboard numbers look off", "customers aren't getting WhatsApp messages" or "we need to download reports". The platform works out what's going on and takes the request through to closure.

The platform needs a **realistic internal application to work against**: a real codebase, a real database, real logs, a real config file and a real git history, the kind of internal tool a company actually runs. That application is this sandbox: a small **Collections Ops Console** used by a collections team.

This document is the complete build spec for the sandbox. Build it exactly as described:
1. Build the **v1 baseline** (sections 4–8).
2. Implement the **change requests** in section 9 as separate commits, in order.

The sandbox is fully standalone. It doesn't connect to triage-os or to anything else.

---

## 1. Hard constraints

- **Stack:** Python 3.11+, FastAPI, Uvicorn, SQLite (stdlib `sqlite3`), PyYAML, pytest, httpx (for FastAPI TestClient), `tzdata` (required on Windows for `zoneinfo`).
- **Frontend:** **one HTML file, one JS file, one CSS file**, served by FastAPI. No framework, no build step, no CDN, no chart libraries.
- **No external services or network calls of any kind.** The WhatsApp provider and the DND registry are local modules inside the app.
- **No Docker.** Runs as a plain Python process on `127.0.0.1:8100`, and must work on Windows.
- **Deterministic:** the same build always produces the same data, logs and git history.
- **Small and readable:** aim for ~800–1,200 lines excluding tests. Idiomatic, clearly named code.
- **Implement everything literally as specified.** Where a change request (section 9) differs from the v1 baseline or from `business_rules.md`, implement the change request in code and leave `business_rules.md` unchanged. The rules document is the business's policy text; the change requests are what engineering shipped.
- Don't add explanatory comments about the change requests in the code. Each change should read like an ordinary commit matching its message.

---

## 2. Template vs runtime

There are two locations:

| | Path | What it is | Committed to the main repo? |
|---|---|---|---|
| **Template** | `triage-os/sandbox/` | v1 baseline source, change-request patches, build scripts | Yes |
| **Runtime** | `triage-os/.runtime/sandbox/` | The running "production" app: its own git repo with full history, seeded DB, logs | No (gitignored) |

`build.py` produces the runtime:
1. Copy the v1 baseline.
2. Initialise a git repo and commit v1 (tag `v1`).
3. Apply each change request as its own commit with the specified message, author and date.
4. Tag `pristine`.
5. Seed the DB and generate logs.

The runtime contains the app, its git history, data and logs. **It doesn't contain the template's `changes/` or `scripts/` folders.** Reset = delete the runtime and rebuild.

---

## 3. Folder structure

### Template (committed)

```
sandbox/
  README.md                   ← build / run / reset instructions only
  requirements.txt
  app/                        ← v1 baseline application code
    __init__.py
    main.py                   ← FastAPI app, routes, static file serving
    db.py                     ← SQLite connection helper
    settings.py               ← loads config.yaml
    timeutil.py               ← business timezone helpers (IST), day bounds
    dashboard.py              ← KPI tiles + daily totals
    ledger.py                 ← payments ledger
    dialer.py                 ← call permission checks
    dnd_registry.py           ← local "remote" DND registry with configurable latency
    notifications.py          ← WhatsApp send + delivery log
    fake_provider.py          ← local WhatsApp provider (no network)
    reports.py                ← DPD buckets + agent leaderboard
    customers.py              ← customer detail
    logging_setup.py          ← writes to logs/app.log
    static/
      index.html
      app.js
      styles.css
  config.yaml
  business_rules.md
  tests/
    conftest.py
    test_dashboard.py
    test_ledger.py
    test_dialer.py
    test_notifications.py
    test_reports.py
    test_customers.py
    test_api_smoke.py
  seed/
    seed_data.py              ← deterministic data generator (random.Random(42))
    generate_logs.py          ← deterministic historical log generator
  changes/                    ← never copied into the runtime
    changes.yaml              ← id, commit message, author, date per change request
    CR-01.patch … CR-13.patch ← each is a unified diff, applied in order
  scripts/
    build.py
    run.py
    snapshot.py               ← verifies the final build's observable outputs
```

### Runtime (generated, gitignored)

```
.runtime/sandbox/
  .git/                       ← v1 commit + 13 change-request commits; tags v1, pristine
  README.md  requirements.txt  config.yaml  business_rules.md
  app/ …  tests/ …  seed/ …
  data/collections.db         ← generated (ignored by the runtime repo)
  data/provider_state.json    ← generated (ignored by the runtime repo)
  logs/app.log                ← generated + appended at runtime (ignored by the runtime repo)
```

The runtime repo has its own `.gitignore` covering `data/`, `logs/` and `__pycache__/`.

---

## 4. Business context: `business_rules.md`

The fictional lender has three branches: **Hyderabad, Pune, Chennai**. The business timezone is **Asia/Kolkata (IST, UTC+05:30)**. All timestamps are **stored in UTC** (ISO-8601 with `Z`).

`business_rules.md` ships in the runtime. Write it as a short internal policy document containing exactly these rules:

1. **Business day:** all reporting uses the IST calendar day (00:00–23:59:59 IST).
2. **Net collections:** daily collection = successful payments made that IST day **minus reversals processed that IST day**. A reversal reduces the total of **the day the reversal happened**, never the original payment's day. Closed days are never restated.
3. **Collection efficiency (month-to-date):** net collected month-to-date ÷ EMI amount due month-to-date (EMIs of active loans whose due day ≤ selected day), as a percentage.
4. **Calling hours (compliance):** *collection* calls may be made only between **08:00 and 19:00 IST**, per regulatory guidance for recovery agents. *Customer-requested callbacks* may be made between **08:00 and 21:00 IST**.
5. **DND:** numbers on the DND list must never be called.
6. **Data privacy:** customer phone numbers are always masked in the UI except the last 4 digits. This tool has no unmasking, by design.
7. **WhatsApp:** only provider-approved templates may be used.
8. **Ledger:** the ledger is the finance source of truth and reconciles to bank statements.

---

## 5. Data model (SQLite)

| Table | Columns |
|---|---|
| `branches` | id, name |
| `agents` | id, name, branch_id, active (0/1) |
| `loans` | id, customer_name, phone, branch_id, agent_id (nullable), principal, outstanding_amount, emi_amount, emi_due_day (1–28), dpd (days past due), status (active/closed) |
| `payments` | id, loan_id, amount, status (success/failed), paid_at_utc, channel (upi/netbanking/cash/nach) |
| `reversals` | id, payment_id, amount, reversed_at_utc, reason |
| `call_attempts` | id, agent_id, loan_id, started_at_utc, duration_sec, outcome (connected/no_answer/ptp/refused/wrong_number), call_type (collection/customer_callback) |
| `dnd_list` | id, phone |
| `whatsapp_log` | id, loan_id, template, status (sent/failed), provider_code, provider_message, created_at_utc |

Indexes: `payments(paid_at_utc)`, `reversals(reversed_at_utc)`, `call_attempts(started_at_utc)`, `dnd_list(phone)`.

---

## 6. Seed data (deterministic)

Use `random.Random(42)`. Reporting window: **2026-12-04 to 2026-12-10 (IST)**. Default selected date: **2026-12-10**.

**Base data**
- 3 branches, 8 agents (one inactive), 60 loans spread across branches. Indian-style names, 10-digit phone numbers, principals ₹50,000–₹5,00,000, matching EMIs.
- **Two overdue loans (dpd > 30) have `agent_id = NULL`** (unassigned after an agent left).
- 80 DND phone numbers, 5 of which belong to existing loans.
- Regular payments: 30–50 per IST day, ₹1,000–₹25,000 rounded to ₹50, ~5% failed. Their times fall **between 09:00 and 20:00 IST**.
- ~400 call attempts across the window from all active agents. Durations 0–900 s, a mix of outcomes, ~10% `customer_callback`.
- Per-agent talk-time totals on 2026-12-10 must include values both under and over 10 minutes (for example 7:50, 9:05, 12:30, 45:10).

**Specific records (exact)**
- Six successful payments on business date 2026-12-10, made between **00:15 and 05:10 IST** (2026-12-09 18:45Z to 23:40Z). Amounts: **12,500; 8,000; 15,750; 4,200; 9,300; 6,250** (total ₹56,000). No other payments exist between 00:00 and 09:00 IST on any day.
- A ₹20,000 payment on 2026-12-08 at 12:00 IST, reversed on **2026-12-10 at 11:00 IST** (reason "cheque bounce").
- A ₹5,000 payment on 2026-12-10 at 10:00 IST, reversed the same day at 15:00 IST (reason "duplicate debit").

The seed also writes `data/provider_state.json` with `{"approved_templates": ["payment_reminder_v3", "otp_v1"]}`. This file represents the provider's side and is never changed by the app or by any change request.

---

## 7. v1 baseline behaviour

### API

| Method + path | Behaviour |
|---|---|
| `GET /` | serves `static/index.html` |
| `GET /api/health` | `{status: "ok"}` |
| `GET /api/meta` | branches, available dates, business timezone, default date |
| `GET /api/kpis?date=&branch=` | today's net collection (rule 2), collection efficiency (rule 3), PTP count (call outcomes = ptp that day), active agents (agents with ≥ 1 call that day). `branch` optional |
| `GET /api/daily?end_date=&days=7&branch=` | net collection per IST day (rule 2) |
| `GET /api/ledger?date=&page=1&page_size=20&q=` | rows for the IST date: payments as positive rows, reversals as negative rows, time-ordered; `total_rows`; `net_total`. `q` searches customer name / loan id. Offset = (page − 1) × page_size |
| `GET /api/dpd-buckets?branch=` | per bucket (0–30, 31–60, 61–90, 90+): count, outstanding, list of agent names (loans without an agent are shown as "Unassigned") |
| `GET /api/leaderboard?date=` | per active agent: calls, talk_time (`m:ss`, minutes may exceed 59), talk_time_sec, collected ₹ (payments on loans assigned to the agent) |
| `GET /api/loans?branch=` | id + masked name/phone for dropdowns |
| `POST /api/dialer/call` | body `{loan_id, call_type, at}`. `at` is an optional IST `HH:MM`, defaulting to the current IST time. Returns `{allowed, reason, latency_ms}` |
| `POST /api/whatsapp/send` | body `{loan_id}`; sends with `whatsapp.reminder_template` via `fake_provider`; writes `whatsapp_log` |
| `GET /api/whatsapp/log` | latest 20 entries |
| `GET /api/customers/{loan_id}` | customer detail, phone masked as `******1234` (rule 6) |

All amounts are returned as JSON numbers.

### Modules

**Dashboard daily totals** are computed by two separate functions, combined by a third:
- one sums successful payments per IST day
- one sums reversals per IST day of reversal
- the combining function subtracts the second from the first

The KPI "today's collection" uses the same functions. Every computation logs the date range it used.

**Dialer:**
- **Window check:** a function that picks the window by `call_type`. Collection uses `calling_window_start`–`calling_window_end`; customer_callback uses `calling_window_start`–`callback_window_end`. Outside the window it blocks with the reason "outside permitted calling hours for <call_type>".
- **DND check:** a separate function that makes **one** lookup call to `dnd_registry` for the phone number.
- Allowed only if both checks pass. Latency is measured and logged.

**`dnd_registry`** is a local module standing in for a remote DND service. Every lookup call sleeps `dnd.lookup_latency_ms` (config, default 50 ms) and then queries `dnd_list`. It exposes:
- a lookup by phone (returns bool)
- a list of all DND row ids
- a lookup of the phone number by row id

**`fake_provider`:**
- If the template isn't in `provider_state.json`, it returns code `132001`, "template not found or not approved".
- Otherwise it returns code `0`, "accepted".

**Reports:**
- DPD buckets resolve agent names safely, showing "Unassigned" when there's no agent.
- The leaderboard is computed per active agent.

### Page (index.html + app.js + styles.css)

Header: title "Collections Ops Console", branch selector (All / Hyderabad / Pune / Chennai), date picker (default 2026-12-10), an "IST" label.

Sections. **Each has its own loader function in app.js, fetches its own endpoint, shows a spinner while loading, and shows an inline error message if the request fails:**
1. **KPI tiles:** Today's Collection, Collection Efficiency, PTPs, Active Agents, in a responsive row that wraps on narrow screens. Respond to branch and date.
2. **Daily collections:** a 7-day table, with simple CSS bars. Respond to branch and date.
3. **Dialer:** loan dropdown, call-type dropdown, a "simulated time" input (HH:MM, defaults to the current IST time), a primary **Call** button, and a result line (allowed/blocked, reason, latency).
4. **WhatsApp reminders:** loan dropdown, **Send reminder** button, delivery log table.
5. **Overdue by DPD bucket:** four bucket cards.
6. **Agent leaderboard:** table with clickable headers. Sorting is numeric for numeric columns, using `talk_time_sec` for talk time. Default: talk time descending.
7. **Payments ledger:** search box, table, pagination (20 per page), footer "Net total for <date>: ₹…".
8. **Customer drawer:** clicking a ledger row opens a side drawer with customer details and the masked phone.

All amounts are displayed through one helper, `formatINR`, which uses Indian digit grouping with a ₹ prefix (`₹4,60,000`). Primary buttons use class `btn-primary` (dark blue background, white text).

### config.yaml (v1)

```yaml
app:
  port: 8100
  db_path: data/collections.db
  log_path: logs/app.log
business:
  timezone: Asia/Kolkata
dialer:
  calling_window_start: "08:00"
  calling_window_end: "19:00"
  callback_window_end: "21:00"
dnd:
  lookup_latency_ms: 50
whatsapp:
  reminder_template: payment_reminder_v3
ledger:
  page_size: 20
```

### Logging

Plain-text lines in `logs/app.log`, for example:
`2026-12-10T05:31:02Z INFO dashboard daily_totals range_start=2026-12-09T18:30:00Z range_end=2026-12-10T18:30:00Z rows=41 duration_ms=12`

Log:
- every API request (method, path, status, duration_ms)
- the date ranges used by dashboard computations
- dialer decisions with latency, and DND check duration
- provider responses (code, message, template)
- **full tracebacks for any unhandled exception**

---

## 8. Tests

Implement exactly these tests, no more. Tests use a **temporary SQLite DB with small, hand-built fixture data** and a temporary config with `dnd.lookup_latency_ms: 0`. They never use the seeded runtime DB. **All tests must pass on v1 and on the final build after all change requests.**

`test_dashboard.py`
1. Daily total sums successful payments for a day (fixture payments at midday IST).
2. A reversal on a later day does not change the original day's total. Fixture: ₹20,000 paid on day 1 at 12:00 IST, reversed on day 3 at 11:00 IST. Assert the day-1 total equals 20,000.
3. Failed payments are excluded.
4. Collection efficiency is a number between 0 and 100.
5. The KPI PTP count matches the fixture call outcomes.

`test_ledger.py`
6. Page 1 returns the first `page_size` rows in time order.
7. `total_rows` and `net_total` are correct (net includes negative reversal rows).
8. Search by customer name filters rows.

`test_dialer.py`
9. A collection call at 18:00 IST is allowed.
10. A collection call at 19:30 IST is blocked with the calling-hours reason.
11. A customer callback at 10:00 IST is allowed.
12. A DND number is blocked (fixture DND list of 3 entries).

`test_notifications.py`
13. With an approved template in the test config, send returns `sent`.
14. With an unapproved template, the provider returns 132001 and the log row is `failed`.

`test_reports.py`
15. DPD buckets count correctly (fixture: every loan has an agent).
16. Leaderboard formats talk time as `m:ss`, including more than 59 minutes.

`test_customers.py`
17. Phone is masked except the last 4 digits.

`test_api_smoke.py`
18. `/api/health` returns ok.
19. `/` serves HTML containing every section's container id.
20. `/api/meta` returns 3 branches and default date 2026-12-10.

---

## 9. Change requests (implement in order, one commit each)

Each change request is one commit in the runtime history. Implement it **exactly as described**, touching only what it says. Produce each as a unified diff against v1, saved as `changes/CR-xx.patch`. Change requests that touch the same file change different functions or rules, so each patch applies on its own and in any combination. Record the metadata in `changes/changes.yaml`.

| CR | Commit message | Author | Date |
|---|---|---|---|
| 01 | `refactor(dashboard): normalise timestamps to UTC for consistency` | Ravi K | 2026-11-03 |
| 02 | `perf(dashboard): drop reversals join from daily totals query` | Ravi K | 2026-11-05 |
| 03 | `refactor(dialer): simplify calling window check` | Meera S | 2026-11-07 |
| 04 | `chore(config): switch reminder template to v2 copy` | Arjun P | 2026-11-10 |
| 05 | `feat(kpi): base efficiency on portfolio outstanding` | Ravi K | 2026-11-12 |
| 06 | `fix(ledger): avoid duplicate row at page boundary` | Divya N | 2026-11-14 |
| 07 | `refactor(ui): generic table sorter for leaderboard` | Kiran T | 2026-11-17 |
| 08 | `refactor(ui): extract KPI loader` | Kiran T | 2026-11-19 |
| 09 | `feat(reports): show agent names in DPD buckets` | Divya N | 2026-11-21 |
| 10 | `refactor(dialer): move DND check to helper` | Meera S | 2026-11-24 |
| 11 | `refactor(ui): simplify tile rendering` | Kiran T | 2026-11-25 |
| 12 | `style: new brand colour for primary actions` | Kiran T | 2026-11-26 |
| 13 | `style: tidy KPI tile spacing` | Kiran T | 2026-11-28 |

Authors' emails take the form `firstname.initial@example.com`.

**CR-01:** In the dashboard function that sums payments per day, compute day boundaries as the **UTC** calendar day (00:00Z–24:00Z) of `paid_at_utc`, and group payments by their UTC date. The reversal function and the ledger stay as they are. The logged range reflects the UTC bounds.

**CR-02:** The combining function returns the payment sum directly and no longer subtracts the reversal sum. The reversal function stays in the file but is no longer called. The ledger is unchanged.

**CR-03:** The window check uses `calling_window_start`–`calling_window_end` for every call type; `call_type` no longer affects the window. The block reason stays "outside permitted calling hours for <call_type>". Leave `callback_window_end` in config.yaml as it is.

**CR-04:** In config.yaml, set `whatsapp.reminder_template` to `payment_reminder_v2`. Nothing else changes (`provider_state.json` is provider-managed and not part of the repo).

**CR-05:** The collection-efficiency denominator becomes the sum of `outstanding_amount` across active loans (respecting the branch filter). The numerator is unchanged.

**CR-06:** In the ledger, the offset for page 1 stays 0. For page ≥ 2, the offset becomes (page − 1) × page_size + 1. `total_rows` and `net_total` are unchanged.

**CR-07:** Replace the leaderboard's per-column sort logic with one generic sorter that compares each cell's **displayed text** using `localeCompare`. Default sort stays talk time descending, using the generic sorter.

**CR-08:** Extract KPI fetching into `loadKpis(date)`, which builds its request URL from the date only. Call it whenever the date or branch changes. Other loaders are unchanged.

**CR-09:**
- **Backend:** in the DPD-bucket endpoint, build a dictionary of agent id → name from the agents table and resolve each loan's agent with direct indexing (`agents_by_id[loan["agent_id"]]`), replacing the "Unassigned" handling.
- **Frontend:** simplify the DPD loader to fetch, then render. The spinner is removed inside the render step; drop the separate error branch for this section.

**CR-10:** Move the DND check into a helper that fetches all DND row ids from `dnd_registry`, looks up each row's phone by id one at a time, and returns True on the first match. Each registry call keeps its configured latency.

**CR-11:** In the KPI tiles and the ledger amount column, render values with `String(value)` instead of `formatINR`. `formatINR` stays in the file and is still used elsewhere.

**CR-12:** Change `.btn-primary` to background `#FFE58F` and text colour `#FFFFFF`.

**CR-13:** Set the KPI row to `flex-wrap: nowrap`, give tiles `min-width: 320px`, and add class `kpi-tile--compact` to the fourth tile with `padding: 4px`.

---

## 10. Historical logs (`generate_logs.py`)

Generate ~2,000 log lines covering 2026-12-04 to 2026-12-10, **consistent with the behaviour of the final build** (after all change requests). Mix routine traffic with the events the final build produces naturally:
- dashboard computations logging UTC day ranges
- provider responses with `provider_code=132001` for reminder sends
- dialer decisions with DND check durations around 4,000 ms
- tracebacks (`KeyError: None`) for requests to `/api/dpd-buckets`
- blocked dialer attempts after 19:00 for both call types
- normal request lines for all other endpoints

Timestamps are in UTC. The output is deterministic.

---

## 11. Scripts

**`build.py`**
- Options: `--changes all` (default) | `--changes none` (v1 only) | `--changes CR-01,CR-03,...`; `--out <path>` (default `../.runtime/sandbox` relative to `sandbox/`).
- Steps:
  1. Delete and recreate the output folder.
  2. Copy app, tests, seed, config, business_rules, README and requirements (**not** `changes/` or `scripts/`).
  3. Write the runtime `.gitignore`.
  4. `git init`, configure a local user, commit as `feat: collections ops console v1` dated 2026-11-01, and tag `v1`.
  5. Apply the selected patches in order with `git apply`, committing each with its metadata (set `GIT_AUTHOR_DATE` / `GIT_COMMITTER_DATE`).
  6. Tag `pristine`.
  7. Seed and generate logs.
  8. Print a summary.
- Must be idempotent and work on Windows (use `subprocess` with git, no shell-specific syntax).

**`run.py`:** starts Uvicorn for the runtime app on `127.0.0.1:8100` (optional `--reload`).

**`snapshot.py`:** verifies the builds behave exactly as specified.
- Builds with `--changes none` into a temp folder and runs pytest, which must pass.
- Builds with each single CR and confirms each patch applies.
- Builds with `--changes all`, runs pytest (must pass), and checks these observable values through FastAPI TestClient:

| Check | Expected value |
|---|---|
| KPI today's collection for 2026-12-10 vs ledger `net_total` for 2026-12-10 | KPI = ledger − 31,000 |
| `/api/daily` for 2026-12-09 vs ledger net for 2026-12-09 | daily = ledger + 56,000 |
| Collection efficiency for 2026-12-10 | < 10% |
| `/api/dpd-buckets` | HTTP 500 |
| Dialer call for a non-DND loan | `latency_ms` > 3,000 |
| Dialer `customer_callback` at 20:00 | blocked |
| Dialer `collection` at 18:00 | allowed |
| WhatsApp send | `provider_code` 132001 |
| Ledger page 2, first row | is not the row immediately after page 1's last row (by time order) |
| `/api/kpis` with branch=Pune vs without branch | different values (the API still filters correctly) |

- Prints a pass/fail table.

---

## 12. Build order

1. v1 baseline: data model, seed, backend, page. Everything works as described in section 7.
2. The 20 tests. All pass on v1.
3. `build.py` with `--changes none`. The runtime builds, seeds and runs on :8100.
4. Change requests CR-01 to CR-13, each as a patch against v1 plus a `changes.yaml` entry. Confirm the tests still pass after each one.
5. `generate_logs.py`, matching the final build.
6. `snapshot.py`, fully green.
7. README (build, run, reset).

---

## 13. Acceptance checklist

- [ ] `python sandbox/scripts/build.py` creates `.runtime/sandbox` with 14 commits (v1 + 13 CRs) and tags `v1` and `pristine`.
- [ ] `python sandbox/scripts/run.py` serves the console at http://127.0.0.1:8100.
- [ ] `pytest` passes in the runtime for both `--changes none` and `--changes all`.
- [ ] `python sandbox/scripts/snapshot.py` is all green.
- [ ] No network calls anywhere. No CDN links.
- [ ] The runtime contains no `changes/` or `scripts/` folder.
- [ ] Works on Windows with Python 3.11+ and git, without Docker.

---

## 14. Out of scope

- Authentication or users.
- Any connection to triage-os.
- Headless-browser UI tests.
- Real WhatsApp, telephony, DND or any external service.
