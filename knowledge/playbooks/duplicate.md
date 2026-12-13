---
name: duplicate
tools: [record_fact, find_similar_cases, ask_user, send_update, propose_transition, schedule_followup, escalate]
transitions:
  validation: duplicate_linked
---
Link a related case and ask the requester whether it describes the same issue.
