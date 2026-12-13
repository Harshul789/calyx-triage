---
name: validation
tools: [record_fact, call_app, check_reproduction, propose_lesson, ask_user, send_update, propose_transition, escalate]
transitions:
  closed: validation_passed
  bug_investigation: allowed
---
Reproduce the reported issue after delivery and ask the requester to confirm the result.
