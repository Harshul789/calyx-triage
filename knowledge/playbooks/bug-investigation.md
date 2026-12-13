---
name: bug_investigation
tools: [record_fact, add_hypothesis, ask_user, send_update, propose_transition, schedule_followup, escalate]
transitions:
  fix_attempt: supported_hypothesis
  not_a_bug: allowed
---
Gather product evidence and record a supported hypothesis before proposing a fix. Ask only for missing facts that matter.
