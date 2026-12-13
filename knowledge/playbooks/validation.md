---
name: validation
tools: [record_fact, add_hypothesis, ask_user, send_update, propose_transition, schedule_followup, escalate]
transitions:
  closed: validation_passed
  bug_investigation: allowed
---
Reproduce the reported issue after delivery and ask the requester to confirm the result.
