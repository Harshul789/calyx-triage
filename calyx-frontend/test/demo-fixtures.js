// Archived fixtures for reducer regression tests. The application uses the backend API.
export const WORKSPACE = "Demo Workspace";
export const SYSTEM = "Collections Ops Console";

export const PEOPLE = [
  { id: "requester", name: "Maya Lin", role: "Requester", initials: "ML" },
  { id: "product", name: "David Chen", role: "Product Owner", initials: "DC" },
  { id: "engineer", name: "Priya Nair", role: "Engineer", initials: "PN" },
  { id: "admin", name: "Alex Rivera", role: "Admin", initials: "AR" },
];

export const EXAMPLES = [
  { id: "dashboard", label: "Collection dashboard showing incorrect numbers", text: "The collection dashboard is showing incorrect numbers for 30-day past due loans." },
  { id: "payoff", label: "Stale per-diem on payoff PDF", text: "The payoff quote PDF is displaying yesterday’s per-diem interest." },
  { id: "ach", label: "Split co-borrower ACH payments", text: "Can we let co-borrowers split their monthly ACH payments?" },
];

const profiles = {
  dashboard: {
    type: "Bug", role: "engineer", kind: "Code change",
    question: "Which reporting date and branch show the mismatch, and what total do you see in the ledger?",
    reason: "The reported dashboard total differs from the payments ledger for the same reporting period.",
    fact: "The demo ledger and dashboard use different reporting-day cutoffs for early-morning payments.",
    source: "Payments ledger and dashboard calculation",
    hypothesis: "Use the business timezone before grouping payments by report date.",
    proposal: "Apply the business timezone before grouping daily payments and add a boundary regression check.",
    changes: ["Use Asia/Kolkata for the reporting-day boundary.", "Cover the early-morning payment boundary in the regression check.", "Reconcile the proposed result against the same ledger date."],
  },
  payoff: {
    type: "Bug", role: "engineer", kind: "Code change",
    question: "What quote date did you choose, and does a newly generated PDF show the same value?",
    reason: "A newly issued payoff quote may be reusing the previous day’s calculation.",
    fact: "The demo calculation uses the selected date, while the preview displays the prior daily value.",
    source: "Payoff quote fixture and PDF preview",
    hypothesis: "The quote preview is reading a cached daily value.",
    proposal: "Refresh the per-diem preview for the selected quote date.",
    changes: ["Tie the preview to the current quote date.", "Compare regenerated quotes for adjacent dates."],
  },
  ach: {
    type: "Feature", role: "product", kind: "Product spec",
    question: "Who should choose the split, and what should happen if only one co-borrower pays on time?",
    reason: "The request adds a payment option to the current borrower workflow.",
    fact: "The demo ACH workflow records one monthly payment instruction per loan.",
    source: "ACH workflow fixture",
    hypothesis: "A split instruction needs explicit consent and clear handling of partial payments.",
    proposal: "Review a product spec for co-borrower split ACH.",
    changes: ["Let both borrowers confirm each scheduled share.", "Show the total amount due and track partial payment state.", "Define acceptable completion rates and missed-share handling."],
  },
  settings: {
    type: "Configuration", role: "admin", kind: "Setting change",
    question: "Which reminder failed, and when did you first notice it?",
    reason: "The demo provider rejected the template identifier currently in use.",
    fact: "The configured template is payment_reminder_v2, which the demo provider does not accept.",
    source: "Reminder logs and approved template fixture",
    hypothesis: "Selecting the current provider template should restore the demo reminder.",
    proposal: "Change the reminder template from payment_reminder_v2 to payment_reminder_v3.",
    changes: ["Select the approved template in Demo Workspace.", "Run a simulated delivery check before requester confirmation."],
  },
  general: {
    type: "Needs review", role: null, kind: null,
    question: "What did you expect to happen, what happened instead, and can you share an example or date?",
    reason: "Calyx needs a concrete example before deciding whether this is a bug or a feature request.",
    fact: null, source: null, hypothesis: null,
    proposal: null, changes: [],
  },
};

export const BASE_TIME = Date.parse("2026-12-10T09:00:00+05:30");
const DAY = 86_400_000;
const STORAGE = "calyx-demo-v1";
const SESSION = "calyx-demo-session-v1";

