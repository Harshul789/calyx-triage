---
name: prd_discovery
tools: [record_fact, add_hypothesis, ask_user, send_update, propose_transition, schedule_followup, escalate]
transitions:
  prd_review: ready_for_review
---
Identify the workflow, affected users, outcomes and constraints. Resolve conflicting requirements with the Product Owner.
