import assert from "node:assert/strict";
import test from "node:test";
import { approvalProgress } from "../src/approvalProgress.js";

const approval = { id: "1", action: "merge_pr" };
const requested = { id: 1, type: "approval_requested", payload: { approval_id: 1 } };

test("a granted decision shows progress until the backend records deployment", () => {
  const timeline = [requested, { id: 2, type: "delivery_ready", payload: { pr_id: 1 } },
    { id: 3, type: "transition", payload: { to: "validation" } }];
  assert.equal(approvalProgress({ ...approval, status: "approved" }, [requested]).at(-1).title,
    "Merging and deploying the PR…");
  assert.deepEqual(approvalProgress({ ...approval, status: "executed" }, timeline).map(step => step.title),
    ["Approval requested", "Approval granted", "PR #1 merged and deployed", "Awaiting requester validation"]);
});

test("failed approval progress stops at reopening and excludes a later deployment", () => {
  const timeline = [requested, { id: 2, type: "deploy_failed", payload: { reason: "Sandbox unavailable" } },
    { id: 3, type: "case_reopened", payload: {} }, { id: 4, type: "delivery_ready", payload: { pr_id: 2 } }];
  assert.deepEqual(approvalProgress({ ...approval, status: "failed" }, timeline).at(-1),
    { id: "failed", title: "Approved action failed", detail: "Sandbox unavailable" });
});
