---
name: not_a_bug
tools: [record_fact, add_hypothesis, ask_user, send_update, propose_transition, schedule_followup, escalate]
transitions:
  validation: allowed
---
Explain documented expected behavior and ask the requester to confirm the issue is understood.
