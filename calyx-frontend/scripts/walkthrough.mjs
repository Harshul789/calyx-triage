import assert from "node:assert/strict";
import { mkdir } from "node:fs/promises";
import { resolve } from "node:path";
import { chromium } from "playwright-core";

const url = process.env.CALYX_URL || "http://127.0.0.1:5174";
const executablePath = process.env.CALYX_BROWSER || (process.platform === "win32"
  ? "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" : undefined);
const browser = await chromium.launch({ executablePath });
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
  const petal = page.locator(".flower-petal").first();
  await petal.waitFor();
  assert.equal(await petal.evaluate(node => getComputedStyle(node).animationName), "petal-bloom");
  const drift = await petal.evaluate(node => {
    const animation = node.getAnimations()[0];
    animation.pause();
    animation.currentTime = 280;
    const project = matrix => ({
      x: matrix.a * 358 + matrix.c * 321 + matrix.e,
      y: matrix.b * 358 + matrix.d * 321 + matrix.f,
    });
    const live = project(node.getCTM());
    const center = project(node.ownerSVGElement.getCTM());
    animation.play();
    return Math.hypot(live.x - center.x, live.y - center.y);
  });
  assert.ok(drift < 1, "The moving petal must pivot at the flower center. Observed drift: " + drift);
  await page.locator(".hero-flower").screenshot({ path: screenshots + "/flower.png", animations: "disabled" });
  await page.screenshot({ path: screenshots + "/landing.png", animations: "disabled", fullPage: true });
  await page.getByRole("button", { name: "Request a demo" }).first().click();
  await page.getByRole("dialog", { name: "Choose your workspace" }).getByText("Demo Workspace").waitFor();
  await page.keyboard.press("Escape");
  await page.getByRole("dialog").waitFor({ state: "hidden" });
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByLabel("Demo email").fill("reviewer@calyx.demo");
  await page.getByLabel("Demo password").fill("demo-password");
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
  assert.equal(await mobile.locator(".flower-petal").first().evaluate(node => getComputedStyle(node).animationName), "none");
  assert.ok(await mobile.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "Mobile landing should not overflow");
  await mobile.screenshot({ path: screenshots + "/mobile.png", fullPage: true });
  await mobile.getByRole("button", { name: "Request a demo" }).first().click();
  await mobile.getByRole("button", { name: "Continue" }).click();
  await mobile.getByRole("link", { name: "Create account" }).click();
  await mobile.getByLabel("Full name").fill("Demo reviewer");
  await mobile.getByLabel("Demo email").fill("signup@calyx.demo");
  await mobile.getByLabel("Demo password").fill("new-demo-password");
  await mobile.getByRole("button", { name: "Create demo account" }).click();
  await mobile.getByRole("heading", { name: "What’s going wrong?" }).waitFor();
  assert.ok(await mobile.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "Mobile Start should not overflow");
  assert.ok(await mobile.evaluate(() => !Object.values(localStorage).join(" ").includes("new-demo-password")));
  assert.equal(requests.size, 0, "Browser made external requests: " + [...requests].join(", "));
  assert.deepEqual(errors, []);
  console.log("Verified both mock account routes, bloom pivot and reduced motion, shared case state, approval/rejection, reminders, lessons, reset, and mobile layout.");
} finally {
  await browser.close();
}
