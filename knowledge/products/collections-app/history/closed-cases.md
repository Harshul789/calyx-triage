# Closed collections support cases

## COL-204 · Month-end dashboard mismatch

Closed 18 March 2026. Finance noticed payment totals on the dashboard differed from the bank reconciliation after midnight. The prior reporting job assigned early-morning IST payments to the previous UTC date. Engineering corrected the reporting day cutover and Finance confirmed the affected month-end totals.

## COL-271 · Repeat WhatsApp reminders after manual retry

Closed 22 June 2026. Two operators retried the same reminders after a status dashboard refresh. Support reconciled the affected batch and reminded operators to check the delivery log before retrying. Loan servicing confirmed that the outstanding balances were unchanged.

## COL-319 · Closed loans visible in overdue follow-up list

Closed 9 September 2026. A saved branch view included recently closed loans after a status import. Operations confirmed the source records were closed. The report was corrected to use current loan status, and branch leads verified the next morning's queue.
