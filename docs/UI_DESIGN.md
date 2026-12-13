# Calyx: App Pages Design Brief

Calyx is an AI operations platform for lending teams. A person describes a problem in plain words, for example "the collection dashboard is showing incorrect numbers". An AI agent clarifies it, investigates the company's systems, then fixes it, explains it, or writes a product spec. People approve the important steps.

The landing page already exists. This brief covers the four app pages. Keep the landing page's look and feel: a white background, black text, one accent colour for buttons and highlights, serif headlines, clean sans text, pill buttons, and the line-art flower as the brand image. **Choose the exact colours, sizes and spacing yourself.** Small details will be refined later in code.

General principles:
- Calm and spacious, like the landing page.
- One main button per view.
- No emojis.
- Status is shown with words on small tags, not colour alone.

---

## Shared header (all four pages)

- **Left:** logo and the name Calyx.
- **Middle:** links to Cases, Approvals and Insights. Approvals shows a small count when something is waiting.
- **Right:**
  - **Simulated time,** with a "+1 day" button. The product fast-forwards time to show follow-ups.
  - **Spend:** how much AI budget is used, e.g. "$0.42 of $5".
  - **Person switcher:** pick a demo person and role (requester, product owner, engineer, admin).

---

## 1. Start: choose a system and describe a problem

A single centred column with plenty of space at the top.

- **Top:** a serif headline ("What's going wrong?") with a short subtitle.
- **Below it:** cards for the systems Calyx can work on. There's one today, the "Collections Ops Console"; leave room for more. Each card shows the name, a short description, whether it's running, and a link to open the system.
- **Then:** a large text box to describe the problem, with the main **Start** button inside it on the right. A few suggestion chips with sample problems sit under the box.
- **Bottom:** a simple list of recent cases (title, type, stage, who it's waiting on, last update). Clicking one opens the Case room.

---

## 2. Case room: one case, start to finish

The main screen of the product.

- **Top band:** the case number, the original request as a title, small tags for type, stage and who it's waiting on. On the right, a small flower that opens more as the case progresses.
- **Left side, the conversation:**
  - messages between the person and the agent
  - small live lines showing what the agent is doing ("Checking payments…", "Running tests…")
  - an action card above the reply box when the current person needs to approve or confirm something
  - the reply box at the bottom
- **Right side, a details panel with four tabs:**
  - **Overview:** the current stage, what type of issue the agent thinks it is and why, and an option for a person to correct it.
  - **Evidence:** the facts the agent found, each with its source, and its ideas about the cause.
  - **Resolution:** what was done. Depending on the case: fix attempts and the code change, a proposed setting change, an explanation, or a product spec.
  - **Timeline:** every step in order, including actions the agent wasn't allowed to take, and the cost of AI calls.

---

## 3. Approvals: decisions waiting for the current person

- **Top:** the page title, with tabs for "Waiting on me", "All open" and "Reminders".
- **Left side:** a list of items to decide: code changes, setting changes, product specs, conflicting requests, suggested lessons. Each shows what it is, which case it belongs to, and how long it has waited.
- **Right side:** the selected item. Why the agent is asking, what exactly would change, an optional comment, and **Approve** / **Reject** buttons.
- **The Reminders tab** lists the agent's follow-up messages to this person.

---

## 4. Insights: how the agent is doing

- **Top:** the page title, with tabs for Quality, Spend, Learning and Controls.
- **Each tab** starts with a row of a few big numbers with small labels (the same style as the landing page's numbers), followed by a table or simple chart.
  - **Quality:** results of evaluation runs.
  - **Spend:** budget used and cost per case.
  - **Learning:** lessons the agent suggests for approval, and its working instructions, which an admin can edit.
  - **Controls:** admin switches for test conditions, and a reset.

---

## Optional props (designer's choice)

- A small version of the landing page's line-art flower beside the headline on the Start page.
- A tiny flower in the Case room that opens a little more at each stage.
- A minimal flower mark as the agent's avatar in the conversation.
- A faint line-art flower behind empty states ("No cases yet", "Nothing to approve").
- A softly pulsing flower mark while the agent is working.
