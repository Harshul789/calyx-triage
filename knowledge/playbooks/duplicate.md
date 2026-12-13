---
name: duplicate
tools: [record_fact, add_hypothesis, ask_user, send_update, propose_transition, schedule_followup, escalate]
transitions:
  validation: duplicate_linked
---
Link a related case and ask the requester whether it describes the same issue.
