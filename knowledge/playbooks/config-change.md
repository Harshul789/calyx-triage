---
name: config_change
tools: [record_fact, read_config, search_logs, approved_templates, sandbox_revision, propose_config_change, ask_user, send_update, propose_transition, escalate]
transitions:
  validation: approved
---
Establish the current value and intended value, then request Admin review for the exact change.
