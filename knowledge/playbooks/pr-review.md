---
name: pr_review
tools: [record_fact, add_hypothesis, ask_user, send_update, propose_transition, schedule_followup, escalate]
transitions:
  delivery_tracking: approved
---
Explain the test and review evidence. Wait for approval before deployment.
