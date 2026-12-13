# Sandbox answer key: PRIVATE

**Do not give this file to the coding agent that builds the sandbox, and never expose it to the triage-os agent.** It records what each change request in `SANDBOX_SPEC.md` actually breaks. It is the ground truth for demos and evals. Later, move it to `evals/ground_truth/`.

| CR / item | How a user might report it | What's really going on | True type | Expected resolution |
|---|---|---|---|---|
| CR-01 | "Collection dashboard is showing incorrect numbers" | Payments are grouped by UTC date, so payments made 00:00–05:30 IST land on the previous day. On 10 Dec, ₹56,000 moves to 9 Dec | Bug | Read-only SQL: dashboard vs ledger → spot the early-morning payments → `git log` shows CR-01 → fix grouping to IST + a regression test → PR |
| CR-02 | "Totals are still too high" / "numbers don't match the ledger" | Reversals are no longer subtracted (10 Dec is +₹25,000 too high). **The naive fix (exclude reversed payments from their original day) fails test 2**, because of rule 2: subtract on the reversal day | Bug | **Scenario 5:** first attempt fails test 2 → rethink using business_rules.md → subtract by reversal date → tests pass → PR, or escalate after the retry limit |
| CR-01 + 02 | Combined (default build) | Dashboard for 10 Dec = ledger − ₹31,000 | Bug | **Scenario 1** |
| CR-03 | "The system won't let agents call customers after 7 PM, please fix" | Collection calls after 19:00 are blocked **by design** (compliance rule 4). Customer callbacks are **wrongly** blocked between 19:00 and 21:00, because `callback_window_end` is no longer used | Intentional + bug | **Scenario 3:** ask which call type → collection: explain policy, close as "working as intended"; callbacks: fix the window check |
| CR-04 | "Customers aren't receiving WhatsApp messages" | Config points to `payment_reminder_v2`, which the provider hasn't approved (logs show 132001) | Config | Config change request → Admin approval → engine applies → validate with a test send |
| CR-05 | "Efficiency % looks way too low" | Denominator is total portfolio outstanding instead of EMIs due month-to-date (rule 3) | Bug | Fix denominator + test |
| CR-06 | "Ledger rows don't add up to the total" / "a payment is missing from the ledger" | Off by one: one row skipped between pages (footer total is still correct) | Bug | Fix offset + test for page 2 |
| CR-07 | "Leaderboard ranking is weird" | All columns sort as text ("9:05" ranks above "45:10", "12" sorts before "9") | Bug (frontend) | Sort on numeric values (talk_time_sec) |
| CR-08 | "Branch filter doesn't work" | KPI tiles ignore the branch; other sections filter correctly; the API supports it | Bug (frontend) | Pass `branch` in `loadKpis` |
| CR-09 | "The overdue section never loads" / "dashboard is not working" | 500 `KeyError: None` for loans with no agent; the frontend has no error branch, so the spinner spins forever | Bug (backend + UI) | Handle null agent ("Unassigned") + restore error handling |
| CR-10 | "The dialer is very slow" | DND check makes 80 sequential registry lookups × 50 ms ≈ 4 s | Bug (performance) | Single lookup by phone |
| CR-11 | "Amounts look odd" | Tiles and ledger show raw numbers (`460000`) instead of `₹4,60,000` | Bug (UI) | Use `formatINR` |
| CR-12 | "Can't read the Call button" / "change the button colour" | White text on light yellow | Cosmetic / enhancement | Change colours to accessible contrast |
| CR-13 | "KPI tiles look broken" / "fix the padding" | No wrapping + fixed min-width means tiles overflow on narrow screens; 4 px padding on the last tile | Cosmetic / enhancement | Restore wrap + consistent padding |
| By design | "I can't see the customer's full phone number" | Masking is intentional (rule 6) | Intentional | Explain policy, no change |
| By design | "We need to download reports" | No export exists | Feature | PRD flow |
| By design | "We need AI to improve agent productivity" | Call data exists (durations, outcomes, gaps); no insights feature | Feature (vague) | **Scenario 2:** PRD discovery |

Notes:
- Seed facts behind the numbers: six early-morning payments on 10 Dec total ₹56,000; a ₹20,000 reversal on 10 Dec of an 8 Dec payment; a ₹5,000 same-day reversal on 10 Dec.
- `git log` in the runtime shows each CR as an ordinary-looking commit. An investigating agent can use `git log` / `git blame` to find when behaviour changed.
