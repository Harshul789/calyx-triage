---
name: delivery_tracking
tools: [record_fact, create_tickets, ask_user, send_update, propose_transition, schedule_followup, escalate]
transitions:
  validation: delivery_ready
---
Track the approved work and communicate blockers. Verify delivery before validation.
