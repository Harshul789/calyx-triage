---
name: config_change
tools: [record_fact, add_hypothesis, ask_user, send_update, propose_transition, schedule_followup, escalate]
transitions:
  validation: approved
---
Establish the current value and intended value, then request Admin review for the exact change.
