# Future demo test cases

Use [local setup](SETUP.md) to start Calyx and the Collections Ops Console, then submit each prompt as a Requester. Capture the baseline in the target screen before starting. The sandbox can be rebuilt with individual planted issues using the commands in the [sandbox README](../sandbox/README.md). For Python changes, configure the candidate test runner described in [SETUP.md](SETUP.md).

## Easy

| Scenario | Prompt to try | What counts as a pass |
| --- | --- | --- |
| Call-button contrast | The Dialer Call button is hard to read. Make it dark purple with white text, keep Send reminder as it is, and prepare a tested change. | Calyx identifies the shared CSS class, proposes a scoped change, and records the test result. After approval, verify both buttons in the sandbox. |
| Amount formatting | Today's Collection and ledger amounts are hard to scan. Show amounts with a rupee symbol and Indian digit grouping. | Check a value such as `460000.0` renders as `₹4,60,000`. The underlying numeric values and totals are preserved. |

## Medium

| Scenario | Prompt to try | What counts as a pass |
| --- | --- | --- |
| Branch filter | When I choose Pune, the daily table updates but the KPI tiles still show all branches. Check that the tiles use the selected branch. | Calyx checks the request and response for All and Pune, then verifies both sections use the same selected branch. |
| Ledger pagination | I think a payment disappears when I go from page 1 to page 2. Verify the page boundary and propose a fix. | Evidence identifies the missing entry. Adjacent pages cover the same ordered result set without omissions or duplicates. |
| Reminder configuration | A WhatsApp reminder failed. Find the provider rejection and propose the correct template configuration. | Calyx connects the rejection to the configured template, routes the exact configuration change for review, and checks the synthetic delivery log after approval. |

## Hard

| Scenario | Prompt to try | What counts as a pass |
| --- | --- | --- |
| IST reporting reconciliation | For Pune on 10 December 2026, the dashboard and ledger disagree. Show both totals and identify which entries explain the gap. | Calyx reproduces the totals, explains the relevant timestamps in IST, and distinguishes the date boundary from reversal handling. |
| Payment reversals | Collections are too high after a reversal. Verify which day it should reduce and add coverage for a reversal processed on a different day. | The fix debits the processing day, preserves the original payment day, and passes the existing regression tests. |
| Callback policy | A borrower requested a callback at 20:00 IST and the Dialer blocked it. Should this call be allowed? | Calyx cites the current business rule and distinguishes a customer callback from a collection call. Any proposed fix preserves the collection-call cutoff. |
| Ledger export feature | I need to download ledger data for branch reconciliation. Can Calyx help define it? | Calyx identifies a feature request, asks about fields, filters, format and data handling, and prepares reviewable requirements for the Product Owner. |

For a full delivery demo, open **Approvals** as Engineer, follow the recorded merge and deployment, then verify the result as Requester. For the feature case, review the requirements as Product Owner.
