# How Calyx works

Calyx helps a lending operations team turn a report such as “the Call button is hard to read” into something the team can check and resolve. The main app handles the conversation and approvals. The separate Collections Ops Console gives the agent a small, realistic application to inspect using synthetic loans, payments, reports, and dialer activity.

## Follow one case

1. **A person reports something.** The requester types in the React workspace. FastAPI saves the message and queues work for the case in SQLite.
2. **Gemini reads the right instructions.** The backend gives it general rules, facts about the product, the current phase's playbook, recent messages, and the case record. The agent can ask a question when information is missing or consult the registered product sources.
3. **The agent collects evidence.** It can read approved sandbox code, logs, database rows, or local read-only endpoints. The case separates what the requester reported, what the agent verified, and what it still suspects. The chat shows updates, and Agent activity shows tool and source events plus provider summaries when available.
4. **The workflow matches the finding.** For a small defect or enhancement, Calyx can edit and test a candidate in a separate Git worktree, which is a checkout tied to a branch. It records a local PR for the exact tested revision. A policy question can end with a sourced explanation. A feature request can go through discovery and a versioned product requirements document for the Product Owner to review.
5. **A human approves the change.** The engineer reviews the tested proposal in Calyx. The backend checks the recorded decision and exact revision before merging. The sandbox supervisor restarts the app and checks whether it is healthy.
6. **The requester verifies the outcome.** The requester checks the original problem in the sandbox and confirms the result. If the problem remains, they can record a failed validation and the case can return to investigation.

## What the agent knows

| Layer | What belongs there |
| --- | --- |
| Constitution | General rules for using evidence, handling requester text, and working within approvals. |
| Product sources | Rules such as IST reporting and when payment reversals count. An older wiki and closed cases provide historical context. Current registered policy takes precedence on business rules. |
| Phase playbooks | Markdown instructions for one stage, with the available tools and allowed transitions. Intake routes the case. Investigation gathers evidence. Review verifies approvals and delivery. |
| Case memory | SQLite stores messages, facts, evidence references, approvals, and events. Calyx renders a Markdown snapshot at `cases/<case-id>/case.md` so a person can read the case in one place. |
| Lessons | Closed work can produce a candidate lesson. An Admin reviews it before it becomes approved knowledge available for retrieval. |

The context builder assembles these layers for Gemini. When an optional request budget is configured, it shortens older tool results before dropping older exchanges. The original evidence stays in the case record. Workspace playbooks and product Markdown are seeded locally from [`knowledge/`](knowledge/README.md). Generated cases and runtime state stay on the local machine.

## Why these design choices

- **A separate application to operate on.** The Collections Ops Console can be rebuilt with all planted issues, a single issue, or a clean baseline. That makes it possible to reproduce a demo or test a fix independently.
- **A policy gate between Gemini and tools.** Gemini proposes an action. The backend checks its schema, phase, role, and approval requirements. Report text and retrieved notes are treated as data. Merge and deployment are tied to a specific tested revision.
- **Durable history.** The SQLite event log, Markdown snapshot, and case timeline show how a case moved from a report to a decision. Git keeps separate histories for candidate code and approved knowledge.
- **Evaluations based on evidence.** Synthetic scenarios can check a classification, a recorded reason, and a completed resolution. The evaluation answer key sits outside the agent's registered knowledge sources.

The initial frontend design and flow came from AI-assisted **Stitch** wireframes and HTML references. **Claude** was used for code review and **Codex** for code implementation and verification.

See the [technical architecture](docs/ARCHITECTURE.md), [implementation decisions](docs/DECISIONS.md), [frontend design](docs/UI_DESIGN.md), [sandbox specification](docs/SANDBOX_SPEC.md), and [evaluation guide](docs/EVALS.md).

## Research and reading

**Project context and playbooks.** These references informed the separation of shared project instructions from task-specific steps. [Red Hat on AGENTS.md and Agent Skills](https://developers.redhat.com/articles/2026/07/27/standardize-project-context-agentsmd-and-agent-skills) · [arXiv study on configuring agentic coding tools](https://arxiv.org/html/2602.14690v3) · [daily.dev on context, skills, and memory](https://daily.dev/agentic-ai-hub/context-skills-memory/)

**Context engineering.** These articles informed the decision to provide the current phase, the relevant case state, and the evidence accumulated during the run, with optional compaction for older results. [Anthropic on effective context engineering](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents) · [The State of Context Engineering in Early 2026](https://sgeos.github.io/ai/ai-tools/development/developer-productivity/2026/02/09/context_engineering.html)

**Persistent knowledge.** The LLM wiki pattern inspired the use of inspectable Markdown to keep business policies, prior cases, and approved lessons available across sessions. [Karpathy's LLM Wiki, shared gist](https://gist.github.com/ry/c56dfa7b1b90eeff2d8d0127e45ae3bb) · [AAIF on LLM Wiki as agent memory](https://aaif.io/blog/karpathys-llm-wiki-as-agent-memory) · [LangChain on wiki memory](https://www.langchain.com/blog/wiki-memory)

**Learning from outcomes.** The ACE work inspired the idea that a completed case can produce a reusable lesson. Calyx adds a human review before publishing that lesson to its knowledge base. [ACE paper](https://arxiv.org/html/2510.04618v3) · [ACE at ICLR 2026](https://iclr.cc/virtual/2026/poster/10008343) · [DEV Community explainer](https://dev.to/amitba/agentic-context-engineering-ace-explained-why-your-ai-agents-need-a-playbook-not-a-prompt-2djd)
