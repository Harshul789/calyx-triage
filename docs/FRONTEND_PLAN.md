# Calyx standalone frontend plan

Build a standalone Calyx demo from the supplied [HTML references](../frontend-inspo/) and [UI design brief](UI_DESIGN.md). The result should let a reviewer enter the demo, start an investigation, follow a case, and review an approval without running the platform backend.

## Agreed user flow

**Landing → Workspace picker → Sign in or Create account → Start → Full-page Workspace chat → Case Room**

- **Request a demo** and **Sign in** on the landing page open the workspace picker. **Explore workflow** scrolls to the landing page’s workflow section.
- The picker is a small dialog with **Demo Workspace** preselected and one **Continue** button. Continue opens the account screen. Sign in and Create account are alternate routes into the selected workspace.
- **Start** is where the user chooses the system to investigate. The demo has one system, **Collections Ops Console**. The user enters a report or chooses an example, then clicks **Start**.
- Clicking **Start** creates one demo case and opens the full-page Workspace chat with the report as the first message. **Open in Case Room** opens that same case with the conversation and case details intact. Recent cases can open the Case Room directly.
- **Approvals** and **Insights** are available from the app header. Approval cards link back to the specific case.

## Phase 1 — Standalone project and shared design

- Create a separate `calyx-frontend/` project with its own dev server and build output. Use browser-local demo fixtures and a shared state store for the current workspace, role, cases, approvals, reminders, simulated time, and usage.
- Carry over the editorial design language from the references. Use light surfaces, dark ink, a single violet accent, serif headlines, sans-serif body text, and pill-shaped primary actions. Use the same components across screens for controls, status labels, navigation, and empty states.
- Set up routes for the landing, account entry, Start, Workspace chat, Case Room, Approvals, and Insights. Workspace and Case Room routes identify the case by ID. The header shows the role switcher, simulated time, spend, and pending approval count.

**Done when** the standalone project runs and builds independently, routes support browser back and forward, and the app shell is usable on desktop and mobile.

## Phase 2 — Landing, animated bloom, and demo entry

- Build the landing page around the reference hero, workflow section, and demo entry. Sample customer names and figures are demo content.
- Draw the hero flower as layered inline SVG with fine black wireframe petals, a violet core, and a stem. Give each petal a pivot at the flower’s center. Use CSS keyframes to rotate the petals outward, with slight changes in scale and staggered timing. An elastic easing curve should create a small overshoot and settle while preserving the final silhouette from the reference.
- Play the bloom once on landing entry. Show the fully open pose for reduced-motion users and provide a graceful fully open fallback if the custom easing is unavailable. Check framing on narrow screens so the flower and headline fit together.
- Build the workspace picker and the mock sign-in and sign-up states in the same visual language. Make the selected workspace visible on the account screen and allow the user to go back and change it. Use sample profiles for entry and keep account inputs out of persistent state.

**Done when** both landing entry buttons reach Start through the agreed flow, keyboard users can open and dismiss the picker and continue, and the flower visibly blooms with a static reduced-motion state.

## Phase 3 — Start and full-page Workspace chat

- Build the connected-system card, report composer, example chips, and recent cases list. Chips fill the composer so the user can review the text before submitting.
- On submission, create a case ID, save the report, and navigate to the full-page Workspace. Use scripted demo replies and progress for the sample scenarios. Free-form reports use a generic clarification flow.
- Keep the conversation and case status in the shared demo store. Add a clear action to open the case details. Support revisiting a case after refresh and avoid creating duplicate cases from a repeated click.

**Done when** a sample or typed report creates one case, opens its chat, and preserves the original message and subsequent replies through navigation and refresh.

## Phase 4 — Case Room and Approvals

- Build the Case Room with conversation, action cards, and four detail tabs: **Overview**, **Evidence**, **Resolution**, and **Timeline**. Use the small flower as a stage indicator alongside a text label.
- Build **Waiting on me**, **All open**, and **Reminders** views. Each approval shows its case, proposed change, required role, and optional comment field before an approve or reject action.
- Drive the Case Room and Approvals from the same records. A decision updates the case status, timeline, and header count. The role switcher exposes the appropriate demo actions for each role.

**Done when** a reviewer can submit a report, switch to the appropriate role, decide the pending approval from either screen, and see the same outcome across the workspace.

## Phase 5 — Insights and demo controls

- Build **Quality**, **Spend**, **Learning**, and **Controls** from the reference layout. Label seeded evaluation figures and usage as demo data.
- Demonstrate the simulated clock, reminders, lesson review, and editable playbooks with local fixtures. Give the reset action a confirmation step and restore the initial demo data when confirmed.

**Done when** advancing the simulated clock can surface a reminder, sample activity updates the relevant views, and reset restores a repeatable starting state.

## Phase 6 — Walkthrough and final checks

- Walk through both account-entry routes, Start to chat, chat to Case Room, approval and rejection, Insights, and reset. Check direct case links, invalid case IDs, empty states, and refresh behavior.
- Check keyboard navigation, visible focus, dialog focus and dismissal, mobile layout, and normal and reduced-motion bloom behavior.
- Verify the browser issues no requests to the existing platform backend. Document how to run the standalone preview, which sample scenarios it contains, and how to reset it.

**Done when** the standalone build passes the walkthrough with local data and is ready for design review in a browser.