export const person = id => PEOPLE.find(entry => entry.id === id);
export const money = millis => new Intl.NumberFormat("en-US", {
  style: "currency", currency: "USD",
}).format(millis / 1000);
export const demoTime = timestamp => new Intl.DateTimeFormat("en-IN", {
  timeZone: "Asia/Kolkata", day: "2-digit", month: "short", year: "numeric",
}).format(timestamp);
export const canSeeCase = (record, actor) => Boolean(record && actor && (actor !== "requester" || record.owner === actor));
export const canDecide = (approval, actor) => Boolean(approval && approval.status === "pending" &&
  (actor === approval.role || (approval.connected && actor === "admin")));

export function hasCaseFile(record) {
  return record.phase === "closed" || (
    !["intake", "new", "clarify"].includes(record.phase) &&
    ["Bug", "Feature", "Enhancement", "Configuration"].includes(record.type)
  );
}

export function waitingLabel(record) {
  if (record.waitingText) return record.waitingText;
  if (record.waiting === "agent") return "Calyx is working";
  return record.waiting ? "Waiting on " + person(record.waiting === "requester" ? record.owner : record.waiting).role : "No action required";
}

function msg(role, text) { return { role, text }; }
function event(title, detail, time = BASE_TIME, kind = "progress") { return { title, detail, time, kind }; }
function scenarioFor(text) {
  if (/dashboard|delinquen|rollup|collection.*number/i.test(text)) return "dashboard";
  if (/payoff|per.diem|quote pdf/i.test(text)) return "payoff";
  if (/ach|co.borrower|split.*payment/i.test(text)) return "ach";
  if (/whatsapp|reminder.*template|template.*reject/i.test(text)) return "settings";
  return "general";
}
function makeCase(id, text, scenario, owner, time) {
  return {
    id, title: text.replace(/\s+/g, " ").slice(0, 120), text, scenario, owner,
    type: profiles[scenario].type, stage: "Intake", phase: "new", waiting: "agent",
    opened: time, updated: time, messages: [msg("requester", text)], facts: [],
    hypothesis: "", reason: profiles[scenario].reason, approvalId: null,
    resolution: "", due: null, spend: 0,
    events: [event("Case opened", "Report submitted for " + SYSTEM + ".", time)],
  };
}
function approvalFor(record, time, id) {
  const profile = profiles[record.scenario];
  return {
    id, caseId: record.id, kind: profile.kind, title: profile.proposal,
    role: profile.role, changes: profile.changes, why: profile.reason,
    created: time, status: "pending", comment: "", decidedBy: null,
  };
}
function proposed(record, approval, time) {
  const profile = profiles[record.scenario];
  return {
    ...record, stage: record.scenario === "ach" ? "Spec drafted" : "Resolution proposed",
    phase: "approval", waiting: approval.role, approvalId: approval.id, due: null,
    updated: time, hypothesis: profile.hypothesis, resolution: profile.proposal,
    facts: [{ text: profile.fact, source: profile.source }],
    messages: [...record.messages, msg("agent", profile.fact + " " + profile.proposal + " I’ve queued this for review.")],
    events: [...record.events, event("Evidence recorded", profile.source, time, "evidence"),
      event("Approval requested", approval.kind + " · " + person(approval.role).role, time, "approval")],
  };
}

export function seed() {
  const dashboard = makeCase("CLX-504", EXAMPLES[0].text, "dashboard", "requester", BASE_TIME - 14 * 60_000);
  const ach = makeCase("CLX-498", EXAMPLES[2].text, "ach", "requester", BASE_TIME - DAY);
  const cfg = makeCase("CLX-492", "Customers aren’t receiving their WhatsApp reminders.", "settings", "requester", BASE_TIME - 2 * DAY);
  const payoff = makeCase("CLX-501", EXAMPLES[1].text, "payoff", "requester", BASE_TIME - 2 * 3_600_000);
  const approvals = [dashboard, ach, cfg].map((record, index) => approvalFor(record, record.opened, "AP-" + (index + 1)));
  return {
    version: 1, clock: BASE_TIME, nextCase: 505, nextApproval: 4,
    cases: [
      ...[dashboard, ach, cfg].map((record, index) => proposed(record, approvals[index], record.opened)),
      { ...payoff, waiting: null, stage: "Closed", phase: "closed", spend: 46,
        resolution: "The quoted date now drives the displayed daily value. The requester confirmed the corrected quote.",
        facts: [{ text: profiles.payoff.fact, source: profiles.payoff.source }],
        messages: [...payoff.messages, msg("agent", "The demo quote now displays the selected date’s calculation."), msg("requester", "The corrected quote looks right.")],
        events: [...payoff.events, event("Requester confirmed", "The corrected quote looks right.", payoff.opened)] },
    ],
    approvals, reminders: [],
    lessons: [
      { id: "LS-1", title: "Check reporting windows before comparing totals", source: "CLX-504", text: "Use the selected branch, business timezone, and posting date on both sides of a reconciliation.", status: "pending" },
      { id: "LS-2", title: "Record the selected quote date", source: "CLX-501", text: "Compare the recalculated value with the date printed on the generated quote.", status: "pending" },
    ],
    instructions: "Confirm the expected outcome before proposing a fix.\nRecord the source for each fact.\nAsk the appropriate reviewer before applying a change.",
    faults: { slow: false, test: false, deploy: false },
  };
}

