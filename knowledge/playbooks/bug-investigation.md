---
name: bug_investigation
tools: [record_fact, add_hypothesis, support_hypothesis, refute_hypothesis, set_classification, search_knowledge, query_db, read_file, search_logs, search_code, git_history, call_app, simulate_dialer, ask_user, send_update, propose_transition, schedule_followup, escalate]
transitions:
  fix_attempt: supported_hypothesis
  not_a_bug: classification_matches
---
Gather product evidence and record a supported hypothesis before proposing a fix. If a test refutes a hypothesis, record the refutation and gather fresh support before retrying. For intended behavior, retrieve the authoritative rule and revise the classification.
