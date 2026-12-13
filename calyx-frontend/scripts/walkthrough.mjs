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

async function checkFloatingHeader(page) {
  const header = page.locator("header.floating-header");
  assert.equal(await header.evaluate(node => getComputedStyle(node).position), "sticky");
  const bar = header.locator(".floating-bar");
  assert.match(await bar.evaluate(node => getComputedStyle(node).backdropFilter), /blur\(/);
  assert.ok(await bar.evaluate(node => node.scrollWidth <= node.clientWidth), "The navbar should fit its controls.");
}

async function switchAccount(page, name) {
  const trigger = page.getByRole("button", { name: /^Switch demo account/ });
  await trigger.click();
  await page.getByRole("group", { name: "Demo accounts" }).getByRole("button", { name }).click();
  assert.match(await trigger.getAttribute("aria-label"), name);
  assert.equal(await trigger.getAttribute("aria-expanded"), "false");
}

try {
  const page = await pageFor({ viewport: { width: 1440, height: 980 } });
  await page.goto(url, { waitUntil: "domcontentloaded" });
  const flowerSelector = '.hero-flower[data-flower-renderer="webgl"][data-flower-bloom="open"]';
  const flower = page.locator(flowerSelector);
  await flower.waitFor();
  const navbar = page.getByRole("navigation", { name: "Landing navigation" });
  const signIn = navbar.getByRole("button", { name: "Sign in", exact: true });
  const demo = page.getByRole("button", { name: "Request a demo", exact: true });
  assert.deepEqual(await navbar.getByRole("button").allTextContents(), ["Sign in"]);
  assert.deepEqual(await navbar.getByRole("link").allTextContents(), ["Calyx"]);
  assert.equal(await demo.count(), 1);
  const divider = page.locator(".landing-divider");
  assert.equal(await divider.textContent(), "");
  assert.ok((await divider.boundingBox()).height > 0);
  assert.match(await navbar.evaluate(node => getComputedStyle(node).backdropFilter), /blur\(/);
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
  for (const element of [page.locator(".hero-copy > p"), signIn]) {
    assert.equal(await element.evaluate(node => getComputedStyle(node).fontFamily), font.family);
  }
  await flower.screenshot({ path: screenshots + "/flower.png", animations: "disabled" });
  await page.screenshot({ path: screenshots + "/landing.png", animations: "disabled", fullPage: true });
  await demo.click();
  const picker = page.getByRole("dialog", { name: "Choose your workspace" });
  await picker.getByText("Demo Workspace", { exact: true }).waitFor();
  await picker.getByText("Demo preview at " + new URL(url).host).waitFor();
  await page.keyboard.press("Escape");
  await page.getByRole("dialog").waitFor({ state: "hidden" });
  const top = (await navbar.boundingBox()).y;
  await page.evaluate(() => window.scrollTo(0, 440));
  await page.waitForFunction(() => window.scrollY > 0);
  assert.ok(Math.abs((await navbar.boundingBox()).y - top) < 1, "The navbar should stay at the top during scroll.");
  await page.screenshot({ path: screenshots + "/landing-scrolled.png" });
  await signIn.click();
  await picker.getByRole("link", { name: "Add your own workspace" }).click();
  await page.getByRole("heading", { name: "Add your own workspace" }).waitFor();
  await checkFloatingHeader(page);
  await page.getByText("In development").waitFor();
  await page.getByLabel("Local app URL").fill("http://localhost:8300");
  await page.getByRole("link", { name: "Change workspace" }).click();
  await picker.getByRole("button", { name: "Choose demo user" }).click();
  const members = page.getByRole("group", { name: "Workspace members" });
  assert.equal(await members.getByRole("radio").count(), 4);
  assert.ok(await members.getByRole("radio", { name: "Maya Lin Requester" }).isChecked());
  assert.equal(await page.getByRole("link", { name: "Create account" }).count(), 0);
  await page.getByRole("heading", { name: "A shared record for every borrower issue." }).waitFor();
  await checkFloatingHeader(page);
  await page.screenshot({ path: screenshots + "/sign-in.png", fullPage: true });
  await page.getByRole("button", { name: "Enter demo workspace" }).click();
  await page.getByRole("heading", { name: "New chat" }).waitFor();
  await checkFloatingHeader(page);
  await page.screenshot({ path: screenshots + "/start.png", fullPage: true });
  const account = page.getByRole("button", { name: /^Switch demo account/ });
  assert.match(await account.getAttribute("aria-label"), /Maya Lin, Requester/);
  await account.focus();
  await page.keyboard.press("Enter");
  const accounts = page.getByRole("group", { name: "Demo accounts" });
  assert.equal(await accounts.getByRole("button").count(), 4);
  assert.equal(await accounts.locator(".avatar").count(), 4);
  assert.equal(await accounts.getByRole("button", { name: /Maya Lin/ }).getAttribute("aria-pressed"), "true");
  await page.keyboard.press("Tab");
  assert.ok(await accounts.getByRole("button", { name: /Maya Lin/ }).evaluate(node => document.activeElement === node));
  await page.keyboard.press("Escape");
  await accounts.waitFor({ state: "hidden" });
  assert.ok(await account.evaluate(node => document.activeElement === node));
  const workspaceBar = page.locator(".workspace-bar");
  const workspaceNav = workspaceBar.getByRole("navigation", { name: "Workspace navigation" });
  const barBox = await workspaceBar.boundingBox();
  const navBox = await workspaceNav.boundingBox();
  assert.ok(Math.abs(navBox.x + navBox.width / 2 - (barBox.x + barBox.width / 2)) < 1);
  assert.equal(await workspaceBar.getByText(/Simulated time|Demo spend/).count(), 0);
  assert.equal(await page.locator("#report").evaluate(node => getComputedStyle(node).fontFamily), font.family);
  const recentChats = page.getByRole("navigation", { name: "Recent chats" });
  await recentChats.getByRole("link", { name: /CLX-504/ }).waitFor();
  const closedChat = recentChats.getByRole("link", { name: /CLX-501/ });
  const deleteClosed = recentChats.getByRole("button", { name: /Delete chat: The payoff quote/ });
  await deleteClosed.click();
  await closedChat.waitFor({ state: "hidden" });
  await page.getByRole("button", { name: "Undo", exact: true }).click();
  await closedChat.waitFor();
  await deleteClosed.click();
  await page.reload();
  await recentChats.getByRole("link", { name: /CLX-504/ }).waitFor();
  assert.equal(await closedChat.count(), 0);
  await page.getByRole("button", { name: "Case files", exact: true }).click();
  const caseFiles = page.getByRole("navigation", { name: "Case files" });
  assert.equal(await caseFiles.getByRole("link", { name: /CLX-501/ }).getAttribute("href"), "/cases/CLX-501");
  await page.getByRole("button", { name: "New chat", exact: true }).click();
  assert.ok(await page.locator("#report").evaluate(node => document.activeElement === node));
  assert.equal(await page.locator("main .small-flower").count(), 0);
  assert.equal(await page.getByRole("button", { name: "Open system" }).count(), 0);
  const start = page.getByRole("button", { name: "Start", exact: true });
  assert.ok(await start.isDisabled());
  await page.getByLabel("Describe the issue").fill("The dashboard shows the wrong amount.");
  assert.ok(await start.isEnabled());
  await page.getByRole("button", { name: "Collection dashboard showing incorrect numbers", exact: true }).click();
  await start.click();
  await page.waitForURL("**/workspace/CLX-505");
  await checkFloatingHeader(page);
  await page.getByText("Connected workspace", { exact: true }).waitFor();
  assert.equal(await page.getByRole("heading", { name: "Workspace chat" }).count(), 0);
  await page.getByText("Which reporting date and branch show the mismatch", { exact: false }).waitFor();
  assert.equal(await page.getByRole("link", { name: "Open in Case Room" }).count(), 0);
  await page.getByRole("button", { name: "Case files", exact: true }).click();
  assert.equal(await caseFiles.getByRole("link", { name: /CLX-505/ }).count(), 0);
  await page.getByRole("button", { name: "Recent chats", exact: true }).click();
  await page.screenshot({ path: screenshots + "/workspace.png", fullPage: true });
  await page.getByLabel("Reply to Calyx").fill("Pune, 10 December. The ledger shows ₹71,000.");
  await page.getByRole("button", { name: "Send", exact: true }).click();
  await page.getByText("I’ve queued this for review.", { exact: false }).waitFor();
  await page.getByRole("button", { name: "Case files", exact: true }).click();
  assert.equal(await caseFiles.getByRole("link", { name: /CLX-505/ }).getAttribute("href"), "/cases/CLX-505");
  await page.getByRole("link", { name: "Open in Case Room" }).click();
  await page.waitForURL("**/cases/CLX-505");
  await checkFloatingHeader(page);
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
  await switchAccount(page, /Priya Nair/);
  await page.getByRole("link", { name: /Approvals/ }).click();
  await checkFloatingHeader(page);
  await page.getByRole("button", { name: /CLX-505/ }).click();
  await page.getByRole("textbox", { name: /Comment/ }).fill("Verified against the ledger example");
  await page.getByRole("button", { name: "Approve", exact: true }).click();
  await page.getByText("Decision recorded by Priya Nair", { exact: false }).waitFor();
  await page.getByRole("link", { name: "Open Case Room" }).click();
  await switchAccount(page, /Maya Lin/);
  await page.getByRole("button", { name: "Confirm resolution" }).click();
  await page.getByRole("tab", { name: "Timeline" }).click();
  await page.getByText("Resolution verified", { exact: true }).waitFor();
  await page.reload();
  await page.getByText("Closed", { exact: true }).first().waitFor();
  await page.getByRole("navigation", { name: "Workspace navigation" }).getByRole("link", { name: "Cases", exact: true }).click();
  assert.equal(await page.locator(".recent-row").filter({ hasText: "CLX-505" }).count(), 1);
  await recentChats.getByRole("link", { name: /CLX-505/ }).click();
  await page.waitForURL("**/workspace/CLX-505");
  await page.getByText("Pune, 10 December. The ledger shows ₹71,000.", { exact: true }).waitFor();
  await switchAccount(page, /David Chen/);
  await page.getByRole("link", { name: /Approvals/ }).click();
  await page.getByRole("button", { name: /CLX-498/ }).click();
  await page.getByRole("textbox", { name: /Comment/ }).fill("Clarify the consent rules");
  await page.getByRole("button", { name: "Reject", exact: true }).click();
  await page.getByText("Decision recorded by David Chen", { exact: false }).waitFor();
  await switchAccount(page, /Alex Rivera/);
  await page.getByRole("link", { name: "Insights", exact: true }).click();
  await page.getByRole("tab", { name: "Controls" }).click();
  await page.getByRole("button", { name: "+1 day", exact: true }).click();
  await page.getByRole("link", { name: /Approvals/ }).click();
  await page.getByRole("tab", { name: /Reminders/ }).click();
  await page.getByRole("link", { name: "Open case", exact: true }).waitFor();
  await page.getByRole("link", { name: "Insights", exact: true }).click();
  await checkFloatingHeader(page);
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
  await mobile.locator(flowerSelector).waitFor();
  assert.deepEqual(await mobile.getByRole("navigation", { name: "Landing navigation" }).getByRole("button").allTextContents(), ["Sign in"]);
  assert.ok(await mobile.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "Mobile landing should not overflow");
  await mobile.screenshot({ path: screenshots + "/mobile.png", fullPage: true });
  await mobile.getByRole("button", { name: "Request a demo", exact: true }).click();
  await mobile.getByRole("button", { name: "Choose demo user" }).click();
  await mobile.getByRole("radio", { name: "Priya Nair Engineer" }).check();
  assert.ok(await mobile.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "Mobile account should not overflow");
  await mobile.screenshot({ path: screenshots + "/sign-in-mobile.png", fullPage: true });
  await mobile.getByRole("button", { name: "Enter demo workspace" }).click();
  await mobile.getByRole("heading", { name: "New chat" }).waitFor();
  await mobile.getByRole("navigation", { name: "Recent chats" }).waitFor();
  await checkFloatingHeader(mobile);
  await mobile.screenshot({ path: screenshots + "/start-mobile.png", fullPage: true });
  const mobileAccount = mobile.getByRole("button", { name: /^Switch demo account/ });
  assert.match(await mobileAccount.getAttribute("aria-label"), /Priya Nair, Engineer/);
  await mobile.reload();
  assert.match(await mobileAccount.getAttribute("aria-label"), /Priya Nair, Engineer/);
  assert.ok(await mobile.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "Mobile Start should not overflow");
  await mobileAccount.click();
  await mobile.screenshot({ path: screenshots + "/account-menu-mobile.png" });
  await mobile.keyboard.press("Escape");
  await switchAccount(mobile, /Alex Rivera/);
  for (const width of [280, 820, 1080, 1241]) {
    await mobile.setViewportSize({ width, height: 844 });
    await checkFloatingHeader(mobile);
  }
  assert.equal(requests.size, 0, "Browser made external requests: " + [...requests].join(", "));
  assert.deepEqual(errors, []);
  console.log("Verified the landing page, custom workspace preview, demo member selection and role persistence, shared case state, approvals, and mobile layout.");
} finally {
  await browser.close();
}
