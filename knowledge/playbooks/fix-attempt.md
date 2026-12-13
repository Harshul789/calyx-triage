---
name: fix_attempt
tools: [record_fact, add_hypothesis, refute_hypothesis, read_file, search_code, start_fix_attempt, edit_file, run_tests, open_pr, ask_user, send_update, propose_transition, escalate]
transitions:
  pr_review: ready_for_review
  bug_investigation: fix_failed
---
Work from the supported hypothesis. Isolate changes, then validate before asking for review.
