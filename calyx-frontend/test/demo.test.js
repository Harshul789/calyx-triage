import assert from "node:assert/strict";
import test from "node:test";
import { BASE_TIME, EXAMPLES, canSeeCase, demoReducer, seed } from "./demo-fixtures.js";

function investigate(state, example = 0) {
  const id = "CLX-" + state.nextCase;
  const first = { type: "start", actor: "requester", id, text: EXAMPLES[example].text, now: 1000 };
  state = demoReducer(state, first);
  assert.equal(demoReducer(state, first), state);
  state = demoReducer(state, { type: "tick", now: 5000 });
  assert.equal(state.cases.find(item => item.id === id).messages.length, 2);
  state = demoReducer(state, { type: "reply", actor: "requester", caseId: id, text: "The date and expected value are confirmed.", now: 6000 });
  return { id, state: demoReducer(state, { type: "tick", now: 10000 }) };
}

test("role-gated approval, conversation, and validation use the same case", () => {
  const { id, state } = investigate(seed());
  const record = state.cases.find(item => item.id === id);
  const approval = state.approvals.find(item => item.id === record.approvalId);
  assert.equal(approval.caseId, id);
  assert.equal(record.waiting, "engineer");
  assert.equal(record.messages[0].text, EXAMPLES[0].text);
  const decision = { type: "decide", approvalId: approval.id, approved: true, comment: "Review complete" };
  assert.equal(demoReducer(state, { ...decision, actor: "requester" }), state);
  const approved = demoReducer(state, { ...decision, actor: "engineer" });
  assert.equal(approved.cases.find(item => item.id === id).phase, "validate");
  const closed = demoReducer(approved, { type: "validate", actor: "requester", caseId: id, accepted: true });
  assert.equal(closed.cases.find(item => item.id === id).phase, "closed");
  assert.equal(closed.approvals.find(item => item.id === approval.id).comment, "Review complete");
});

test("rejecting a proposal preserves the case and reviewer comment", () => {
  const { state, id } = investigate(seed(), 2);
  const caseBefore = state.cases.find(item => item.id === id);
  const rejected = demoReducer(state, { type: "decide", approvalId: caseBefore.approvalId, approved: false, actor: "product", comment: "Clarify consent" });
  const record = rejected.cases.find(item => item.id === id);
  assert.equal(record.phase, "retry");
  assert.match(record.events.at(-1).detail, /Clarify consent/);
});

test("clock reminders deduplicate, failures block approvals, and Admin reset restores fixtures", () => {
  let state = seed();
  assert.equal(demoReducer(state, { type: "advance", actor: "requester" }), state);
  state = demoReducer(state, { type: "advance", actor: "admin" });
  assert.ok(state.clock > BASE_TIME);
  const reminderCount = state.reminders.length;
  assert.equal(demoReducer(state, { type: "advance", actor: "admin" }).reminders.length, reminderCount);
  state = demoReducer(state, { type: "fault", actor: "admin", key: "test", value: true });
  const failed = investigate(state);
  assert.equal(failed.state.cases.find(item => item.id === failed.id).stage, "Tests failed");
  assert.ok(!failed.state.approvals.some(item => item.caseId === failed.id));
  assert.deepEqual(demoReducer(failed.state, { type: "reset", actor: "admin" }), seed());
});

test("requesters see their own records, and a failed deployment returns to investigation", () => {
  const state = seed();
  const own = state.cases[0];
  assert.equal(canSeeCase(own, "requester"), true);
  assert.equal(canSeeCase({ ...own, owner: "engineer" }, "requester"), false);
  const injected = demoReducer(state, { type: "fault", actor: "admin", key: "deploy", value: true });
  const rolledBack = demoReducer(injected, { type: "decide", actor: "engineer", approved: true, approvalId: own.approvalId, comment: "" });
  assert.equal(rolledBack.cases.find(record => record.id === own.id).stage, "Rolled back");
  assert.equal(rolledBack.faults.deploy, false);
});
