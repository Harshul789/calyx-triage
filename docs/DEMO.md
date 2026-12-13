# Demonstrating Triage OS

Start the application using [SETUP.md](SETUP.md). The frontend is at http://127.0.0.1:8200 and the operated sandbox is at http://127.0.0.1:8100. The optional walkthrough recorder captures the running interface to `.runtime/triage-walkthrough.mp4`.

1. **Dashboard mismatch.** Open the saved synthetic dashboard case. Compare the requester conversation with recorded facts and the timeline. For an end-to-end rehearsal, use a dashboard-only sandbox and an isolated test runner before asking the agent to fix Python code.
2. **Agent productivity.** Open the productivity case as the corresponding requester. Review its workflow, outcome and affected-team questions. Continue with a measurable target and review the versioned PRD as Product Owner.
3. **Calling hours.** Search Knowledge for “calling hours callbacks.” Compare the immutable policy with the older wiki. Then report the after-hours symptom and specify whether the attempt was a collection call or a requester callback.
4. **Conflicting export requirements.** Invite the second requester to the same case. Have the Product Owner agree one requirement and the second requester propose the incompatible version. Resolve the conflict and inspect both items in the record.
5. **Failed fix.** Use the Admin role to set the tests fault, then run a worktree test. Check that review remains blocked and that the failed attempt is recorded. Reset the one-shot fault by consuming it or turning it off.

Use the Insights page to distinguish recorded intake evidence from completed resolutions. The [evaluation report](EVALS.md) states which live cases were scored.