function addCost(record, millis, time) {
  return { ...record, spend: record.spend + millis, events: [...record.events,
    event("Demo model call", money(millis) + " estimated usage", time, "usage")] };
}
function replaceCase(state, record) {
  return { ...state, cases: state.cases.map(item => item.id === record.id ? record : item) };
}

export function demoReducer(state, action) {
  const time = state.clock;
  const actor = action.actor;
  const record = state.cases.find(item => item.id === action.caseId);
  switch (action.type) {
    case "start": {
      if (!person(actor) || !action.text.trim() || state.cases.some(item => item.id === action.id)) return state;
      const fresh = makeCase(action.id, action.text.trim(), scenarioFor(action.text), actor, time);
      fresh.due = action.now + (state.faults.slow ? 2900 : 850);
      return { ...state, cases: [fresh, ...state.cases], nextCase: state.nextCase + 1 };
    }
    case "tick": {
      const due = state.cases.filter(item => item.due !== null && item.due <= action.now);
      return due.reduce((draft, item) => finishAgent(draft, item), state);
    }
    case "reply": {
      if (!canSeeCase(record, actor) || actor !== record.owner || record.waiting !== "requester" ||
          !["clarify", "review", "retry"].includes(record.phase) || !action.text.trim()) return state;
      return replaceCase(state, {
        ...record, stage: "Investigating", phase: "investigate", waiting: "agent",
        due: action.now + (state.faults.slow ? 3200 : 1300), updated: time,
        messages: [...record.messages, msg("requester", action.text.trim())],
        events: [...record.events, event("Requester replied", action.text.trim(), time)],
      });
    }
    case "decide": {
      const approval = state.approvals.find(item => item.id === action.approvalId);
      if (!canDecide(approval, actor)) return state;
      const subject = state.cases.find(item => item.id === approval.caseId);
      if (!subject || subject.waiting !== actor || subject.approvalId !== approval.id) return state;
      const failed = action.approved && subject.type === "Bug" && state.faults.deploy;
      const status = failed ? "failed" : action.approved ? "approved" : "rejected";
      const detail = failed ? "The simulated deployment failed its health check and was rolled back."
        : action.approved ? "The simulated change is ready for requester validation."
        : "The reviewer declined this proposal. The requester can add details to reopen investigation.";
      const next = replaceCase(state, {
        ...subject, stage: failed ? "Rolled back" : action.approved ? "Validation" : "Needs revision",
        phase: action.approved && !failed ? "validate" : "retry", waiting: "requester", updated: time,
        resolution: detail, messages: [...subject.messages, msg("agent", detail)],
        events: [...subject.events, event(failed ? "Deployment rolled back" : action.approved ? "Approval granted" : "Approval rejected",
          person(actor).name + (action.comment.trim() ? " · " + action.comment.trim() : ""), time, "approval")],
      });
      return { ...next, faults: failed ? { ...next.faults, deploy: false } : next.faults,
        approvals: next.approvals.map(item => item.id === approval.id
          ? { ...item, status, decidedBy: actor, comment: action.comment.trim() } : item) };
    }
    case "validate": {
      if (!canSeeCase(record, actor) || (actor !== record.owner && actor !== "admin") || record.phase !== "validate") return state;
      const detail = action.accepted ? "The requester confirmed the outcome." : "The requester reported that the issue persists.";
      return replaceCase(state, {
        ...record, stage: action.accepted ? "Closed" : "Reopened", phase: action.accepted ? "closed" : "retry",
        waiting: action.accepted ? null : "requester", updated: time,
        events: [...record.events, event(action.accepted ? "Resolution verified" : "Case reopened", detail, time)],
        messages: [...record.messages, msg("agent", detail)],
      });
    }
    case "classify": {
      if (!record || !["product", "admin"].includes(actor) || !["Bug", "Feature", "Configuration", "Explanation"].includes(action.value)) return state;
      return replaceCase(state, { ...record, type: action.value, updated: time,
        reason: "Classification updated by " + person(actor).name + ".",
        events: [...record.events, event("Classification corrected", action.value + " · " + person(actor).name, time)] });
    }
    case "advance": {
      if (actor !== "admin") return state;
      const clock = time + DAY;
      const existing = new Set(state.reminders.map(item => item.approvalId));
      const reminders = state.approvals.filter(item => item.status === "pending" && item.created + DAY <= clock && !existing.has(item.id))
        .map(item => ({ approvalId: item.id, caseId: item.caseId, role: item.role, text: item.title, time: clock }));
      return { ...state, clock, reminders: [...state.reminders, ...reminders] };
    }
    case "lesson":
      return actor === "admin"
        ? { ...state, lessons: state.lessons.map(item => item.id === action.id && item.status === "pending"
          ? { ...item, status: action.approved ? "approved" : "dismissed" } : item) } : state;
    case "instructions":
      return actor === "admin" && action.text.trim() ? { ...state, instructions: action.text.trim() } : state;
    case "fault":
      return actor === "admin" && Object.hasOwn(state.faults, action.key)
        ? { ...state, faults: { ...state.faults, [action.key]: action.value } } : state;
    case "reset":
      return actor === "admin" ? seed() : state;
    default:
      return state;
  }
}

