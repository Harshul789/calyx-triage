import assert from "node:assert/strict";
import { chromium } from "playwright-core";
import { plainReply } from "../src/plainText.js";

const base = process.env.CALYX_URL || "http://127.0.0.1:8201";
const executablePath = process.env.CALYX_BROWSER || (process.platform === "win32"
  ? "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" : undefined);
const browser = await chromium.launch({ executablePath });
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 980 } });
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.goto(base);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.getByRole("button", { name: "Choose demo user" }).click();
  await page.getByRole("radio", { name: /Asha Rao/ }).check();
  await page.getByRole("button", { name: "Enter demo workspace" }).click();
  await page.getByRole("heading", { name: "New chat" }).waitFor();
  const start = page.getByRole("button", { name: "Start", exact: true });
  assert.ok(await start.isDisabled());
  await page.getByRole("button", { name: "Check calling hours" }).click();
  assert.ok(await start.isEnabled());

  if (process.env.CALYX_RUN_LIVE === "1") {
    const retryCase = process.env.CALYX_RETRY_CASE;
    if (retryCase) {
      assert.match(retryCase, /^[0-9a-f]{32}$/);
      await page.goto(base + "/workspace/" + retryCase);
      await page.getByRole("button", { name: "Retry investigation" }).click();
    } else {
      const report = "For a routine reporting question, which calendar day does the dashboard use, and on which day should a payment reversal reduce collections? Please use the workspace policy and include the source.";
      await page.getByLabel("Describe the issue").fill(report);
      await start.click();
      await page.waitForURL(/\/workspace\/[0-9a-f]{32}$/);
    }
    const id = page.url().split("/").at(-1);
    console.log("Live case " + id);
    const answer = page.locator(".message.agent p").last();
    await answer.waitFor({ timeout: 120000 });
    const text = await answer.innerText();
    assert.match(text, /IST|Kolkata/i);
    assert.match(text, /reversal/i);
    assert.match(text, /policy|business.rules/i);
    assert.doesNotMatch(text, /\*\*|`/);
    const timeline = await page.request.get(base + "/api/cases/" + id + "/timeline", { headers: { "X-User": "requester-1" } });
    assert.ok(timeline.ok());
    const events = await timeline.json();
    const calls = events.filter(event => event.type === "llm_call");
    assert.ok(calls.some(event => /^gemini/i.test(event.payload.model)));
    assert.ok(events.some(event => event.type === "tool_result" && event.payload.tool === "search_knowledge" &&
      event.payload.result.matches?.some(match => match.authority === "sources")));
    const conversation = page.locator(".conversation");
    const activity = conversation.getByRole("region", { name: "Agent activity" });
    const toggle = conversation.getByRole("button", { name: "Agent activity", exact: true });
    assert.equal(await toggle.getAttribute("aria-expanded"), "false");
    await toggle.click();
    await activity.getByText("Preparing intake context", { exact: true }).waitFor();
    await activity.getByText("Sources returned", { exact: true }).first().waitFor();
    const summary = events.findLast(event => event.type === "thought_summary");
    if (summary) await activity.getByText(plainReply(summary.payload.text), { exact: true }).last().waitFor();
    await toggle.click();
    await activity.waitFor({ state: "hidden" });
    console.log(JSON.stringify({ case: id, model: calls.at(-1).payload.model, answer: text,
      thoughtSummaryShown: Boolean(summary) }));
  }
  assert.deepEqual(errors, []);
  console.log("Verified Calyx uses the platform member directory and live composer.");
} finally {
  await browser.close();
}
