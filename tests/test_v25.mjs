import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import vm from "node:vm";
import { fileURLToPath, pathToFileURL } from "node:url";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");
const tpl = require(path.join(ROOT, "public", "templates.js"));

test("Daily freshness banner & per-source tooltip formatting", () => {
  const banner = tpl.buildFreshnessBannerText({
    generated_at: "2026-12-08T10:20:24Z",
    financial_years: ["2023-24", "2024-25", "2025-26", "2026-27"],
    mp_count: 650,
    claim_count: 195306,
    interest_count: 3949,
    activity_division_count_since_2024: 676,
  });
  assert.ok(banner.includes("Data Updated: 8 Dec 2026"));
  assert.ok(banner.includes("Checked Daily (04:00 UTC)"));
  assert.ok(!banner.includes("Next Sync:"));

  const tip = tpl.buildFreshnessBannerTooltip({
    generated_at: "2026-12-08T10:20:24Z",
    financial_years: ["2023-24", "2024-25", "2025-26", "2026-27"],
    mp_count: 650,
    claim_count: 195306,
    interest_count: 3949,
    data_sources: {
      ipsa_expenses: { retrieved_at: "2026-12-08T09:50:00Z" },
      financial_interests: { retrieved_at: "2026-12-07T04:00:00Z" },
    },
  });
  assert.ok(tip.includes("IPSA: 8 Dec 2026"));
  assert.ok(tip.includes("Register: 7 Dec 2026"));

  const activityBanner = tpl.buildFreshnessBannerText({
    generated_at: "2026-12-08T10:20:24Z",
    activity_retrieved_at: "2026-12-17T10:42:50Z",
    financial_years: ["2023-24", "2024-25", "2025-26", "2026-27"],
    mp_count: 650,
    claim_count: 195306,
    interest_count: 3949,
    activity_division_count_since_2024: 689,
  });
  assert.ok(activityBanner.includes("Data Updated: 17 Dec 2026"));
});

test("Missing or unparseable metadata throws and never falls back to current date", () => {
  assert.throws(() => tpl.buildFreshnessBannerText(null), /missing/i);
  assert.throws(() => tpl.buildFreshnessBannerText({ financial_years: ["2025-26"] }), /missing/i);
  assert.throws(
    () => tpl.buildFreshnessBannerText({ generated_at: "invalid-date", financial_years: ["2025-26"] }),
    /Unparseable/i
  );
  assert.throws(
    () => tpl.buildFreshnessBannerText({ generated_at: "2026-12-08T10:20:24Z", financial_years: [] }),
    /financial_years/i
  );
});

test("escapeHtml outputs exact literal entities and is single-pass", () => {
  assert.equal(tpl.escapeHtml("&"), "&amp;");
  assert.equal(tpl.escapeHtml("<"), "&lt;");
  assert.equal(tpl.escapeHtml(">"), "&gt;");
  assert.equal(tpl.escapeHtml('"'), "&quot;");
  assert.equal(tpl.escapeHtml("'"), "&#39;");
  assert.equal(tpl.escapeHtml("&amp;"), "&amp;amp;");
  assert.equal(
    tpl.escapeHtml(`O"Brien <x> & 'Co'`),
    "O&quot;Brien &lt;x&gt; &amp; &#39;Co&#39;"
  );
});

function createFakeDom(trickyMp) {
  const renderedBanner = tpl.buildFreshnessBannerText({
    generated_at: "2026-12-08T10:20:24Z",
    financial_years: ["2023-24", "2024-25", "2025-26", "2026-27"],
    mp_count: 1,
    claim_count: 10,
    interest_count: 2,
    activity_division_count_since_2024: 676,
  });
  const prerenderedLeader = tpl.renderLeaderCardHtml(trickyMp);
  const prerenderedCard = tpl.renderMpCardHtml(trickyMp);

  const elements = new Map();
  function makeEl(id, initialHtml = "", initialText = "") {
    let _html = initialHtml;
    let _text = initialText;
    let _innerWrites = 0;
    const attrs = new Map();
    const listeners = new Map();
    const el = {
      id,
      value: "All",
      hidden: false,
      disabled: false,
      open: false,
      options: [{ value: "All" }],
      dataset: {},
      style: {},
      title: "",
      offsetHeight: 820,
      get innerHTML() {
        return _html;
      },
      set innerHTML(val) {
        _innerWrites += 1;
        _html = String(val);
      },
      get innerWrites() {
        return _innerWrites;
      },
      get textContent() {
        return _text;
      },
      set textContent(val) {
        _text = String(val);
      },
      setAttribute(k, v) {
        attrs.set(k, String(v));
      },
      getAttribute(k) {
        return attrs.get(k) ?? null;
      },
      removeAttribute(k) {
        attrs.delete(k);
      },
      addEventListener(type, fn) {
        if (!listeners.has(type)) listeners.set(type, []);
        listeners.get(type).push(fn);
      },
      dispatch(type, evt = {}) {
        for (const fn of listeners.get(type) || []) fn(evt);
      },
      querySelector(sel) {
        if (sel === ".leader-card" && _html.includes('class="leader-card"')) return {};
        if (sel === ".mp-card" && _html.includes('class="mp-card"')) return {};
        return null;
      },
      querySelectorAll() {
        return [];
      },
      scrollIntoView() {},
      focus() {},
      closest() {
        return null;
      },
    };
    elements.set(id, el);
    return el;
  }

  const ids = [
    "dataBannerText",
    "themeToggleBtn",
    "brandHomeLink",
    "searchForm",
    "searchInput",
    "clearSearchBtn",
    "postcodeStatus",
    "featuredLeadersGrid",
    "featuredMethodologyLink",
    "kpiGrid",
    "stateFilter",
    "bandFilter",
    "partyFilter",
    "toggleMinisterBtn",
    "toggleCommitteeBtn",
    "advancedFiltersDrawer",
    "advancedFiltersSummary",
    "advancedFiltersBadge",
    "openTechNotesFromHomeBtn",
    "resetFiltersBtn",
    "directoryCount",
    "mpGrid",
    "paginationBar",
    "directoryEmpty",
    "profileContainer",
    "backToDirectoryBtn",
    "compareThisMpBtn",
    "openShareCardBtn",
    "compareSelectA",
    "compareSelectB",
    "compareResult",
    "methodologyContainer",
    "footerGeneratedAt",
    "footerContactLink",
    "shareModal",
    "closeShareModalBtn",
    "shareCanvas",
    "sharePreviewImg",
    "downloadSharePngBtn",
    "copyShareImageBtn",
    "copyShareTextBtn",
    "contactForm",
    "contactTopic",
    "contactMpRef",
    "contactEmail",
    "contactMessage",
    "contactSubmitBtn",
    "contactFormStatus",
    "copyContactEmailBtn",
    "infoTipPopover",
    "toast",
  ];
  for (const id of ids) makeEl(id);

  const dataBannerText = elements.get("dataBannerText");
  dataBannerText.textContent = renderedBanner;
  const featuredLeadersGrid = elements.get("featuredLeadersGrid");
  featuredLeadersGrid.innerHTML = prerenderedLeader;
  const mpGrid = elements.get("mpGrid");
  mpGrid.innerHTML = prerenderedCard;
  const searchInput = elements.get("searchInput");
  searchInput.value = "";
  const footerGeneratedAt = elements.get("footerGeneratedAt");
  footerGeneratedAt.textContent = "Last Sync: 8 Dec 2026 UTC";

  return { elements, mpGrid, featuredLeadersGrid, dataBannerText, searchInput };
}

