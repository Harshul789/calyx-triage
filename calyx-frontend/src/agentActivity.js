const toolNames = {
  search_knowledge: "Searching workspace knowledge",
  find_similar_cases: "Looking for similar cases",
  read_file: "Reading sandbox source",
  read_config: "Reading sandbox settings",
  search_code: "Searching sandbox code",
  search_logs: "Checking sandbox logs",
  query_db: "Checking sandbox data",
  call_app: "Checking the sandbox API",
  git_history: "Checking revision history",
  record_fact: "Recording evidence",
  support_hypothesis: "Recording a supported hypothesis",
  refute_hypothesis: "Recording a refuted hypothesis",
  start_fix_attempt: "Preparing a candidate change",
  edit_file: "Editing the candidate",
  run_tests: "Running sandbox tests",
  open_pr: "Preparing a pull request",
  check_reproduction: "Verifying the reported behavior",
};

function phaseName(phase) {
  return (phase || "").replaceAll("_", " ");
}

export function caseActivity(timeline, items = []) {
  const hypotheses = new Map(items.filter(item => item.kind === "hypothesis").map(item => [item.id, item]));
  return timeline.flatMap(({ id, type, payload }) => {
    let entry;
    if (type === "agent_context") {
      entry = { title: "Preparing " + phaseName(payload.phase) + " context", sources: payload.sources };
    } else if (type === "tool_call" && Object.hasOwn(toolNames, payload.tool)) {
      const path = payload.arguments?.path;
      const detail = path && /^(?:app\/|tests\/|seed\/|\/api\/)[a-z0-9_./-]{1,150}$/i.test(path) ? path : undefined;
      entry = { title: toolNames[payload.tool], detail };
    } else if (type === "tool_result" && payload.tool === "search_knowledge") {
      const sources = [...new Set((payload.result?.matches || []).map(match => match.source).filter(Boolean))];
      if (sources.length) entry = { title: "Sources returned", sources };
    } else if (type === "classified" || type === "reclassified") {
      entry = { title: "Classification: " + phaseName(payload.type), detail: payload.reasoning };
    } else if (type === "item_added" && hypotheses.has(payload.id)) {
      const hypothesis = hypotheses.get(payload.id);
      entry = { title: "Hypothesis: " + phaseName(hypothesis.status), detail: hypothesis.payload.text,
        sources: hypothesis.source ? [hypothesis.source] : [] };
    } else if (type === "transition") {
      entry = { title: "Moved to " + phaseName(payload.to), detail: payload.reason };
    } else if (type === "thought_summary" && payload.text) {
      entry = { title: "Gemini thought summary", detail: payload.text };
    }
    return entry ? [{ id, ...entry }] : [];
  }).slice(-20).reverse();
}