function finishAgent(state, record) {
  const time = state.clock;
  const profile = profiles[record.scenario];
  let next = addCost(record, record.phase === "new" ? 9 : 22, time);
  if (record.phase === "new") {
    return replaceCase(state, {
      ...next, due: null, phase: "clarify", stage: "Clarifying", waiting: "requester",
      messages: [...next.messages, msg("agent", profile.question)],
      events: [...next.events, event("Clarification requested", profile.question, time)],
    });
  }
  if (!profile.role) {
    const response = "I’ve recorded your description and example. The requested outcome and supporting evidence are in the case record for further review.";
    return replaceCase(state, {
      ...next, due: null, phase: "review", stage: "Needs review", waiting: "requester", updated: time,
      messages: [...next.messages, msg("agent", response)],
      facts: [{ text: next.messages.filter(entry => entry.role === "requester").slice(-1)[0].text, source: "Requester reply" }],
      events: [...next.events, event("Report and evidence saved", "Needs review before proposing a change.", time)],
    });
  }
  if (state.faults.test && profile.type === "Bug") {
    return { ...replaceCase(state, {
      ...next, due: null, phase: "retry", stage: "Tests failed", waiting: "requester", updated: time,
      messages: [...next.messages, msg("agent", "A simulated regression test failed. Reply to request another test run.")],
      events: [...next.events, event("Regression check failed", "No approval was opened for the failing attempt.", time)],
    }), faults: { ...state.faults, test: false } };
  }
  const approval = approvalFor(record, time, "AP-" + state.nextApproval);
  next = proposed(next, approval, time);
  return { ...replaceCase(state, next), approvals: [approval, ...state.approvals], nextApproval: state.nextApproval + 1 };
}

export function loadDemo() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE) || "null");
    return saved?.version === 1 && Array.isArray(saved.cases) ? saved : seed();
  } catch { return seed(); }
}
export function saveDemo(state) {
  try { localStorage.setItem(STORAGE, JSON.stringify(state)); } catch { /* The tab still works in memory. */ }
}
export function loadActor() {
  try {
    const id = sessionStorage.getItem(SESSION);
    return person(id) ? id : null;
  } catch { return null; }
}
export function saveActor(id) {
  try { if (id) sessionStorage.setItem(SESSION, id); else sessionStorage.removeItem(SESSION); } catch { /* Keep tab state. */ }
}
