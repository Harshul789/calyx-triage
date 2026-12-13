from backend.connectors.git_ops import git
from backend.runtime.fixes import Fixes
from backend.runtime.validation import check_reproduction
from .registry import TEXT, Tool, arguments


ID = {"type": "integer", "minimum": 1}
STRING = {"type": "string", "maxLength": 12000}


def tools(settings, workflow, playbook):
    fixes = Fixes(settings, workflow)

    def wire(method):
        return lambda _cases, case, args: method(case, **args)

    return {
        "start_fix_attempt": Tool("Create a sandbox Git worktree for the supported hypothesis.",
                                  arguments({"hypothesis": TEXT}),
                                  wire(lambda case, hypothesis: fixes.attempt(case, hypothesis, playbook.max_attempts))),
        "edit_file": Tool("Replace exactly one occurrence in an application or test file. A new test needs new_file=true.",
                          arguments({"attempt": ID, "relative": TEXT, "before": STRING,
                                     "after": STRING, "new_file": {"type": "boolean"}},
                                    ["attempt", "relative", "before", "after"]),
                          wire(fixes.edit)),
        "run_tests": Tool("After editing the specified attempt, run its sandbox tests. A passing result includes the tested commit to use for review.",
                          arguments({"attempt": ID}), wire(fixes.tests)),
        "open_pr": Tool("Open a local PR for the exact tested commit and save the diff and test report.",
                        arguments({"attempt": ID, "title": TEXT}), wire(fixes.open_pr)),
        "merge_pr": Tool("Request Engineer approval to merge this exact PR commit and restart the sandbox.",
                         arguments({"pr_id": ID, "commit": {"type": "string", "pattern": "^[0-9a-f]{40}$"}}),
                         wire(fixes.merge_pr), needs_approval=True, approval_role="engineer"),
        "propose_config_change": Tool("Request Admin approval for an existing product config setting. Use its dotted key and give both values as text.",
                                      arguments({"key": TEXT, "current": TEXT, "replacement": TEXT, "base": {
                                          "type": "string", "pattern": "^[0-9a-f]{40}$"}}, ["current", "replacement", "base"]),
                                      wire(fixes.configure), needs_approval=True, approval_role="admin"),
        "sandbox_revision": Tool("Read the current sandbox Git revision for binding a config proposal.",
                                 arguments({}), lambda *_: {"commit": git(fixes.trees.root, "rev-parse", "HEAD")}),
        "check_reproduction": Tool("Compare a documented JSON field with its expected JSON value after delivery.",
                                   arguments({"path": TEXT, "params": {"type": "object",
                                              "additionalProperties": {"type": ["string", "integer"]}},
                                              "field": TEXT, "expected": TEXT}),
                                   lambda cases, case, args: check_reproduction(settings, cases, case, **args)),
    }
