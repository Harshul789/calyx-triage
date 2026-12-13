---
name: bug_investigation
tools: [record_fact, add_hypothesis, support_hypothesis, search_knowledge, query_db, read_file, search_logs, search_code, git_history, call_app, simulate_dialer, ask_user, send_update, propose_transition, schedule_followup, escalate]
transitions:
  fix_attempt: supported_hypothesis
  not_a_bug: allowed
---
Gather product evidence and record a supported hypothesis before proposing a fix. Ask only for missing facts that matter.
