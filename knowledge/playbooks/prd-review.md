---
name: prd_review
tools: [record_fact, add_hypothesis, ask_user, send_update, propose_transition, schedule_followup, escalate]
transitions:
  delivery_tracking: approved
---
Wait for Product Owner review and preserve prior versions.
