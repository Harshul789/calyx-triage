import assert from "node:assert/strict";
import { mkdir } from "node:fs/promises";
import { resolve } from "node:path";
import { chromium } from "playwright-core";

const url = process.env.CALYX_URL || "http://127.0.0.1:5174";
const executablePath = process.env.CALYX_BROWSER || (process.platform === "win32"
  ? "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" : undefined);
const browser = await chromium.launch({
  executablePath,
  args: ["--enable-webgl", "--enable-unsafe-swiftshader", "--use-angle=swiftshader"],
});
const screenshots = resolve("test-results");
const requests = new Set();
const errors = [];
await mkdir(screenshots, { recursive: true });

async function pageFor(options) {
  const context = await browser.newContext(options);
  await context.route("**/*", route => {
    const target = new URL(route.request().url());
    if (target.origin !== new URL(url).origin) {
      requests.add(target.href);
      return route.abort();
    }
    return route.continue();
  });
  const page = await context.newPage();
  page.on("pageerror", error => errors.push(error.message));
  return page;
}

try {
  const page = await pageFor({ viewport: { width: 1440, height: 980 } });
  await page.goto(url, { waitUntil: "domcontentloaded" });
  const canvas = page.locator('.hero-flower[data-flower-renderer="webgl"][data-flower-bloom="opening"] canvas');
  await canvas.waitFor();
  const earlyFrame = await canvas.evaluate(node => {
    window.dispatchEvent(new Event("resize"));
    return node.toDataURL();
  });
  const openFlower = page.locator('.hero-flower[data-flower-renderer="webgl"][data-flower-bloom="open"]');
  await openFlower.waitFor();
  const finalFrame = await openFlower.locator("canvas").evaluate(node => {
    window.dispatchEvent(new Event("resize"));
    return node.toDataURL();
  });
  assert.notEqual(earlyFrame, finalFrame, "The bloom should change the rendered frame.");
  const font = await page.locator(".hero h1").evaluate(async node => {
    const faces = await document.fonts.load('500 64px "Crimson Pro Variable"', "Turn borrower");
    const style = getComputedStyle(node);
    return { family: style.fontFamily, weight: style.fontWeight, tracking: style.letterSpacing,
      loaded: faces.some(face => face.status === "loaded") };
  });
  assert.equal(font.weight, "500");
  assert.equal(font.tracking, "normal");
  assert.match(font.family, /^"Crimson Pro Variable"/);
  assert.ok(font.loaded);
  await page.locator(".hero-flower").screenshot({ path: screenshots + "/flower.png", animations: "disabled" });
  await page.screenshot({ path: screenshots + "/landing.png", animations: "disabled", fullPage: true });
  await page.getByRole("button", { name: "Request a demo" }).first().click();
  await page.getByRole("dialog", { name: "Choose your workspace" }).getByText("Demo Workspace").waitFor();
  await page.keyboard.press("Escape");
  await page.getByRole("dialog").waitFor({ state: "hidden" });
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  assert.equal(await page.locator("input").count(), 0);
  await page.getByRole("button", { name: "Sign in to workspace" }).click();
  await page.getByRole("heading", { name: "What’s going wrong?" }).waitFor();
  await page.getByRole("button", { name: "Open system" }).click();
  await page.getByRole("dialog", { name: "Collections Ops Console" }).getByText("₹71,000").waitFor();
  await page.getByRole("button", { name: "Back to workspace" }).click();
  await page.getByRole("button", { name: "Collection dashboard showing incorrect numbers", exact: true }).click();
  await page.getByRole("button", { name: "Start", exact: true }).click();
  await page.waitForURL("**/workspace/CLX-505");
  await page.getByText("Which reporting date and branch show the mismatch", { exact: false }).waitFor();
  await page.getByLabel("Reply to Calyx").fill("Pune, 10 December. The ledger shows ₹71,000.");
  await page.getByRole("button", { name: "Send", exact: true }).click();
  await page.getByText("I’ve queued this for review.", { exact: false }).waitFor();
  await page.getByRole("link", { name: "Open in Case Room" }).click();
  await page.waitForURL("**/cases/CLX-505");
  await page.goBack();
  await page.waitForURL("**/workspace/CLX-505");
  await page.getByText("Pune, 10 December. The ledger shows ₹71,000.", { exact: true }).waitFor();
  await page.goForward();
  await page.waitForURL("**/cases/CLX-505");
  await page.getByText("Pune, 10 December. The ledger shows ₹71,000.", { exact: true }).waitFor();
  assert.equal(await page.getByRole("button", { name: "Approve", exact: true }).count(), 0);
  await page.getByRole("tab", { name: "Overview" }).focus();
  await page.keyboard.press("ArrowRight");
  await page.getByText("Source · Payments ledger and dashboard calculation").waitFor();
  await page.screenshot({ path: screenshots + "/case-room.png", fullPage: true });
  await page.getByLabel("Demo role").selectOption("engineer");
  await page.getByRole("link", { name: /Approvals/ }).click();
  await page.getByRole("button", { name: /CLX-505/ }).click();
  await page.getByRole("textbox", { name: /Comment/ }).fill("Verified against the ledger example");
  await page.getByRole("button", { name: "Approve", exact: true }).click();
  await page.getByText("Decision recorded by Priya Nair", { exact: false }).waitFor();
  await page.getByRole("link", { name: "Open Case Room" }).click();
  await page.getByLabel("Demo role").selectOption("requester");
  await page.getByRole("button", { name: "Confirm resolution" }).click();
  await page.getByRole("tab", { name: "Timeline" }).click();
  await page.getByText("Resolution verified", { exact: true }).waitFor();
  await page.reload();
  await page.getByText("Closed", { exact: true }).first().waitFor();
  await page.getByRole("navigation", { name: "Workspace navigation" }).getByRole("link", { name: "Cases", exact: true }).click();
  assert.equal(await page.locator(".recent-row").filter({ hasText: "CLX-505" }).count(), 1);
  await page.getByLabel("Demo role").selectOption("product");
  await page.getByRole("link", { name: /Approvals/ }).click();
  await page.getByRole("button", { name: /CLX-498/ }).click();
  await page.getByRole("textbox", { name: /Comment/ }).fill("Clarify the consent rules");
  await page.getByRole("button", { name: "Reject", exact: true }).click();
  await page.getByText("Decision recorded by David Chen", { exact: false }).waitFor();
  await page.getByLabel("Demo role").selectOption("admin");
  await page.getByRole("button", { name: "+1 day", exact: true }).click();
  await page.getByRole("tab", { name: /Reminders/ }).click();
  await page.getByRole("link", { name: "Open case", exact: true }).waitFor();
  await page.getByRole("link", { name: "Insights", exact: true }).click();
  await page.getByRole("tab", { name: "Learning" }).click();
  await page.getByRole("button", { name: "Approve lesson" }).first().click();
  await page.getByLabel("Working instructions").fill("Always verify the reporting date.");
  await page.getByRole("button", { name: "Save instructions" }).click();
  await page.getByText("Instructions saved locally.").waitFor();
  await page.getByRole("tab", { name: "Controls" }).click();
  await page.getByLabel("Slow the agent response").check();
  await page.getByRole("button", { name: "Reset demo", exact: true }).click();
  await page.getByRole("button", { name: "Reset Demo Workspace" }).click();
  assert.equal(await page.getByLabel("Slow the agent response").isChecked(), false);
  await page.goto(url + "/cases/CLX-505");
  await page.getByRole("heading", { name: "Case unavailable" }).waitFor();

  const mobile = await pageFor({ viewport: { width: 390, height: 844 }, reducedMotion: "reduce" });
  await mobile.goto(url);
  await mobile.locator('.hero-flower[data-flower-renderer="webgl"][data-flower-bloom="open"]').waitFor();
  assert.ok(await mobile.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "Mobile landing should not overflow");
  await mobile.screenshot({ path: screenshots + "/mobile.png", fullPage: true });
  await mobile.getByRole("button", { name: "Request a demo" }).first().click();
  await mobile.getByRole("button", { name: "Continue" }).click();
  await mobile.getByRole("link", { name: "Create account" }).click();
  assert.equal(await mobile.locator("input").count(), 0);
  await mobile.getByRole("button", { name: "Create demo account" }).click();
  await mobile.getByRole("heading", { name: "What’s going wrong?" }).waitFor();
  assert.ok(await mobile.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "Mobile Start should not overflow");
  const fallback = await pageFor({ viewport: { width: 1100, height: 760 } });
  await fallback.addInitScript(() => {
    const read = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (kind, ...args) {
      return kind.startsWith("webgl") ? null : read.call(this, kind, ...args);
    };
  });
  await fallback.goto(url);
  const poster = fallback.locator('.hero-flower[data-flower-renderer="poster"] img');
  await poster.waitFor();
  await poster.evaluate(node => node.decode());
  assert.ok(await poster.evaluate(node => node.naturalWidth > 0));
  assert.equal(requests.size, 0, "Browser made external requests: " + [...requests].join(", "));
  assert.deepEqual(errors, []);
  console.log("Verified both mock account routes, 3D bloom, local Crimson Pro, reduced motion, static fallback, shared case state, approvals, and mobile layout.");
} finally {
  await browser.close();
}
