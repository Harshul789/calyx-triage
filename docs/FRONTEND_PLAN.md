# Calyx standalone frontend plan

This records the original frontend milestones. The current Calyx application uses the Triage OS API by default, including the Vite preview. See [local setup](SETUP.md) for the current run instructions.

Build a standalone Calyx demo from the supplied [HTML references](../frontend-inspo/) and [UI design brief](UI_DESIGN.md). The result should let a reviewer enter the demo, start an investigation, follow a case, and review an approval without running the platform backend.

## Agreed user flow

**Landing → Workspace picker → Choose a demo member → Start → Full-page Workspace chat → Case Room**

- **Sign in** in the landing navbar and **Request a demo** in the hero both open the workspace picker.
- The picker shows **Demo Workspace**, its preview address, and the member count. **Choose demo user** opens the demo member list. **Add your own workspace** opens an in-development preview for entering a workspace name and local app URL.
- The demo member list shows each member’s name and role. **Enter demo workspace** opens Start with the selected identity. For production, workspace admins invite members and assign roles through workspace settings. Each membership links one user and one workspace with that user’s role.
- The demo is preconfigured for **Collections Ops Console**. The user enters a report or chooses an example, then clicks **Start**. The Recent chats list opens saved conversations directly.
- Clicking **Start** creates one demo case and opens the full-page Workspace chat with the report as the first message. **Open in Case Room** opens that same case with the conversation and case details intact.
- **Approvals** and **Insights** are available from the app header. Approval cards link back to the specific case.

## Phase 1 — Standalone project and shared design

- Create a separate `calyx-frontend/` project with its own dev server and build output. Use browser-local demo fixtures and a shared state store for the current workspace, role, cases, approvals, reminders, simulated time, and usage.
- Carry over the editorial design language from the references. Use light surfaces, dark ink, a single violet accent, Crimson Pro across all screens, and pill-shaped primary actions. Use the same components across screens for controls, status labels, navigation, and empty states.
- Set up routes for the landing, account entry, Start, Workspace chat, Case Room, Approvals, and Insights. Workspace and Case Room routes identify the case by ID. The workspace header centers Cases, Approvals, and Insights and includes the demo account switcher and pending approval count. The simulated clock and spend are available in Insights.

**Done when** the standalone project runs and builds independently, routes support browser back and forward, and the app shell is usable on desktop and mobile.

## Phase 2 — Landing and demo entry

- Use a floating, translucent navbar that stays at the top during scroll. Show the Calyx brand and **Sign in**.
- Keep **Request a demo** as the hero’s single action. Use a tinted divider between the hero and workflow sections in place of the illustrative customer strip. Label the hero figures as demo metrics.
- Keep the current Three.js bloom and its local still for browsers without WebGL. Check framing on narrow screens so the flower and headline fit together.
- Build the workspace picker, demo sign-in with member selection, and custom workspace setup preview in the same visual language.

**Done when** both landing entry buttons reach Start through the agreed flow, keyboard users can open and dismiss the picker and continue, and the flower loads locally.

## Phase 3 — Start and full-page Workspace chat

- Build the report composer, example chips, and Recent chats list. Chips fill the composer so the user can review the text before submitting.
- On submission, create a case ID, save the report, and navigate to the full-page Workspace. Use scripted demo replies and progress for the sample scenarios. Free-form reports use a generic clarification flow.
- Keep the conversation and case status in the shared demo store. Add a clear action to open the case details. Support revisiting a case after refresh and avoid creating duplicate cases from a repeated click.

**Done when** a sample or typed report creates one case, opens its chat, and preserves the original message and subsequent replies through navigation and refresh.

## Phase 4 — Case Room and Approvals

- Build the Case Room with conversation, action cards, and four detail tabs: **Overview**, **Evidence**, **Resolution**, and **Timeline**. Show the current stage as a text badge.
- Build **Waiting on me**, **All open**, and **Reminders** views. Each approval shows its case, proposed change, required role, and optional comment field before an approve or reject action.
- Drive the Case Room and Approvals from the same records. A decision updates the case status, timeline, and header count. The role switcher exposes the appropriate demo actions for each role.

**Done when** a reviewer can submit a report, switch to the appropriate role, decide the pending approval from either screen, and see the same outcome across the workspace.

## Phase 5 — Insights and demo controls

- Build **Quality**, **Spend**, **Learning**, and **Controls** from the reference layout. Label seeded evaluation figures and usage as demo data.
- Demonstrate the simulated clock, reminders, lesson review, and editable playbooks with local fixtures. Give the reset action a confirmation step and restore the initial demo data when confirmed.

**Done when** advancing the simulated clock can surface a reminder, sample activity updates the relevant views, and reset restores a repeatable starting state.

## Phase 6 — Walkthrough and final checks

- Walk through the workspace setup preview, demo member selection, Start to chat, chat to Case Room, approval and rejection, Insights, and reset. Check direct case links, invalid case IDs, empty states, and refresh behavior.
- Check keyboard navigation, visible focus, dialog focus and dismissal, the sticky navbar, mobile layout, and local loading of the flower.
- Verify the browser issues no requests to the existing platform backend. Document how to run the standalone preview, which sample scenarios it contains, and how to reset it.

**Done when** the standalone build passes the walkthrough with local data and is ready for design review in a browser.