test("Hydration skips re-render in default state, never double-escapes, and replaces on filter", async () => {
  const trickyMp = {
    member_id: 1427,
    name: `O"Brien <x> & 'Co'`,
    party: "Labour",
    constituency: "Makerfield & <North>",
    expenses: {
      primary_year: "2025-26",
      primary_year_summary: { in_office: true, discretionary_gbp: 15000, staffing_gbp: 180000 },
    },
    interests: { total_declared_gbp: 0 },
    comparison: {
      comparison_category: "Within interquartile range",
      percentile_rank: 50,
      assigned_band_label: "100–250 Miles",
    },
    edge_cases: {},
  };

  const dom = createFakeDom(trickyMp);
  const initialMpHtml = dom.mpGrid.innerHTML;
  const initialLeaderHtml = dom.featuredLeadersGrid.innerHTML;
  const initialWritesBeforeHydrate = dom.mpGrid.innerWrites;

  const escapedInputs = [];
  const spiedTemplates = {
    ...tpl,
    escapeHtml(val) {
      escapedInputs.push(String(val ?? ""));
      return tpl.escapeHtml(val);
    },
  };

  const dataset = {
    metadata: {
      generated_at: "2026-12-08T10:20:24Z",
      financial_years: ["2023-24", "2024-25", "2025-26", "2026-27"],
      mp_count: 1,
      claim_count: 10,
      interest_count: 2,
      activity_division_count_since_2024: 676,
    },
    mps: [trickyMp],
  };

  let domReadyCb = null;
  const documentObj = {
    documentElement: {
      setAttribute() {},
      getAttribute() {
        return "light";
      },
    },
    title: "MPCheckUK — MP Spending in Context",
    getElementById(id) {
      return dom.elements.get(id) || null;
    },
    querySelector() {
      return null;
    },
    querySelectorAll() {
      return [];
    },
    addEventListener(type, fn) {
      if (type === "DOMContentLoaded") domReadyCb = fn;
    },
  };

  const windowObj = {
    MPCheckTemplates: spiedTemplates,
    location: { pathname: "/", search: "", hash: "" },
    addEventListener() {},
    matchMedia: () => ({ matches: false }),
    scrollTo() {},
    requestAnimationFrame: (fn) => fn(),
  };

  const context = {
    window: windowObj,
    document: documentObj,
    navigator: {},
    localStorage: { getItem: () => "light", setItem() {} },
    history: { replaceState() {}, pushState() {} },
    URLSearchParams,
    Intl,
    Map,
    Set,
    Date,
    setTimeout,
    clearTimeout,
    fetch: async (url) => ({
      ok: true,
      status: 200,
      json: async () => (url.includes("mps.json") ? dataset : { featured_officeholders: [{ member_id: 1427 }] }),
    }),
  };

  const appCode = fs.readFileSync(path.join(ROOT, "public", "app.js"), "utf8");
  vm.runInNewContext(appCode, context);
  assert.ok(typeof domReadyCb === "function");
  await domReadyCb();

  // 1. Pre-rendered grids were NOT overwritten during default hydration
  assert.equal(dom.mpGrid.innerWrites, initialWritesBeforeHydrate);
  assert.equal(dom.mpGrid.innerHTML, initialMpHtml);
  assert.equal(dom.featuredLeadersGrid.innerHTML, initialLeaderHtml);

  // 2. No double-escaping in DOM
  assert.ok(!dom.mpGrid.innerHTML.includes("&amp;amp;"));
  assert.ok(!dom.mpGrid.innerHTML.includes("&amp;#39;"));

  // 3. Spy confirms escapeHtml was never called with pre-rendered DOM markup or already-escaped entities
  for (const s of escapedInputs) {
    assert.ok(!s.includes("&amp;"), `escapeHtml called on already-escaped string: ${s}`);
    assert.ok(!s.includes("&#39;"), `escapeHtml called on already-escaped string: ${s}`);
  }

  // 4. Search input replaces contents (never appends / duplicates)
  dom.searchInput.value = "O\"Brien";
  dom.searchInput.dispatch("input");
  assert.equal(dom.mpGrid.innerWrites, initialWritesBeforeHydrate + 1);
  assert.equal((dom.mpGrid.innerHTML.match(/class="mp-card"/g) || []).length, 1);
});

test("Worker routing: /methodology -> 301, /methodology.html -> 200 + headers, /mp/{invalid} -> 404", async () => {
  const workerMod = await import(pathToFileURL(path.join(ROOT, "src", "index.js")).href);
  const worker = workerMod.default;
  const mockEnv = {
    ASSETS: {
      async fetch(req) {
        const u = new URL(req.url);
        if (u.pathname === "/methodology.html") {
          return new Response("<!DOCTYPE html><title>Methodology</title>", {
            status: 200,
            headers: { "Content-Type": "text/html; charset=utf-8" },
          });
        }
        if (u.pathname === "/data/seo-index.json") {
          return new Response(JSON.stringify({ "1427": { n: "Andy Burnham", c: "Makerfield", p: "Labour" } }), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          });
        }
        return new Response("<html>SPA</html>", { status: 200, headers: { "Content-Type": "text/html" } });
      },
    },
  };

  const redir = await worker.fetch(new Request("https://mpcheck.uk/methodology"), mockEnv);
  assert.equal(redir.status, 301);
  assert.equal(redir.headers.get("Location"), "https://mpcheck.uk/methodology.html");

  const methPage = await worker.fetch(new Request("https://mpcheck.uk/methodology.html"), mockEnv);
  assert.equal(methPage.status, 200);
  assert.equal(methPage.headers.get("Content-Type"), "text/html; charset=utf-8");
  assert.equal(methPage.headers.get("X-Content-Type-Options"), "nosniff");
  assert.equal(methPage.headers.get("Referrer-Policy"), "strict-origin-when-cross-origin");
  assert.ok(methPage.headers.get("Cache-Control"));

  const invalidFeed = await worker.fetch(new Request("https://mpcheck.uk/mp/invalid/feed.xml"), mockEnv);
  assert.equal(invalidFeed.status, 404);
});

