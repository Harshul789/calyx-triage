---
name: config_change
tools: [record_fact, read_config, search_logs, approved_templates, sandbox_revision, propose_config_change, ask_user, send_update, propose_transition, escalate]
transitions:
  validation: approved
---
Read config and establish the existing dotted key, current value, proposed value, and reason. Bind the proposal to the current Git revision and request Admin approval. For a WhatsApp template, verify provider approval first.
