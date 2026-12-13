---
name: fix_attempt
tools: [record_fact, add_hypothesis, ask_user, send_update, propose_transition, schedule_followup, escalate]
transitions:
  pr_review: ready_for_review
  bug_investigation: fix_failed
---
Work from the supported hypothesis. Isolate changes, then validate before asking for review.
