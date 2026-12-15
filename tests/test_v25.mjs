import assert from "node:assert/strict";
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

test("Next Sync UTC table-driven boundary cases", () => {
  const cases = [
    ["2026-12-13T12:00:00Z", "1 Jan 2027"],
    ["2026-12-31T23:59:59Z", "1 Jan 2027"],
    ["2027-01-01T03:59:59Z", "1 Jan 2027"],
    ["2027-01-01T04:00:00Z", "1 Feb 2027"],
    ["2027-01-01", "1 Feb 2027"],
    ["2026-12-01T04:00:12Z", "1 Jan 2027"],
  ];
  for (const [input, expected] of cases) {
    const actual = tpl.formatUtcDateDMonY(tpl.computeNextScheduledSync(input));
    assert.equal(actual, expected, `Failed for snapshot=${input}`);
  }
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

  // 1. Slug redirects drop query string & unknown slugs return 404
  const rName = await worker.fetch(new Request("https://mpcheck.uk/mp/andy-burnham?utm=test"), mockEnv);
  assert.equal(rName.status, 301);
  assert.equal(rName.headers.get("Location"), "https://mpcheck.uk/mp/1427");

  const rConst = await worker.fetch(new Request("https://mpcheck.uk/constituency/Makerfield"), mockEnv);
  assert.equal(rConst.status, 301);
  assert.equal(rConst.headers.get("Location"), "https://mpcheck.uk/mp/1427");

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

  // 3. /api/v1/ CORS & security headers
  const rApi = await worker.fetch(new Request("https://mpcheck.uk/api/v1/mps.json"), mockEnv);
  assert.equal(rApi.status, 200);
  assert.equal(rApi.headers.get("Access-Control-Allow-Origin"), "*");
  assert.equal(rApi.headers.get("Content-Type"), "application/json; charset=utf-8");
  assert.equal(rApi.headers.get("X-Content-Type-Options"), "nosniff");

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
