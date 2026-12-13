---
name: prd_review
tools: [record_fact, approve_prd, send_update, propose_transition, schedule_followup, escalate]
transitions:
  delivery_tracking: approved
---
Wait for Product Owner review and preserve prior versions.