test("v2.6 Worker routing: slugs, precedence, API headers, global/party feeds, and OG meta tags", async () => {
  const workerMod = await import(pathToFileURL(path.join(ROOT, "src", "index.js")).href);
  const worker = workerMod.default;
  const sampleRss =
    '<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>Test Feed</title><link>https://mpcheck.uk/</link><description>Test</description><lastBuildDate>Tue, 08 Dec 2026 10:20:24 GMT</lastBuildDate><item><title>Item 1</title><link>https://mpcheck.uk/</link><guid isPermaLink="false">g1</guid><pubDate>Tue, 08 Dec 2026 10:20:24 GMT</pubDate><description>Desc</description></item></channel></rss>';

  const mockEnv = {
    ASSETS: {
      async fetch(req) {
        const u = new URL(req.url);
        if (u.pathname === "/data/seo-index.json") {
          return new Response(
            JSON.stringify({ "1427": { n: "Andy Burnham", c: "Makerfield", p: "Labour" } }),
            { status: 200, headers: { "Content-Type": "application/json" } }
          );
        }
        if (u.pathname === "/api/v1/mps.json") {
          return new Response('{"meta":{"api_version":"v1"},"data":{"count":650}}', {
            status: 200,
            headers: { "Content-Type": "application/json" },
          });
        }
        if (u.pathname === "/mp/1427/og.png") {
          return new Response(new Uint8Array([0x89, 0x50, 0x4e, 0x47]), {
            status: 200,
            headers: { "Content-Type": "image/png" },
          });
        }
        if (u.pathname === "/mp/1427/feed.xml" || u.pathname === "/feed.xml" || u.pathname === "/party/labour/feed.xml") {
          return new Response(sampleRss, { status: 200, headers: { "Content-Type": "application/xml" } });
        }
        return new Response("<html><head><title>MPCheckUK</title><meta name=\"description\" content=\"Base\" /></head><body><h1 class=\"brand-title\">MPCheckUK</h1><p class=\"brand-sub\">Sub</p></body></html>", {
          status: 200,
          headers: { "Content-Type": "text/html" },
        });
      },
    },
  };

  // 1. Slug redirects preserve query string & unknown slugs return 404
  const rName = await worker.fetch(new Request("https://mpcheck.uk/mp/andy-burnham?utm=test"), mockEnv);
  assert.equal(rName.status, 301);
  assert.equal(rName.headers.get("Location"), "https://mpcheck.uk/mp/1427?utm=test");

  const rConst = await worker.fetch(new Request("https://mpcheck.uk/constituency/Makerfield?utm=test"), mockEnv);
  assert.equal(rConst.status, 301);
  assert.equal(rConst.headers.get("Location"), "https://mpcheck.uk/mp/1427?utm=test");

  const rUnknown = await worker.fetch(new Request("https://mpcheck.uk/mp/nonexistent-mp"), mockEnv);
  assert.equal(rUnknown.status, 404);

  const rUnknownConst = await worker.fetch(new Request("https://mpcheck.uk/constituency/nonexistent-seat"), mockEnv);
  assert.equal(rUnknownConst.status, 404);

  // 2. Route precedence: subresources never caught by slug redirect or invalid-ID 404
  const rMpFeed = await worker.fetch(new Request("https://mpcheck.uk/mp/1427/feed.xml"), mockEnv);
  assert.equal(rMpFeed.status, 200);
  assert.equal(rMpFeed.headers.get("Content-Type"), "application/rss+xml; charset=utf-8");

  const rOg = await worker.fetch(new Request("https://mpcheck.uk/mp/1427/og.png"), mockEnv);
  assert.equal(rOg.status, 200);
  assert.equal(rOg.headers.get("Content-Type"), "image/png");

  // 3. /api/v1/ CORS, security headers, and strict 404s even when ASSETS falls back to SPA HTML
  const rApi = await worker.fetch(new Request("https://mpcheck.uk/api/v1/mps.json"), mockEnv);
  assert.equal(rApi.status, 200);
  assert.equal(rApi.headers.get("Access-Control-Allow-Origin"), "*");
  assert.equal(rApi.headers.get("Content-Type"), "application/json; charset=utf-8");
  assert.equal(rApi.headers.get("X-Content-Type-Options"), "nosniff");

  const rApiMissing = await worker.fetch(new Request("https://mpcheck.uk/api/v1/nonexistent.json"), mockEnv);
  assert.equal(rApiMissing.status, 404);
  assert.equal(rApiMissing.headers.get("Content-Type"), "application/json; charset=utf-8");

  const rApiRoot = await worker.fetch(new Request("https://mpcheck.uk/api/v1"), mockEnv);
  assert.equal(rApiRoot.status, 404);
  assert.equal(rApiRoot.headers.get("Content-Type"), "application/json; charset=utf-8");

  const rApiUnknownMp = await worker.fetch(new Request("https://mpcheck.uk/api/v1/mp/999999.json"), mockEnv);
  assert.equal(rApiUnknownMp.status, 404);

  // 4. Global & party feeds: browser HTML preview vs ?format=xml, unknown party -> 404
  const rGlobalHtml = await worker.fetch(
    new Request("https://mpcheck.uk/feed.xml", { headers: { Accept: "text/html" } }),
    mockEnv
  );
  assert.equal(rGlobalHtml.status, 200);
  assert.equal(rGlobalHtml.headers.get("Content-Type"), "text/html; charset=utf-8");

  const rPartyXml = await worker.fetch(
    new Request("https://mpcheck.uk/party/labour/feed.xml?format=xml", { headers: { Accept: "text/html" } }),
    mockEnv
  );
  assert.equal(rPartyXml.status, 200);
  assert.equal(rPartyXml.headers.get("Content-Type"), "application/rss+xml; charset=utf-8");

  const rUnknownParty = await worker.fetch(new Request("https://mpcheck.uk/party/unknown-party/feed.xml"), mockEnv);
  assert.equal(rUnknownParty.status, 404);
});

test("v2.6 SVG escaping & 1200x630 PNG rendering for O'Brien & <Co> \"Ltd\"", async () => {
  const { buildOgSvg, renderCardPng } = await import(pathToFileURL(path.join(ROOT, "scripts", "render_og.mjs")).href);
  const res = renderCardPng({
    member_id: 9999,
    name: `O'Brien & <Co> "Ltd"`,
    constituency: "Montgomeryshire & Glyndŵr",
    party: "Labour (Co-op)",
    distance_band: "100–250 Miles",
    comparison_category: "Within interquartile range",
    discretionary_display: "£24,500.50",
    discretionary_sub: "DISCRETIONARY (2025-26)",
    interests_display: "£1,200.00",
    staffing_display: "£198,000.00",
    ipsa_period: "2023–27",
  });
  assert.ok(res.svg.includes("O&#39;Brien &amp; &lt;Co&gt; &quot;Ltd&quot;"));
  assert.equal(res.width, 1200);
  assert.equal(res.height, 630);
  assert.equal(res.png.slice(0, 8).toString("hex"), "89504e470d0a1a0a");
});

test("v2.7 Profile hydration skips re-render on pre-rendered /mp/{id} and never double-escapes", async () => {
  const trickyMp = {
    member_id: 1427,
    name: `Liam O'Brien & <Test>`,
    party: "Labour",
    constituency: "Makerfield & North",
    distance_from_westminster_miles: 185,
    thumbnail_url: "",
    salary: { salary_year: "2025-26", base_salary_gbp: 91346, additional_salary_gbp: 0, is_standard_default: true },
    edge_cases: { current_seat_start_date: "2024-07-04", eligible_for_peer_comparison: true },
    comparison: {
      comparison_category: "Within interquartile range",
      assigned_band_label: "100–250 Miles",
      primary_band_candidate: "100–250 Miles",
      percentile_rank: 50,
      peer_group_stats: { peer_count: 100, q25_gbp: 20000, median_gbp: 25000, q75_gbp: 30000, iqr_gbp: 10000, min_gbp: 5000, max_gbp: 45000, p90_gbp: 38000 },
    },
    expenses: {
      primary_year: "2025-26",
      primary_year_summary: { financial_year: "2025-26", discretionary_gbp: 25000, staffing_gbp: 180000, demand_led_gbp: 0, claim_count: 10, in_office: true, is_complete_year: true },
      multi_year: [{ financial_year: "2025-26", discretionary_gbp: 25000, staffing_gbp: 180000, demand_led_gbp: 0, claim_count: 10, in_office: true, is_complete_year: true }],
      one_off_drivers: [],
    },
    interests: { total_declared_gbp: 0, entry_count_counted: 0, register_period: "2024-26", items: [], late_registration_count: 0, rectified_count: 0 },
    activity_summary: { divisions_participated: 100, eligible_divisions: 120, written_questions_total: 5, active_committee_count: 0 },
    committee_memberships: [],
    votes: [],
    source_links: {
      parliament_profile: "https://members.parliament.uk/member/1427",
      financial_interests: "https://members.parliament.uk/member/1427/registeredinterests",
      ipsa_publications: "https://www.theipsa.org.uk/",
      open_parliament_licence: "https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/",
    },
  };

  const renderedProfile = tpl.renderProfileBodyHtml(trickyMp, { generated_at: "2026-12-08T10:20:24Z", financial_years: ["2023-24", "2024-25", "2025-26", "2026-27"] }, {
    allMps: [trickyMp],
    majorPartySlugs: new Set(["labour"]),
    isStaticPrerender: true,
  });

  const escapeCalls = [];
  const spyTpl = Object.assign({}, tpl, {
    escapeHtml(val) {
      escapeCalls.push(String(val));
      return tpl.escapeHtml(val);
    },
  });

  const dom = createFakeDom(trickyMp);
  const profContainer = dom.elements.get("profileContainer");
  profContainer.innerHTML = renderedProfile.html;
  const writesBefore = profContainer.innerWrites;
  const htmlBefore = profContainer.innerHTML;
  profContainer.setAttribute("data-prerendered-mp-id", "1427");

  let domReadyCb = null;
  const sandbox = {
    window: {
      location: { pathname: "/mp/1427", search: "", hash: "", href: "https://mpcheck.uk/mp/1427" },
      addEventListener() {},
      scrollTo() {},
      matchMedia: () => ({ matches: false }),
      history: { replaceState() {}, pushState() {} },
      requestAnimationFrame: (fn) => fn(),
    },
    document: {
      documentElement: { setAttribute() {}, getAttribute: () => "light" },
      title: "",
      addEventListener(ev, fn) {
        if (ev === "DOMContentLoaded") domReadyCb = fn;
      },
      getElementById: (id) => dom.elements.get(id) || null,
      querySelector: (sel) => {
        if (sel === 'meta[name="description"]') return { setAttribute() {} };
        return null;
      },
      querySelectorAll: () => [],
    },
    history: { replaceState() {}, pushState() {} },
    localStorage: { getItem: () => null, setItem() {} },
    MPCheckTemplates: spyTpl,
    fetch: async (url) => {
      if (String(url).includes("mps.json")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            metadata: { generated_at: "2026-12-08T10:20:24Z", financial_years: ["2023-24", "2024-25", "2025-26", "2026-27"], mp_count: 1 },
            mps: [trickyMp],
          }),
        };
      }
      return { ok: true, status: 200, json: async () => ({}) };
    },
    URLSearchParams,
    Intl,
    Map,
    Set,
    console,
    setTimeout,
    clearTimeout,
    requestAnimationFrame: (fn) => fn(),
  };

  const appCode = fs.readFileSync(path.join(ROOT, "public", "app.js"), "utf8");
  vm.runInNewContext(appCode, sandbox);
  await domReadyCb();

  assert.equal(profContainer.innerWrites, writesBefore, "Hydration must not rewrite #profileContainer.innerHTML");
  assert.equal(profContainer.innerHTML, htmlBefore);
  assert.ok(!escapeCalls.some((arg) => arg.includes("&amp;") || arg.includes("&#39;")), "escapeHtml must not be called on pre-rendered DOM text");
});

