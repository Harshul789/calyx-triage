import { useEffect, useState } from "react";
import { caseActivity } from "./agentActivity.js";

export const firstRequester = "requester-1";
const roleNames = { requester: "Requester", product_owner: "Product Owner", engineer: "Engineer", admin: "Admin" };
const categories = { bug: "Bug", configuration: "Configuration", feature: "Feature", enhancement: "Enhancement",
  duplicate: "Duplicate", not_a_bug: "Explanation", unknown: "Unclassified" };
const eventNames = {
  case_created: "Case opened", case_reopened: "Case reopened", validation_passed: "Resolution verified",
  validation_failed: "Validation failed", delivery_ready: "Delivery ready", fix_failed: "Tests failed",
  approval_requested: "Approval requested", approval_approved: "Approval granted", approval_rejected: "Approval rejected",
  escalated: "Investigation escalated", thought_summary: "Gemini thought summary",
};
const profile = row => ({ ...row, role: roleNames[row.role], initials: row.name.split(/\s+/).slice(0, 2).map(part => part[0]).join("") });
const titleCase = text => (text || "").replaceAll("_", " ").replace(/^./, first => first.toUpperCase());
const timestamp = value => Date.parse(value);

export async function api(actor, path, { method = "GET", body, signal } = {}) {
  const headers = { "X-User": actor, ...(body === undefined ? {} : { "Content-Type": "application/json" }) };
  const response = await fetch("/api" + path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body), signal });
  const data = await response.json().catch(() => null);
  if (!response.ok || data === null) {
    const error = new Error(typeof data?.detail === "string" ? data.detail : `Triage OS returned HTTP ${response.status}.`);
    error.status = response.status;
    throw error;
  }
  return data;
}

function approvalView(row, people) {
  const args = JSON.parse(row.payload).args;
  const reviewer = people.find(person => person.role === roleNames[row.required_role]);
  const labels = { merge_pr: "Merge tested change", approve_prd: "Approve product requirements", propose_config_change: "Update configuration" };
  return {
    id: String(row.id), caseId: row.case_id, title: labels[row.kind] || titleCase(row.kind),
    kind: titleCase(row.kind), action: row.kind, role: reviewer?.id, reviewerName: roleNames[row.required_role],
    status: row.status, created: timestamp(row.created_at), decidedByName: people.find(person => person.id === row.decided_by)?.name,
    decidedBy: row.decided_by,
    comment: row.comment, why: `Requested action: ${row.kind.replaceAll("_", " ")}.`,
    changes: Object.entries(args).map(([key, value]) => `${titleCase(key)} · ${typeof value === "string" ? value : JSON.stringify(value)}`),
  };
}

