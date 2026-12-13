const transitions = {
  delivery_tracking: "Tracking delivery",
  validation: "Awaiting requester validation",
  closed: "Case closed",
};

export function approvalProgress(approval, timeline) {
  const requestIndex = timeline.findIndex(event => event.type === "approval_requested" &&
    String(event.payload.approval_id) === approval.id);
  const progress = [{ id: "requested", title: "Approval requested" }];
  if (approval.status === "pending") return progress;
  if (approval.status === "rejected") return [...progress, { id: "rejected", title: "Approval rejected" }];
  progress.push({ id: "approved", title: "Approval granted" });
  if (approval.status === "approved") {
    return [...progress, { id: "processing", title: approval.action === "merge_pr" ? "Merging and deploying the PR…" : "Applying the approved action…" }];
  }

  const events = [];
  if (requestIndex >= 0) {
    for (const event of timeline.slice(requestIndex + 1)) {
      if (event.type === "case_reopened" || event.type === "approval_requested") break;
      events.push(event);
    }
  }
  const delivery = events.find(event => event.type === "delivery_ready" && event.payload.pr_id);
  if (delivery && approval.action === "merge_pr") {
    progress.push({ id: delivery.id, title: `PR #${delivery.payload.pr_id} merged and deployed` });
  } else if (approval.status === "executed") {
    progress.push({ id: "executed", title: "Approved action completed" });
  }
  if (approval.status === "failed") {
    const failure = events.findLast(event => event.type === "deploy_failed" ||
      (event.type === "run_finished" && event.payload.status === "failed"));
    progress.push({ id: "failed", title: "Approved action failed", detail: failure?.payload.reason });
  }
  for (const { id, type, payload } of events) {
    if (type === "transition" && transitions[payload.to]) progress.push({ id, title: transitions[payload.to] });
    if (type === "validation_passed") progress.push({ id, title: "Requester verified the change" });
    if (type === "validation_failed") progress.push({ id, title: "Requester reported a validation problem", detail: payload.comment });
  }
  return progress;
}