test("v2.7 Worker routing: /directory, pre-rendered /mp/{id}, and all sitemap URLs return 200 & are indexable", async () => {
  const workerMod = await import(`${pathToFileURL(path.join(ROOT, "src", "index.js")).href}?v27=1`);
  const worker = workerMod.default;
  const pubDir = path.join(ROOT, "public");

  const mockEnv = {
    ASSETS: {
      fetch: async (req) => {
        const u = new URL(req.url);
        let rel = u.pathname === "/" ? "index.html" : u.pathname.replace(/^\/+/, "");
        if (rel.endsWith("/")) rel += "index.html";
        const filePath = path.join(pubDir, rel);
        if (!fs.existsSync(filePath) || fs.statSync(filePath).isDirectory()) {
          return new Response("Not Found", { status: 404, headers: { "Content-Type": "text/plain" } });
        }
        const ct = filePath.endsWith(".json")
          ? "application/json; charset=utf-8"
          : filePath.endsWith(".xml")
            ? "application/xml; charset=utf-8"
            : filePath.endsWith(".png")
              ? "image/png"
              : "text/html; charset=utf-8";
        return new Response(fs.readFileSync(filePath), { status: 200, headers: { "Content-Type": ct } });
      },
    },
  };

  const rDirRedir = await worker.fetch(new Request("https://mpcheck.uk/directory"), mockEnv);
  assert.equal(rDirRedir.status, 301);
  assert.equal(rDirRedir.headers.get("Location"), "https://mpcheck.uk/directory/");

  const rDirPartyIdxRedir = await worker.fetch(
    new Request("https://mpcheck.uk/directory/party/labour/index.html?x=1"),
    mockEnv
  );
  assert.equal(rDirPartyIdxRedir.status, 301);
  assert.equal(rDirPartyIdxRedir.headers.get("Location"), "https://mpcheck.uk/directory/party/labour/?x=1");

  const rDir = await worker.fetch(new Request("https://mpcheck.uk/directory/"), mockEnv);
  assert.equal(rDir.status, 200);
  const dirHtml = await rDir.text();
  assert.ok(dirHtml.includes('href="/mp/1427"'));

  const rPartyDir = await worker.fetch(new Request("https://mpcheck.uk/directory/party/labour/"), mockEnv);
  assert.equal(rPartyDir.status, 200);
  const partyHtml = await rPartyDir.text();
  assert.ok(partyHtml.includes('<link rel="canonical" href="https://mpcheck.uk/directory/party/labour/"'));

  const rBandDir = await worker.fetch(new Request("https://mpcheck.uk/directory/band/london/"), mockEnv);
  assert.equal(rBandDir.status, 200);
  const bandHtml = await rBandDir.text();
  assert.ok(bandHtml.includes('<link rel="canonical" href="https://mpcheck.uk/directory/band/london/"'));

  const rMpSlash = await worker.fetch(new Request("https://mpcheck.uk/mp/1427/?ref=test"), mockEnv);
  assert.equal(rMpSlash.status, 301);
  assert.equal(rMpSlash.headers.get("Location"), "https://mpcheck.uk/mp/1427?ref=test");

  const rMpIndex = await worker.fetch(new Request("https://mpcheck.uk/mp/1427/index.html?ref=test"), mockEnv);
  assert.equal(rMpIndex.status, 301);
  assert.equal(rMpIndex.headers.get("Location"), "https://mpcheck.uk/mp/1427?ref=test");

  const rMp = await worker.fetch(new Request("https://mpcheck.uk/mp/1427"), mockEnv);
  assert.equal(rMp.status, 200);
  const mpHtml = await rMp.text();
  assert.ok(mpHtml.includes('id="sec-mp-contact"'));
  assert.ok(mpHtml.includes('id="profileComparisonSummary"'));

  const homeBody = fs.readFileSync(path.join(pubDir, "index.html"), "utf8");

  // Verify every URL in sitemap.xml returns 200, self-referencing canonical, non-homepage body, and is indexable
  const sitemapXml = fs.readFileSync(path.join(pubDir, "sitemap.xml"), "utf8");
  const urls = Array.from(sitemapXml.matchAll(/<loc>(.*?)<\/loc>/g)).map((m) => m[1]);
  assert.equal(urls.length, 668);
  for (const u of urls) {
    const isXml = u.endsWith(".xml");
    const resp = await worker.fetch(
      new Request(u, { headers: { Accept: isXml ? "application/rss+xml" : "text/html" } }),
      mockEnv
    );
    assert.equal(resp.status, 200, `Expected 200 for sitemap URL ${u}`);
    const xRobots = (resp.headers.get("X-Robots-Tag") || "").toLowerCase();
    assert.ok(!xRobots.includes("noindex"), `Unexpected noindex header on ${u}`);
    if (!isXml && (resp.headers.get("Content-Type") || "").includes("text/html")) {
      const body = await resp.text();
      assert.ok(!/<meta[^>]+name=["']robots["'][^>]*noindex/i.test(body), `Unexpected noindex meta on ${u}`);
      const canMatch = body.match(/<link\s+rel=["']canonical["']\s+href=["']([^"']+)["']/i);
      assert.equal(canMatch?.[1], u, `Canonical mismatch on ${u}`);
      if (new URL(u).pathname !== "/") {
        assert.notEqual(body, homeBody, `Sitemap URL ${u} returned homepage shell`);
      }
    }
  }
});

function findWranglerCli() {
  const localAppData = process.env.LOCALAPPDATA || "";
  const npxCache = path.join(localAppData, "npm-cache", "_npx");
  if (fs.existsSync(npxCache)) {
    for (const entry of fs.readdirSync(npxCache)) {
      const candidate = path.join(npxCache, entry, "node_modules", "wrangler", "bin", "wrangler.js");
      if (fs.existsSync(candidate)) return candidate;
    }
  }
  return null;
}

test("v2.7.1 Wrangler local dev production-assets integration test", { timeout: 60000 }, async (t) => {
  const wranglerJs = findWranglerCli();
  if (!wranglerJs) {
    t.skip("wrangler CLI not found in local npx cache");
    return;
  }

  const port = 18787 + Math.floor(Math.random() * 1000);
  const baseUrl = `http://127.0.0.1:${port}`;
  const proc = spawn(
    process.execPath,
    [wranglerJs, "dev", "--local", "--port", String(port), "--inspector-port", "0"],
    { cwd: ROOT, stdio: ["ignore", "pipe", "pipe"] }
  );

  let logs = "";
  proc.stdout.on("data", (d) => {
    logs += d.toString();
  });
  proc.stderr.on("data", (d) => {
    logs += d.toString();
  });

  try {
    // Wait until local server responds
    let ready = false;
    for (let i = 0; i < 60; i += 1) {
      if (proc.exitCode !== null) break;
      try {
        const probe = await fetch(`${baseUrl}/`, { redirect: "manual" });
        if (probe.status === 200) {
          ready = true;
          break;
        }
      } catch {
        // still starting
      }
      await new Promise((r) => setTimeout(r, 500));
    }
    assert.ok(ready, `wrangler dev failed to start:\n${logs}`);

    const homeResp = await fetch(`${baseUrl}/`, { redirect: "manual" });
    assert.equal(homeResp.status, 200);
    const homeBody = await homeResp.text();

    const dirRedir = await fetch(`${baseUrl}/directory`, { redirect: "manual" });
    assert.equal(dirRedir.status, 301);
    assert.equal(dirRedir.headers.get("location"), `${baseUrl}/directory/`);

    for (const [p, expectedCanon] of [
      ["/directory/", "https://mpcheck.uk/directory/"],
      ["/directory/party/labour/", "https://mpcheck.uk/directory/party/labour/"],
      ["/directory/band/london/", "https://mpcheck.uk/directory/band/london/"],
      ["/mp/1427", "https://mpcheck.uk/mp/1427"],
    ]) {
      const resp = await fetch(`${baseUrl}${p}`, { redirect: "manual" });
      assert.equal(resp.status, 200, `Expected 200 for ${p}`);
      const html = await resp.text();
      assert.notEqual(html, homeBody, `${p} must not return homepage shell`);
      assert.ok(html.includes(`<link rel="canonical" href="${expectedCanon}"`), `Missing canonical ${expectedCanon} on ${p}`);
      assert.equal((html.match(/<h1\b/g) || []).length, 1, `Expected single <h1> on ${p}`);
    }

    const mpSlash = await fetch(`${baseUrl}/mp/1427/?ref=test`, { redirect: "manual" });
    assert.equal(mpSlash.status, 301);
    assert.equal(mpSlash.headers.get("location"), `${baseUrl}/mp/1427?ref=test`);

    const mpIdx = await fetch(`${baseUrl}/mp/1427/index.html?ref=test`, { redirect: "manual" });
    assert.equal(mpIdx.status, 301);
    assert.equal(mpIdx.headers.get("location"), `${baseUrl}/mp/1427?ref=test`);

    const mpFeed = await fetch(`${baseUrl}/mp/1427/feed.xml?format=xml`, { redirect: "manual" });
    assert.equal(mpFeed.status, 200);
    assert.match(mpFeed.headers.get("content-type") || "", /application\/rss\+xml/);

    const mpOg = await fetch(`${baseUrl}/mp/1427/og.png`, { redirect: "manual" });
    assert.equal(mpOg.status, 200);
    assert.equal(mpOg.headers.get("content-type"), "image/png");
  } finally {
    proc.kill("SIGTERM");
  }
});

test("Initial /#compare route hint prevents Browse MPs flash before data loads", async () => {
  const indexHtml = fs.readFileSync(path.join(ROOT, "public", "index.html"), "utf8");
  const hintMatch = indexHtml.match(/<script id="initialRouteHint">([\s\S]*?)<\/script>/);
  assert.ok(hintMatch, "Missing #initialRouteHint inline script in public/index.html");

  for (const [hash, pathname, expected] of [
    ["#compare", "/", "compare"],
    ["#compare=1427,4597", "/", "compare"],
    ["#contact", "/", "contact"],
    ["#methodology", "/", "methodology"],
    ["", "/mp/1427", "profile"],
    ["", "/", null],
  ]) {
    const attrs = new Map();
    const ctx = {
      window: { location: { hash, pathname } },
      document: {
        documentElement: {
          setAttribute: (k, v) => attrs.set(k, v),
        },
      },
    };
    vm.runInNewContext(hintMatch[1], ctx);
    assert.equal(attrs.get("data-initial-view") ?? null, expected, `Failed for hash=${hash} pathname=${pathname}`);
  }

  const stylesCss = fs.readFileSync(path.join(ROOT, "public", "styles.css"), "utf8");
  assert.ok(stylesCss.includes("html[data-initial-view] #view-directory"));
  assert.ok(stylesCss.includes('html[data-initial-view="compare"] #view-compare'));

  // Verify app.js switches view-compare before fetch() resolves
  const compareSection = { id: "view-compare", hidden: true };
  const dirSection = { id: "view-directory", hidden: false };
  const dummyEl = () => ({
    hidden: false,
    disabled: false,
    open: false,
    value: "",
    textContent: "",
    innerHTML: "",
    options: [],
    dataset: {},
    style: {},
    classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
    setAttribute() {},
    removeAttribute() {},
    addEventListener() {},
    querySelector: () => null,
    querySelectorAll: () => [],
  });
  const elMap = new Map([
    ["view-compare", compareSection],
    ["view-directory", dirSection],
  ]);
  const compareNavBtn = {
    dataset: { view: "compare" },
    attrs: new Map(),
    setAttribute(k, v) { this.attrs.set(k, v); },
    removeAttribute(k) { this.attrs.delete(k); },
    addEventListener() {},
  };
  const dirNavBtn = {
    dataset: { view: "directory" },
    attrs: new Map([["aria-current", "page"]]),
    setAttribute(k, v) { this.attrs.set(k, v); },
    removeAttribute(k) { this.attrs.delete(k); },
    addEventListener() {},
  };

  const fetchResolvers = [];
  let domReadyCb;
  const ctx = {
    window: {
      location: { pathname: "/", search: "", hash: "#compare" },
      matchMedia: () => ({ matches: false }),
      addEventListener() {},
      scrollTo() {},
    },
    document: {
      documentElement: {
        setAttribute() {},
        getAttribute: () => "light",
        removeAttribute() {},
      },
      title: "MPCheckUK",
      getElementById(id) {
        if (!elMap.has(id)) elMap.set(id, dummyEl());
        return elMap.get(id);
      },
      querySelector: () => null,
      querySelectorAll: (sel) => (sel === ".nav-btn[data-view]" ? [dirNavBtn, compareNavBtn] : []),
      addEventListener(evt, cb) {
        if (evt === "DOMContentLoaded") domReadyCb = cb;
      },
    },
    MPCheckTemplates: tpl,
    history: { replaceState() {}, pushState() {} },
    localStorage: { getItem: () => "light", setItem() {} },
    navigator: {},
    fetch: () => new Promise((res) => { fetchResolvers.push(res); }),
    URLSearchParams,
    Intl,
    Map,
    Set,
    Date,
    setTimeout,
    clearTimeout,
    requestAnimationFrame: (fn) => fn(),
  };

  vm.runInNewContext(fs.readFileSync(path.join(ROOT, "public", "app.js"), "utf8"), ctx);
  const initPromise = domReadyCb();

  // Immediately before fetch resolves, #view-directory is hidden and #view-compare is visible
  assert.equal(dirSection.hidden, true, "#view-directory must be hidden immediately for /#compare");
  assert.equal(compareSection.hidden, false, "#view-compare must be visible immediately for /#compare");
  assert.equal(compareNavBtn.attrs.get("aria-current"), "page");
  assert.equal(dirNavBtn.attrs.has("aria-current"), false);

  for (const res of fetchResolvers) res({ ok: false, status: 500 });
  await initPromise;
});

test("Clicking leader cards, directory MP cards, and View MP Profile links opens MP profile without throwing", async () => {
  const speakerMp = {
    member_id: 467,
    name: "Sir Lindsay Hoyle",
    party: "Speaker",
    constituency: "Chorley",
    distance_from_westminster_miles: 185,
    thumbnail_url: "",
    salary: { salary_year: "2025-26", base_salary_gbp: 98599, additional_salary_gbp: 75000, is_standard_default: false },
    edge_cases: { current_seat_start_date: "1997-05-01", eligible_for_peer_comparison: false, is_speaker_or_deputy: true },
    comparison: {
      comparison_category: "Not enough data to compare",
      assigned_band_label: null,
      primary_band_candidate: "100–250 Miles",
      percentile_rank: null,
      peer_group_stats: null,
      note: "Speaker or Deputy Speaker (separate parliamentary office arrangements; excluded from standard MP peer comparison)",
    },
    expenses: {
      primary_year: "2025-26",
      primary_year_summary: { financial_year: "2025-26", discretionary_gbp: 20000, staffing_gbp: 150000, demand_led_gbp: 0, claim_count: 5, in_office: true, is_complete_year: true },
      multi_year: [{ financial_year: "2025-26", discretionary_gbp: 20000, staffing_gbp: 150000, demand_led_gbp: 0, claim_count: 5, in_office: true, is_complete_year: true }],
      one_off_drivers: [],
    },
    interests: { total_declared_gbp: 0, entry_count_counted: 0, register_period: "2024-26", items: [] },
    activity_summary: { divisions_participated: 0, eligible_divisions: 0, written_questions_total: 0, active_committee_count: 0 },
    committee_memberships: [],
    votes: [],
    source_links: { parliament_profile: "https://members.parliament.uk/member/467", financial_interests: "https://members.parliament.uk/member/467/registeredinterests" },
  };
  const gridMp = {
    ...speakerMp,
    member_id: 5142,
    name: "Abtisam Mohamed",
    party: "Labour",
    constituency: "Sheffield Central",
    edge_cases: { current_seat_start_date: "2024-07-04", eligible_for_peer_comparison: true, is_speaker_or_deputy: false },
    comparison: {
      comparison_category: "Within interquartile range",
      assigned_band_label: "100–250 Miles",
      primary_band_candidate: "100–250 Miles",
      percentile_rank: 67,
      peer_group_stats: { peer_count: 100, q25_gbp: 20000, median_gbp: 25000, q75_gbp: 30000, iqr_gbp: 10000, min_gbp: 5000, max_gbp: 45000, p90_gbp: 38000 },
    },
  };

  // Verify Speaker leader card markup
  const speakerCardHtml = tpl.renderLeaderCardHtml(speakerMp);
  assert.ok(speakerCardHtml.includes("Speaker of the House"));
  assert.ok(speakerCardHtml.includes("party-speaker"));
  assert.ok(speakerCardHtml.includes("Speaker (excluded)"));
  assert.ok(speakerCardHtml.includes('href="/mp/467"'));

  const listeners = new Map();
  const makeSimpleEl = (id) => {
    const el = {
      id,
      hidden: id === "view-profile",
      disabled: false,
      open: false,
      value: "All",
      textContent: "",
      innerHTML: "",
      options: [],
      dataset: {},
      style: {},
      classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
      setAttribute() {},
      removeAttribute() {},
      querySelector: () => null,
      querySelectorAll: () => [],
      addEventListener(evt, fn) {
        if (!listeners.has(id)) listeners.set(id, new Map());
        listeners.get(id).set(evt, fn);
      },
    };
    return el;
  };
  const elMap = new Map();
  const getEl = (id) => {
    if (!elMap.has(id)) elMap.set(id, makeSimpleEl(id));
    return elMap.get(id);
  };

  let domReadyCb;
  const ctx = {
    window: {
      location: { pathname: "/", search: "", hash: "" },
      MPCheckTemplates: tpl,
      matchMedia: () => ({ matches: false }),
      addEventListener() {},
      scrollTo() {},
    },
    document: {
      documentElement: { setAttribute() {}, getAttribute: () => "light", removeAttribute() {} },
      title: "MPCheckUK",
      getElementById: getEl,
      querySelector: () => null,
      querySelectorAll: () => [],
      addEventListener(evt, cb) {
        if (evt === "DOMContentLoaded") domReadyCb = cb;
      },
    },
    MPCheckTemplates: tpl,
    history: { replaceState() {}, pushState() {} },
    localStorage: { getItem: () => "light", setItem() {} },
    navigator: {},
    fetch: async (url) => ({
      ok: true,
      status: 200,
      json: async () =>
        url.includes("mps.json")
          ? {
              metadata: {
                generated_at: "2026-12-15T14:00:00Z",
                financial_years: ["2023-24", "2024-25", "2025-26", "2026-27"],
                mp_count: 2,
                claim_count: 10,
                interest_count: 0,
                activity_division_count_since_2024: 682,
              },
              mps: [speakerMp, gridMp],
            }
          : { featured_officeholders: [{ member_id: 467 }] },
    }),
    URLSearchParams,
    Intl,
    Map,
    Set,
    Date,
    setTimeout,
    clearTimeout,
    requestAnimationFrame: (fn) => fn(),
  };

  vm.runInNewContext(fs.readFileSync(path.join(ROOT, "public", "app.js"), "utf8"), ctx);
  await domReadyCb();

  const leadersClick = listeners.get("featuredLeadersGrid")?.get("click");
  const mpGridClick = listeners.get("mpGrid")?.get("click");
  assert.ok(leadersClick, "featuredLeadersGrid click listener must be bound");
  assert.ok(mpGridClick, "mpGrid click listener must be bound");

  // 1. Click "View MP Profile ->" link inside featuredLeadersGrid
  let prevented = false;
  leadersClick({
    preventDefault() { prevented = true; },
    target: {
      closest(sel) {
        if (sel === ".card-profile-link") return { dataset: { memberId: "467" } };
        return null;
      },
    },
  });
  assert.equal(prevented, true);
  assert.equal(getEl("view-profile").hidden, false);
  assert.ok(getEl("profileContainer").innerHTML.includes("Sir Lindsay Hoyle"));

  // 2. Click leader card body
  getEl("view-profile").hidden = true;
  leadersClick({
    preventDefault() {},
    target: {
      closest(sel) {
        if (sel === ".leader-card") return { dataset: { memberId: "467" } };
        return null;
      },
    },
  });
  assert.equal(getEl("view-profile").hidden, false);

  // 3. Click main-grid MP card (#5142) and its View MP Profile link
  getEl("view-profile").hidden = true;
  mpGridClick({
    preventDefault() {},
    target: {
      closest(sel) {
        if (sel === ".mp-card") return { dataset: { memberId: "5142" } };
        return null;
      },
    },
  });
  assert.equal(getEl("view-profile").hidden, false);
  assert.ok(getEl("profileContainer").innerHTML.includes("Abtisam Mohamed"));

  getEl("view-profile").hidden = true;
  let gridLinkPrevented = false;
  mpGridClick({
    preventDefault() { gridLinkPrevented = true; },
    target: {
      closest(sel) {
        if (sel === ".card-profile-link") return { dataset: { memberId: "5142" } };
        return null;
      },
    },
  });
  assert.equal(gridLinkPrevented, true);
  assert.equal(getEl("view-profile").hidden, false);
});

test("v2.8 Shareable /#compare=1427,4597 routing, invalid-ID fallback, and default OG PNG", async () => {
  const { renderDefaultOgPng } = await import(pathToFileURL(path.join(ROOT, "scripts", "render_og.mjs")).href);
  const defOg = renderDefaultOgPng({ mp_count: 650, ipsa_period: "2023–27" });
  assert.equal(defOg.width, 1200);
  assert.equal(defOg.height, 630);
  assert.equal(defOg.png.slice(0, 8).toString("hex"), "89504e470d0a1a0a");

  const mpA = {
    member_id: 1427,
    name: "Andy Burnham",
    party: "Labour (Co-op)",
    constituency: "Makerfield",
    earliest_commons_start_date: "2001-06-07",
    salary: { salary_year: "2025-26", base_salary_gbp: 98599 },
    edge_cases: {},
    comparison: { comparison_category: "Not enough data to compare" },
    expenses: { primary_year: "2025-26", primary_year_summary: { discretionary_gbp: 0, staffing_gbp: 0, demand_led_gbp: 0 }, multi_year: [] },
    interests: { total_declared_gbp: 0, entry_count_counted: 0 },
  };
  const mpB = { ...mpA, member_id: 4597, name: "Mrs Kemi Badenoch", party: "Conservative", constituency: "North West Essex" };

  const elMap = new Map();
  const makeEl = (id) => ({
    id,
    hidden: id !== "view-directory",
    disabled: false,
    open: false,
    value: "",
    textContent: "",
    innerHTML: "",
    options: [],
    dataset: {},
    style: {},
    classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
    setAttribute() {},
    removeAttribute() {},
    querySelector: () => null,
    querySelectorAll: () => [],
    addEventListener() {},
  });
  const getEl = (id) => {
    if (!elMap.has(id)) elMap.set(id, makeEl(id));
    return elMap.get(id);
  };

  let domReadyCb;
  let replacedUrl = "";
  const ctx = {
    window: {
      location: { pathname: "/", search: "", hash: "#compare=1427,4597" },
      MPCheckTemplates: tpl,
      matchMedia: () => ({ matches: false }),
      addEventListener() {},
      scrollTo() {},
    },
    document: {
      documentElement: { setAttribute() {}, getAttribute: () => "light", removeAttribute() {} },
      title: "MPCheckUK",
      getElementById: getEl,
      querySelector: () => null,
      querySelectorAll: () => [],
      addEventListener(evt, cb) {
        if (evt === "DOMContentLoaded") domReadyCb = cb;
      },
    },
    history: {
      replaceState(_s, _t, url) { replacedUrl = url; },
      pushState() {},
    },
    localStorage: { getItem: () => "light", setItem() {} },
    navigator: { clipboard: { writeText: async () => {} } },
    fetch: async (url) => ({
      ok: true,
      status: 200,
      json: async () =>
        url.includes("mps.json")
          ? {
              metadata: {
                generated_at: "2026-12-15T14:00:00Z",
                financial_years: ["2023-24", "2024-25", "2025-26", "2026-27"],
                mp_count: 2,
                claim_count: 10,
                interest_count: 0,
              },
              mps: [mpA, mpB],
            }
          : { featured_officeholders: [] },
    }),
    URLSearchParams,
    Intl,
    Map,
    Set,
    Date,
    setTimeout,
    clearTimeout,
    requestAnimationFrame: (fn) => fn(),
  };

  vm.runInNewContext(fs.readFileSync(path.join(ROOT, "public", "app.js"), "utf8"), ctx);
  await domReadyCb();

  assert.equal(getEl("view-compare").hidden, false);
  assert.equal(getEl("compareSelectA").value, "1427");
  assert.equal(getEl("compareSelectB").value, "4597");
  assert.ok(getEl("compareResult").innerHTML.includes("Andy Burnham"));
  assert.ok(getEl("compareResult").innerHTML.includes("Mrs Kemi Badenoch"));

  // Unknown ID falls back to default pair and shows toast
  ctx.window.location.hash = "#compare=999999,4597";
  let popstateCb;
  // Re-run with unknown ID hash at init
  vm.runInNewContext(fs.readFileSync(path.join(ROOT, "public", "app.js"), "utf8"), ctx);
  await domReadyCb();
  assert.ok(getEl("toast").textContent.includes("not found"));
  assert.equal(replacedUrl, "/#compare=1427,4597");
});

test("Every party in mps.json maps to a styled .party-* pill in styles.css (including Restore Britain)", () => {
  const mps = JSON.parse(fs.readFileSync(path.join(ROOT, "public", "data", "mps.json"), "utf8")).mps;
  const css = fs.readFileSync(path.join(ROOT, "public", "styles.css"), "utf8");
  assert.equal(tpl.getPartySlug("Restore Britain"), "restore");
  for (const party of new Set(mps.map((m) => m.party))) {
    const slug = tpl.getPartySlug(party);
    assert.ok(css.includes(`.party-${slug}`), `Missing .party-${slug} CSS rule for party "${party}"`);
  }
});

test("v2.9 Interest category breakdown sums to total_declared_gbp and £0.00 cards stay compact", () => {
  const mps = JSON.parse(fs.readFileSync(path.join(ROOT, "public", "data", "mps.json"), "utf8")).mps;
  let checkedNonZero = false;
  let checkedZero = false;

  for (const m of mps) {
    const total = Number(m.interests?.total_declared_gbp || 0);
    const breakdown = tpl.getInterestCategoryBreakdown(m.interests);
    if (total === 0) {
      assert.equal(breakdown.length, 0);
      if (!checkedZero) {
        const html = tpl.renderMpCardHtml(m);
        assert.equal(html.includes("card-interest-breakdown"), false);
        checkedZero = true;
      }
    } else {
      const summed = Math.round(breakdown.reduce((acc, it) => acc + it.amount_gbp, 0) * 100) / 100;
      assert.equal(summed, Math.round(total * 100) / 100, `Sum mismatch for MP #${m.member_id}`);
      for (const it of breakdown) {
        assert.ok(it.amount_gbp > 0, "Zero sub-lines should be hidden");
      }
      if (!checkedNonZero) {
        const html = tpl.renderMpCardHtml(m);
        assert.ok(html.includes("card-interest-breakdown"));
        assert.ok(!html.includes(": £0.00"));
        checkedNonZero = true;
      }
    }
  }
  assert.ok(checkedNonZero && checkedZero);
});

test("v2.10 Trajectory SVG, partial-year YoY suppression for 2024 intake, and setup context", () => {
  const baseMeta = {
    generated_at: "2026-12-20T04:00:00Z",
    financial_years: ["2023-24", "2024-25", "2025-26", "2026-27"],
  };
  const intakeMp = {
    member_id: 9901,
    name: "Jane Doe",
    party: "Labour",
    constituency: "Test North",
    distance_from_westminster_miles: 120,
    earliest_commons_start_date: "2024-07-04",
    constituency_changed_2024: false,
    edge_cases: { is_2024_intake: true, in_office_primary_fy: true },
    salary: { salary_year: "2025-26", base_salary_gbp: 93904, additional_salary_gbp: 0 },
    expenses: {
      primary_year: "2025-26",
      primary_year_summary: { financial_year: "2025-26", is_complete_year: true, discretionary_gbp: 48000, staffing_gbp: 150000, demand_led_gbp: 0, setup_spend_gbp: 4200, claim_count: 50, in_office: true },
      multi_year: [
        { financial_year: "2026-27", is_complete_year: false, discretionary_gbp: 12000, staffing_gbp: 40000, demand_led_gbp: 0, setup_spend_gbp: 0, claim_count: 10, in_office: true },
        { financial_year: "2025-26", is_complete_year: true, discretionary_gbp: 48000, staffing_gbp: 150000, demand_led_gbp: 0, setup_spend_gbp: 4200, claim_count: 50, in_office: true },
        { financial_year: "2024-25", is_complete_year: true, discretionary_gbp: 32000, staffing_gbp: 100000, demand_led_gbp: 0, setup_spend_gbp: 6500, claim_count: 35, in_office: true },
        { financial_year: "2023-24", is_complete_year: true, discretionary_gbp: 0, staffing_gbp: 0, demand_led_gbp: 0, setup_spend_gbp: 0, claim_count: 0, in_office: false },
      ],
      yoy_trend_2024_25_to_2025_26: { change_gbp: 16000, change_pct: 50.0, is_full_year_baseline: false },
      one_off_drivers: [],
    },
    comparison: { comparison_category: "Within interquartile range", assigned_band_label: "100–250 Miles", percentile_rank: 52 },
    interests: { total_declared_gbp: 0, entry_count_counted: 0, items: [], register_period: "2024-26" },
    emissions: { total_tonnes_co2e: 0, flight_count: 0, methodology_label: "DEFRA" },
    contact: {},
    source_links: {},
  };
  const intakeHtml = tpl.renderProfileBodyHtml(intakeMp, baseMeta, { isStaticPrerender: true }).html;
  assert.ok(intakeHtml.includes("trend-svg"));
  assert.ok(intakeHtml.includes("trend-bar-ytd"));
  assert.ok(intakeHtml.includes("2026-27 YTD"));
  assert.ok(intakeHtml.includes("Partial baseline year (elected Jul 2024)"));
  assert.ok(intakeHtml.includes("2024 Intake Setup vs. Ongoing Operational Spend"));
  assert.ok(intakeHtml.includes("2024 intake (first term)"));
  assert.equal(intakeHtml.includes("2024-25 → 2025-26:"), false);

  const returningMp = {
    ...intakeMp,
    member_id: 9902,
    earliest_commons_start_date: "2019-12-12",
    constituency_changed_2024: true,
    edge_cases: { is_2024_intake: false, in_office_primary_fy: true },
    expenses: {
      ...intakeMp.expenses,
      yoy_trend_2024_25_to_2025_26: { change_gbp: 4000, change_pct: 10.0, is_full_year_baseline: true },
    },
  };
  const retHtml = tpl.renderProfileBodyHtml(returningMp, baseMeta, { isStaticPrerender: true }).html;
  assert.ok(retHtml.includes("2024-25 → 2025-26: +10.0% (+£4,000.00)"));
  assert.ok(retHtml.includes("2024 constituency change"));
  assert.equal(retHtml.includes("Partial baseline year"), false);

  const returningAfterGapMp = {
    ...intakeMp,
    member_id: 9903,
    earliest_commons_start_date: "2010-05-06",
    constituency_changed_2024: true,
    edge_cases: { is_2024_intake: false, in_office_primary_fy: true },
    expenses: {
      ...intakeMp.expenses,
      multi_year: intakeMp.expenses.multi_year.map((y) =>
        y.financial_year === "2024-25" ? { ...y, days_in_office: 271 } : y
      ),
      yoy_trend_2024_25_to_2025_26: { change_gbp: 20000, change_pct: 127.2, is_full_year_baseline: false },
    },
  };
  const gapHtml = tpl.renderProfileBodyHtml(returningAfterGapMp, baseMeta, { isStaticPrerender: true }).html;
  assert.ok(gapHtml.includes("Partial baseline year (271 days in 2024-25)"));
  assert.equal(gapHtml.includes("2024-25 → 2025-26:"), false);

  const negSetupMp = {
    ...returningMp,
    member_id: 9904,
    expenses: {
      ...returningMp.expenses,
      multi_year: returningMp.expenses.multi_year.map((y) =>
        y.financial_year === "2025-26" ? { ...y, setup_spend_gbp: -73.94 } : y
      ),
    },
  };
  const negSetupHtml = tpl.renderProfileBodyHtml(negSetupMp, baseMeta, { isStaticPrerender: true }).html;
  assert.ok(negSetupHtml.includes("-£73.94"));
  assert.ok(negSetupHtml.includes("(net of credit/refund)"));
});

test("intake2024 advanced filter filters MPs, updates badge, and resets cleanly", async () => {
  const mps = JSON.parse(fs.readFileSync(path.join(ROOT, "public", "data", "mps.json"), "utf8")).mps;
  const mpIntake = mps.find((m) => m.edge_cases?.is_2024_intake);
  const mpIncumbent = mps.find((m) => !m.edge_cases?.is_2024_intake && m.edge_cases?.eligible_for_peer_comparison);
  assert.ok(mpIntake && mpIncumbent);

  const elMap = new Map();
  const makeEl = (id) => ({
    id,
    hidden: false,
    open: false,
    value: "",
    textContent: "",
    innerHTML: "",
    options: [],
    dataset: {},
    style: {},
    classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
    attrs: {},
    listeners: {},
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return this.attrs[k]; },
    removeAttribute(k) { delete this.attrs[k]; },
    querySelector: () => null,
    querySelectorAll: () => [],
    addEventListener(evt, cb) { this.listeners[evt] = cb; },
  });
  const getEl = (id) => {
    if (!elMap.has(id)) elMap.set(id, makeEl(id));
    return elMap.get(id);
  };
  const intakeBtn = makeEl("intakeBtn");
  intakeBtn.dataset.advFilter = "intake2024";

  let domReadyCb;
  const ctx = {
    window: {
      location: { pathname: "/", search: "?intake_2024=1", hash: "" },
      MPCheckTemplates: tpl,
      matchMedia: () => ({ matches: false }),
      addEventListener() {},
      scrollTo() {},
    },
    document: {
      documentElement: { setAttribute() {}, getAttribute: () => "light", removeAttribute() {} },
      title: "MPCheckUK",
      getElementById: getEl,
      querySelector: () => null,
      querySelectorAll(sel) {
        if (sel === ".adv-filter-toggle[data-adv-filter]") return [intakeBtn];
        return [];
      },
      addEventListener(evt, cb) {
        if (evt === "DOMContentLoaded") domReadyCb = cb;
      },
    },
    history: { replaceState() {}, pushState() {} },
    localStorage: { getItem: () => "light", setItem() {} },
    navigator: { clipboard: { writeText: async () => {} } },
    fetch: async (url) => ({
      ok: true,
      status: 200,
      json: async () =>
        url.includes("mps.json")
          ? {
              metadata: {
                generated_at: "2026-12-20T04:00:00Z",
                financial_years: ["2023-24", "2024-25", "2025-26", "2026-27"],
                mp_count: 2,
                claim_count: 10,
                interest_count: 0,
              },
              mps: [mpIntake, mpIncumbent],
            }
          : { featured_officeholders: [] },
    }),
    URLSearchParams,
    Intl,
    Map,
    Set,
    Date,
    setTimeout,
    clearTimeout,
    requestAnimationFrame: (fn) => fn(),
  };

  vm.runInNewContext(fs.readFileSync(path.join(ROOT, "public", "app.js"), "utf8"), ctx);
  await domReadyCb();

  assert.equal(getEl("advancedFiltersBadge").textContent, "1");
  assert.equal(getEl("advancedFiltersBadge").hidden, false);
  assert.equal(intakeBtn.getAttribute("aria-pressed"), "true");
  assert.ok(getEl("mpGrid").innerHTML.includes(`data-member-id="${mpIntake.member_id}"`));
  assert.equal(getEl("mpGrid").innerHTML.includes(`data-member-id="${mpIncumbent.member_id}"`), false);

  getEl("resetFiltersBtn").listeners.click();
  assert.equal(getEl("advancedFiltersBadge").textContent, "0");
  assert.equal(getEl("advancedFiltersBadge").hidden, true);
  assert.equal(intakeBtn.getAttribute("aria-pressed"), "false");
  assert.ok(getEl("mpGrid").innerHTML.includes(`data-member-id="${mpIntake.member_id}"`));
  assert.ok(getEl("mpGrid").innerHTML.includes(`data-member-id="${mpIncumbent.member_id}"`));
});

test("buildDirectoryCountHtml formats unfiltered, filtered, and zero-match counts with info-tip button", () => {
  const unfiltered = tpl.buildDirectoryCountHtml(1, 9, 650, 650, 633);
  assert.ok(unfiltered.includes("Showing 1–9 of 650 sitting MPs · 633 included in peer comparisons"));
  assert.ok(unfiltered.includes('class="info-tip-btn"'));
  assert.ok(unfiltered.includes('aria-label="Explain Peer comparison eligibility"'));

  const filtered = tpl.buildDirectoryCountHtml(1, 9, 42, 650, 633);
  assert.ok(filtered.includes("Showing 1–9 of 42 matching MPs (650 sitting · 633 in peer comparisons"));
  assert.ok(filtered.includes('class="info-tip-btn"'));

  const zero = tpl.buildDirectoryCountHtml(0, 0, 0, 650, 633);
  assert.ok(zero.includes("Showing 0 of 650 sitting MPs · 633 included in peer comparisons"));
  assert.ok(zero.includes('class="info-tip-btn"'));

  const synthetic = tpl.buildDirectoryCountHtml(1, 2, 2, 2, 1);
  assert.ok(synthetic.includes("Showing 1–2 of 2 sitting MPs · 1 included in peer comparisons"));
  assert.ok(!synthetic.includes("650"));
  assert.ok(!synthetic.includes("633"));
});

test("renderPercentileBarHtml shows helper note only on comparable MPs when showHelperNote=true", () => {
  const comparableMp = {
    member_id: 4597,
    name: "Comparable Test",
    party: "Conservative",
    constituency: "Seat A",
    comparison: {
      comparison_category: "Within interquartile range",
      percentile_rank: 52,
      assigned_band_label: "London",
      peer_group_stats: { min_gbp: 10000, median_gbp: 20000, max_gbp: 30000 },
    },
    edge_cases: {},
  };
  const excludedMp = {
    member_id: 467,
    name: "Speaker Test",
    party: "Speaker",
    constituency: "Seat B",
    comparison: { comparison_category: "Not enough data to compare" },
    edge_cases: { is_speaker_or_deputy: true },
  };
  const unstableMp = {
    member_id: 999,
    name: "Unstable Test",
    party: "Labour",
    constituency: "Seat C",
    comparison: {
      comparison_category: "Within interquartile range",
      percentile_rank: 50,
      comparison_stability: "Unstable",
    },
    edge_cases: {},
  };

  const withNote = tpl.renderPercentileBarHtml(comparableMp, true, true);
  assert.ok(withNote.includes("pct-helper-note"));
  assert.ok(withNote.includes("do not by themselves indicate wrongdoing"));

  const withoutNote = tpl.renderPercentileBarHtml(comparableMp, true);
  assert.ok(!withoutNote.includes("pct-helper-note"));

  assert.ok(!tpl.renderPercentileBarHtml(excludedMp, false, true).includes("pct-helper-note"));
  assert.ok(!tpl.renderPercentileBarHtml(unstableMp, false, true).includes("pct-helper-note"));

  const cardHtml = tpl.renderMpCardHtml(comparableMp);
  assert.ok(!cardHtml.includes("pct-helper-note"));
});
