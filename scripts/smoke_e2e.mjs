/**
 * Reusable headless Playwright end-to-end smoke test for MPCheckUK.
 * Usage: node scripts/smoke_e2e.mjs [baseUrl]
 * Defaults to https://mpcheck.uk
 */

import assert from "node:assert/strict";

const BASE_URL = (process.argv[2] || "https://mpcheck.uk").replace(/\/+$/, "");

let chromium;
try {
  ({ chromium } = await import("playwright"));
} catch {
  console.log("SKIP: playwright is not installed (install with `npm i -D playwright && npx playwright install chromium`).");
  process.exit(0);
}

const errors = [];
const baseHost = new URL(BASE_URL).hostname;
const ALLOWED_HOSTS = new Set([
  baseHost,
  "members-api.parliament.uk",
  "fonts.googleapis.com",
  "fonts.gstatic.com",
]);
let allowPostcodeApi = false;
const disallowedRequests = [];
const browser = await chromium.launch({ headless: true });

try {
  const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  const page = await context.newPage();
  page.on("pageerror", (err) => errors.push(`pageerror: ${err.message}`));
  page.on("console", (msg) => {
    if (msg.type() === "error") errors.push(`console.error: ${msg.text()}`);
  });
  page.on("request", (req) => {
    const rawUrl = req.url();
    if (!/^https?:\/\//i.test(rawUrl)) return;
    try {
      const host = new URL(rawUrl).hostname;
      if (allowPostcodeApi && host === "api.postcodes.io") return;
      if (!ALLOWED_HOSTS.has(host)) {
        disallowedRequests.push(`${host} (${rawUrl})`);
      }
    } catch {
      disallowedRequests.push(`unparseable (${rawUrl})`);
    }
  });

  // 1. Homepage: leader cards (#1427, #467), main-grid MP card, and View MP Profile link
  await page.goto(`${BASE_URL}/`, { waitUntil: "networkidle" });
  assert.equal(await page.locator("#featuredLeadersGrid .leader-card").count(), 8);
  await page.locator('#featuredLeadersGrid .leader-card[data-member-id="1427"]').click();
  await page.waitForSelector("#view-profile:not([hidden])");
  await page.locator("#backToDirectoryBtn").click();
  await page.waitForSelector("#view-directory:not([hidden])");

  await page.locator('#featuredLeadersGrid .leader-card[data-member-id="467"] .card-profile-link').click();
  await page.waitForSelector("#view-profile:not([hidden])");
  await page.locator("#backToDirectoryBtn").click();

  await page.locator("#mpGrid .mp-card").first().click();
  await page.waitForSelector("#view-profile:not([hidden])");
  await page.locator("#backToDirectoryBtn").click();

  // 2. Postcode search (NW6, M2 5DB)
  allowPostcodeApi = true;
  try {
    for (const pc of ["NW6", "M2 5DB"]) {
      await page.fill("#searchInput", pc);
      await page.click('#searchForm button[type="submit"]');
      await page.waitForTimeout(400);
      await page.click("#clearSearchBtn");
    }
  } finally {
    allowPostcodeApi = false;
  }

  // 3. Direct /mp/1427 controls: Show All interests, activity tabs, expandable WQ answer, Copy RSS URL, share modal, theme toggle
  await page.goto(`${BASE_URL}/mp/1427`, { waitUntil: "networkidle" });
  const showAllBtn = page.locator("#toggleInterestsBtn");
  if ((await showAllBtn.count()) > 0) await showAllBtn.click();

  const wqTab = page.locator('[data-activity-tab="questions"]');
  if ((await wqTab.count()) > 0) {
    await wqTab.click();
    const firstAns = page.locator("#activityTabPanel details summary").first();
    if ((await firstAns.count()) > 0) await firstAns.click();
  }
  const commTab = page.locator('[data-activity-tab="committees"]');
  if ((await commTab.count()) > 0) await commTab.click();
  const votesTab = page.locator('[data-activity-tab="votes"]');
  if ((await votesTab.count()) > 0) await votesTab.click();

  const copyRssBtn = page.locator("#copyRssFeedBtn");
  if ((await copyRssBtn.count()) > 0) await copyRssBtn.click();

  assert.equal(await page.locator("#openShareCardBtn").isDisabled(), true);
  assert.ok((await page.locator("#openShareCardBtn").textContent()).includes("Share Card Unavailable"));

  await page.locator("#themeToggleBtn").click();

  // 3b. Full-year MP (/mp/4597): share modal open/close via Escape & Close button + focus return
  await page.goto(`${BASE_URL}/mp/4597`, { waitUntil: "networkidle" });
  await page.locator("#openShareCardBtn").click();
  await page.waitForSelector("#shareModal[open]");
  await page.keyboard.press("Escape");
  assert.equal(await page.locator("#shareModal[open]").count(), 0);
  assert.equal(await page.evaluate(() => document.activeElement?.id), "openShareCardBtn");

  await page.locator("#openShareCardBtn").click();
  await page.waitForSelector("#shareModal[open]");
  await page.locator("#closeShareModalBtn").click();
  assert.equal(await page.locator("#shareModal[open]").count(), 0);
  assert.equal(await page.evaluate(() => document.activeElement?.id), "openShareCardBtn");

  // 4. /directory/ -> Compare MPs & shareable /#compare=1427,4597
  await page.goto(`${BASE_URL}/directory/`, { waitUntil: "networkidle" });
  await page.locator('a.nav-btn[href="/#compare"]').click();
  await page.waitForSelector("#view-compare:not([hidden])");
  assert.equal(await page.locator("#view-directory:not([hidden])").count(), 0);

  await page.goto(`${BASE_URL}/#compare=1427,4597`, { waitUntil: "networkidle" });
  await page.waitForSelector("#view-compare:not([hidden])");
  assert.equal(await page.locator("#compareSelectA").inputValue(), "1427");
  assert.equal(await page.locator("#compareSelectB").inputValue(), "4597");
  await page.locator("#copyCompareLinkBtn").click();

  // 4b. v2.10 toggles & partial-year YoY suppression checks
  await page.goto(`${BASE_URL}/`, { waitUntil: "networkidle" });
  assert.equal(await page.locator("#public-changelog .older-update-row[hidden]").count(), 6);
  await page.locator("#toggleOlderHomeUpdatesBtn").click();
  assert.equal(await page.locator("#public-changelog .older-update-row[hidden]").count(), 0);
  assert.equal(await page.locator("#toggleOlderHomeUpdatesBtn").getAttribute("aria-expanded"), "true");

  await page.goto(`${BASE_URL}/#methodology`, { waitUntil: "networkidle" });
  assert.equal(await page.evaluate(() => document.getElementById("technicalDeveloperNotes")?.open), false);
  assert.equal(await page.locator("#changelogSection .older-release-row[hidden]").count(), 6);
  await page.locator("#toggleOlderReleasesBtn").click();
  assert.equal(await page.locator("#changelogSection .older-release-row[hidden]").count(), 0);
  assert.equal(await page.locator("#toggleOlderReleasesBtn").getAttribute("aria-expanded"), "true");

  await page.goto(`${BASE_URL}/mp/5142`, { waitUntil: "networkidle" });
  assert.ok((await page.locator(".trend-svg").count()) > 0);
  assert.ok((await page.locator(".setup-context-box").count()) > 0);
  assert.ok((await page.locator(".yoy-pill").textContent()).includes("Partial baseline year (elected Jul 2024)"));

  await page.goto(`${BASE_URL}/mp/3909`, { waitUntil: "networkidle" });
  assert.ok((await page.locator(".yoy-pill").textContent()).includes("Partial baseline year (271 days in 2024-25)"));

  // 5. 375x812 mobile horizontal overflow check
  await page.setViewportSize({ width: 375, height: 812 });
  for (const route of ["/", "/directory/", "/mp/1427", "/mp/5142", "/methodology.html"]) {
    await page.goto(`${BASE_URL}${route}`, { waitUntil: "networkidle" });
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > 375);
    assert.equal(overflow, false, `Horizontal overflow detected at 375px on ${route}`);
  }

  assert.deepEqual(
    disallowedRequests,
    [],
    `Unexpected third-party requests detected:\n${disallowedRequests.join("\n")}`
  );
  assert.deepEqual(errors, [], `Console/page errors detected:\n${errors.join("\n")}`);
  console.log(`PASS: Headless smoke suite succeeded against ${BASE_URL}`);
} finally {
  await browser.close();
}