export function useApprovalTimeline(actor, caseId) {
  const [snapshot, setSnapshot] = useState(null);
  useEffect(() => {
    if (!caseId) return;
    const controller = new AbortController();
    let timer;
    async function poll() {
      try {
        const events = await api(actor, `/cases/${caseId}/timeline`, { signal: controller.signal });
        if (!controller.signal.aborted) setSnapshot({ actor, caseId, events });
      } catch (error) {
        if (!controller.signal.aborted) setSnapshot({ actor, caseId, error: error.message });
      } finally {
        if (!controller.signal.aborted) timer = setTimeout(poll, 1800);
      }
    }
    poll();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [actor, caseId]);
  return snapshot?.actor === actor && snapshot.caseId === caseId ? snapshot : null;
}

function caseView(row, people, approvals, details) {
  const classification = JSON.parse(row.classification || "{}");
  const approval = approvals.find(entry => entry.caseId === row.id);
  const lastRun = details?.timeline.findLast(event => event.type === "run_finished");
  const escalation = details?.timeline.findLast(event => event.type === "escalated");
  const lastRequesterMessage = details?.timeline.findLast(event => event.type === "message" && event.payload.role === "user");
  const phase = row.phase === "validation" ? "validate" : row.phase;
  const idle = lastRun?.payload.status === "done" && lastRun.payload.reason === "turn complete" &&
    lastRun.id > (lastRequesterMessage?.id || 0);
  const waiting = row.waiting_on === "user" || (row.status === "active" && idle && phase !== "validate") ? "requester" :
    row.status === "active" && phase !== "validate" && lastRun?.payload.status !== "failed" ? "agent" : null;
  const waitingText = row.waiting_on === "user" ? "Waiting on requester" :
    row.waiting_on === "approval" ? `Waiting on ${approval?.reviewerName || "approval"}` :
    row.waiting_on === "timer" ? "Waiting for a follow-up" :
    row.waiting_on === "conflict" ? "Waiting for conflict resolution" :
    phase === "validate" ? "Ready for validation" : row.status === "closed" ? "Closed" :
    row.status === "escalated" ? "Escalated" : lastRun?.payload.status === "failed" ? "Run failed" :
    idle ? "Ready for a message" : "Calyx is working";
  return {
    id: row.id, title: row.title, owner: row.requester_id, ownerProfile: people.find(person => person.id === row.requester_id),
    updated: timestamp(row.updated_at), spend: (row.cost_nanos || 0) / 1e6,
    type: categories[classification.type] || "Unclassified", reason: classification.reasoning || row.problem,
    stage: titleCase(row.phase), phase, waiting, waitingText, approvalId: approval?.id,
    escalationReason: row.status === "escalated"
      ? escalation?.payload.reason || lastRun?.payload.reason || "The case was escalated for review." : null,
    failed: lastRun?.payload.status === "failed" && row.status === "active" ? lastRun.payload.reason : "",
    activity: caseActivity(details?.timeline || [], details?.items),
    messages: (details?.messages || []).map(message => ({ ...message, role: message.role === "agent" ? "agent" : "requester",
      profile: people.find(person => person.id === message.author_id) })),
    facts: (details?.items || []).filter(item => item.kind === "fact").map(item => ({ text: item.payload.text, source: item.source })),
    hypothesis: details?.items.findLast(item => item.kind === "hypothesis" && item.status === "supported")?.payload.text,
    resolution: row.status === "closed" ? details?.timeline.findLast(event => event.type === "validation_passed")?.payload.comment || "Validation confirmed." : "",
    events: (details?.timeline || []).map(event => ({
      title: eventNames[event.type] || titleCase(event.type), time: timestamp(event.created_at), kind: "progress",
      detail: event.payload.reason || event.payload.comment || event.payload.text || "",
    })),
  };
}

async function loadWorkspace(actor, caseId, screen, people, signal) {
  const get = path => api(actor, path, { signal });
  const [rows, approvals, clock, notices, metrics] = await Promise.all([
    get("/cases"), get("/approvals"), get("/clock"), get("/notifications"), get("/insights"),
  ]);
  const reviews = approvals.map(row => approvalView(row, people));
  const result = {
    people, approvals: reviews, clock: timestamp(clock.time), metrics, cases: rows.map(row => caseView(row, people, reviews)),
    reminders: notices.filter(row => /waiting for your decision|still blocked/.test(row.message)).map(row => ({
      approvalId: row.id, caseId: row.case_id, role: actor, text: row.message, time: timestamp(row.created_at),
    })),
    lessons: [],
  };
  if (screen === "/insights") {
    const [lessons, evaluations] = await Promise.all([
      get("/lessons"), people.find(person => person.id === actor)?.role === "Requester"
        ? null : get("/evaluations"),
    ]);
    result.lessons = lessons.map(row => ({ ...row, status: row.status === "candidate" ? "pending" : row.status,
      title: row.text, source: row.case_id }));
    result.evaluations = evaluations;
  }
  if (caseId) {
    const root = "/cases/" + caseId;
    try {
      const [row, messages, items, timeline] = await Promise.all([
        get(root), get(root + "/messages"), get(root + "/items"), get(root + "/timeline"),
      ]);
      const selected = caseView(row, people, reviews, { messages, items, timeline });
      result.cases = [selected, ...result.cases.filter(record => record.id !== selected.id)];
    } catch (error) {
      if (error.status !== 403 && error.status !== 404) throw error;
      result.cases = result.cases.filter(record => record.id !== caseId);
    }
  }
  return result;
}

export function useConnectedWorkspace(actor, caseId, screen) {
  const [directory, setDirectory] = useState({ people: [], error: "" });
  const [snapshot, setSnapshot] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    api(firstRequester, "/users", { signal: controller.signal })
      .then(rows => setDirectory({ people: rows.map(profile), error: "" }))
      .catch(error => { if (!controller.signal.aborted) setDirectory({ people: [], error: error.message }); });
    return () => controller.abort();
  }, []);
  const scope = actor + ":" + caseId + ":" + screen;
  useEffect(() => {
    if (!actor || !directory.people.length || ["/", "/account", "/workspaces/new"].includes(screen)) return;
    const controller = new AbortController();
    let timer;
    async function poll() {
      try {
        const state = await loadWorkspace(actor, caseId, screen, directory.people, controller.signal);
        if (!controller.signal.aborted) {
          setSnapshot({ scope, state });
          setError("");
        }
      } catch (error) {
        if (!controller.signal.aborted) setError(error.message);
      } finally {
        if (!controller.signal.aborted) timer = setTimeout(poll, 1800);
      }
    }
    poll();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [actor, caseId, screen, scope, directory.people]);
  return { ...directory, state: snapshot?.scope === scope ? snapshot.state : null, requestError: error };
}

export async function sendAction(action) {
  const { type, actor, caseId, text, comment, approved, accepted, approvalId, id } = action;
  const post = (path, body) => api(actor, path, { method: "POST", body });
  const root = "/cases/" + caseId;
  switch (type) {
    case "start":
      return post("/cases", { title: text.trim().replace(/\s+/g, " ").slice(0, 140), text: text.trim() });
    case "reply":
      return post(root + "/messages", { text });
    case "decide":
      return post("/approvals/" + approvalId, { approved, comment });
    case "validate":
      return post(root + "/validate", { approved: accepted, comment: "" });
    case "classify":
      return post(root + "/override", { category: Object.keys(categories).find(key => categories[key] === action.value), reason: action.reason });
    case "retry":
      return post(root + "/run?retry=true");
    case "advance":
      return post("/clock", { hours: 24 });
    case "lesson":
      return post("/lessons/" + id, { approved });
    default:
      throw new Error("This workspace action is unavailable.");
  }
}
