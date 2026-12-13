import assert from "node:assert/strict";
import { test } from "node:test";
import { caseActivity } from "../src/agentActivity.js";

test("activity distinguishes provider summaries, tools, evidence sources, and recorded decisions", () => {
  const source = "products/collections-app/sources/business_rules.md";
  const activity = caseActivity([
    { id: 1, type: "agent_context", payload: { phase: "intake", sources: ["Active phase playbook"] } },
    { id: 2, type: "tool_call", payload: { tool: "query_db", arguments: { sql: "raw query omitted" } } },
    { id: 3, type: "tool_result", payload: { tool: "search_knowledge", result: { matches: [{ source }, { source }] } } },
    { id: 4, type: "item_added", payload: { id: 11 } },
    { id: 5, type: "thought_summary", payload: { text: "Check the reporting policy." } },
    { id: 6, type: "message", payload: { text: "The final answer belongs in chat." } },
  ], [{ id: 11, kind: "hypothesis", status: "supported", payload: { text: "UTC grouping." }, source }]);
  assert.deepEqual(activity.map(entry => entry.title), [
    "Gemini thought summary", "Hypothesis: supported", "Sources returned", "Checking sandbox data", "Preparing intake context",
  ]);
  assert.deepEqual(activity[2].sources, [source]);
  assert.equal(activity[3].detail, undefined);
  assert.equal(activity[0].detail, "Check the reporting policy.");
});
