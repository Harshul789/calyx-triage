# Triage OS architecture

The localhost API and CLI share the same SQLite store and workflow. A case event enters the queue, a worker claims a per-case lease, and Gemini receives the case record and active playbook. The policy gate validates the action before the executor handles it. The case timeline records decisions, calls, refusals, approval waits, and results.

```mermaid
flowchart LR
    UI["React UI and CLI"] --> Queue["SQLite event queue"]
    Queue --> Worker["Leased worker"]
    Worker --> Gemini["Gemini Flash"]
    Gemini --> Policy["Tool and approval policy"]
    Policy --> Evidence["Read-only sandbox connector"]
    Policy --> Local["Case, PRD, and ticket records"]
    Policy --> Approval["Human approval and exact action"]
    Approval --> Deploy["Sandbox restart and health check"]
    Local --> Record["case.md and audit timeline"]
```

The template, generated sandbox, platform database, evaluation ground truth and runtime knowledge have distinct locations. Only registered sandbox sources and the runtime knowledge context feed the agent. SQLite tracks case state and spend. Markdown is a derived view or versioned knowledge, depending on its location.

The sandbox supervisor owns the application process and acknowledges deployment requests by token and revision. Git worktrees isolate candidate edits. Running changed Python additionally requires an operator-provided isolated executor. The scorer reads captured synthetic case evidence outside the agent connector boundary.
