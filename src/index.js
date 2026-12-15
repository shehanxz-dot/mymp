/**
 * MPCheckUK Cloudflare Worker — Server-Side SEO, Open Graph & JSON-LD injection for /mp/:id.
 * Static assets (/, /styles.css, /app.js, /llms.txt, /.well-known/ard.json, /data/*) are served
 * directly by Cloudflare Static Assets before this Worker runs.
 */

import slugMap from "./slug_map.json" with { type: "json" };

const SITE_ORIGIN = "https://mpcheck.uk";
let cachedSeoIndex = null;

function slugify(str) {
  return String(str ?? "")
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/['\u2018\u2019`]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

function escapeAttr(val) {
  return String(val ?? "")
    .replace(/&/g, "&amp;")
    .replace(/"/g, "&quot;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function escapeHtml(val) {
  return String(val ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function decodeXmlEntities(val) {
  return String(val ?? "")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&apos;/g, "'")
    .replace(/&#(\d+);/g, (_, dec) => String.fromCodePoint(Number(dec)))
    .replace(/&amp;/g, "&");
}

function extractXmlTag(block, tag) {
  const re = new RegExp(`<${tag}(?:\\s[^>]*)?>([\\s\\S]*?)<\\/${tag}>`, "i");
  const m = block.match(re);
  return m ? decodeXmlEntities(m[1].trim()) : "";
}

function safeHref(rawUrl, fallback = "https://mpcheck.uk/") {
  const u = String(rawUrl || "").trim();
  if (/^https?:\/\//i.test(u) || u.startsWith("/")) return u;
  return fallback;
}

function renderRssHtmlPreview(xmlText, canonicalFeedUrl, fallbackProfileUrl = `${SITE_ORIGIN}/`, fallbackTitle = "MPCheckUK Updates") {
  // Strip <item> blocks first so channel-level tags don't match item children
  const itemBlocks = [];
  const channelOnly = xmlText.replace(/<item\b[^>]*>[\s\S]*?<\/item>/gi, (match) => {
    itemBlocks.push(match);
    return "";
  });

  const channelTitle = extractXmlTag(channelOnly, "title") || fallbackTitle;
  const channelDesc = extractXmlTag(channelOnly, "description");
  const channelLink = safeHref(extractXmlTag(channelOnly, "link"), fallbackProfileUrl);
  const lastBuildDate = extractXmlTag(channelOnly, "lastBuildDate");
  const copyright =
    extractXmlTag(channelOnly, "copyright") ||
    "Contains Parliamentary information licensed under the Open Parliament Licence v3.0 and IPSA Publication Terms.";

  const itemsHtml = itemBlocks
    .map((blk) => {
      const title = extractXmlTag(blk, "title") || "Official Update";
      const link = safeHref(extractXmlTag(blk, "link"), fallbackProfileUrl);
      const pubDate = extractXmlTag(blk, "pubDate");
      const category = extractXmlTag(blk, "category");
      const desc = extractXmlTag(blk, "description");
      return `
        <article class="item-card">
          <div class="item-head">
            ${category ? `<span class="cat-pill">${escapeHtml(category)}</span>` : ""}
            <span class="pub-date">${escapeHtml(pubDate)}</span>
          </div>
          <h2 class="item-title">
            <a href="${escapeAttr(link)}" target="_blank" rel="noopener noreferrer">${escapeHtml(title)}</a>
          </h2>
          <p class="item-desc">${escapeHtml(desc)}</p>
        </article>`;
    })
    .join("\n");

  return `<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <meta name="robots" content="noindex" />
    <title>${escapeHtml(channelTitle)} (RSS Feed)</title>
    <link rel="icon" type="image/svg+xml" href="/favicon.svg" />
    <link rel="alternate" type="application/rss+xml" title="${escapeAttr(channelTitle)}" href="${escapeAttr(canonicalFeedUrl)}" />
    <style>
      :root {
        --bg-page: #0b111b;
        --bg-surface: #131c2b;
        --bg-surface-muted: #1a2538;
        --bg-header: #080e17;
        --text-primary: #f8fafc;
        --text-secondary: #cbd5e1;
        --text-muted: #94a3b8;
        --border-subtle: #2a3950;
        --border-strong: #475d7d;
        --accent-primary: #60a5fa;
        --accent-btn: #065f46;
        --accent-btn-hover: #047857;
        --notice-bg: rgba(30, 58, 138, 0.32);
        --notice-border: #3b82f6;
        --badge-bg: #1e2c42;
        --badge-border: #3b4f6e;
        --font-sans: "Inter", system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
        --font-serif: "Source Serif 4", Georgia, "Times New Roman", serif;
        --font-mono: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      }
      @media (prefers-color-scheme: light) {
        :root {
          --bg-page: #f6f7f9;
          --bg-surface: #ffffff;
          --bg-surface-muted: #f1f4f8;
          --bg-header: #12263a;
          --text-primary: #111827;
          --text-secondary: #1e293b;
          --text-muted: #334155;
          --border-subtle: #d5dce4;
          --border-strong: #94a3b8;
          --accent-primary: #1d4ed8;
          --notice-bg: #eff6ff;
          --notice-border: #93c5fd;
          --badge-bg: #eef2f7;
          --badge-border: #cbd5e1;
        }
      }
      *, *::before, *::after { box-sizing: border-box; }
      body {
        margin: 0;
        font-family: var(--font-sans);
        background: var(--bg-page);
        color: var(--text-primary);
        line-height: 1.55;
        -webkit-font-smoothing: antialiased;
      }
      .site-header {
        background: var(--bg-header);
        color: #f8fafc;
        border-bottom: 1px solid rgba(255, 255, 255, 0.12);
        padding: 1.15rem 1.25rem;
      }
      .container { max-width: 920px; margin: 0 auto; }
      .header-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 0.85rem;
      }
      .brand-kicker {
        font-size: 0.75rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #93c5fd;
        margin-bottom: 0.2rem;
      }
      h1 {
        margin: 0;
        font-family: var(--font-serif);
        font-size: 1.45rem;
        line-height: 1.25;
        color: #f8fafc;
      }
      .header-sub { margin: 0.3rem 0 0; font-size: 0.88rem; color: #cbd5e1; }
      .back-link {
        display: inline-flex;
        align-items: center;
        padding: 0.48rem 0.88rem;
        border-radius: 6px;
        border: 1px solid rgba(255, 255, 255, 0.28);
        background: rgba(255, 255, 255, 0.08);
        color: #f8fafc;
        font-size: 0.85rem;
        font-weight: 600;
        text-decoration: none;
        white-space: nowrap;
      }
      .back-link:hover { background: rgba(255, 255, 255, 0.18); }
      main { padding: 1.35rem 1.25rem 2.5rem; }
      .rss-explainer {
        padding: 1.1rem 1.2rem;
        border-radius: 10px;
        background: var(--notice-bg);
        border: 1px solid var(--notice-border);
        border-left: 4px solid var(--accent-primary);
        margin-bottom: 1.35rem;
      }
      .rss-explainer p { margin: 0 0 0.8rem; font-size: 0.92rem; color: var(--text-primary); }
      .feed-url-bar { display: flex; align-items: center; gap: 0.6rem; flex-wrap: wrap; }
      .feed-url-code {
        flex: 1;
        min-width: 220px;
        padding: 0.5rem 0.75rem;
        border-radius: 6px;
        background: var(--bg-surface);
        border: 1px solid var(--border-strong);
        font-family: var(--font-mono);
        font-size: 0.83rem;
        color: var(--text-primary);
        overflow-x: auto;
        white-space: nowrap;
      }
      .copy-btn {
        padding: 0.52rem 1rem;
        border-radius: 6px;
        border: 1px solid transparent;
        background: var(--accent-btn);
        color: #ffffff;
        font-family: var(--font-sans);
        font-size: 0.85rem;
        font-weight: 700;
        cursor: pointer;
        white-space: nowrap;
      }
      .copy-btn:hover { background: var(--accent-btn-hover); }
      .copy-btn:focus-visible, .back-link:focus-visible { outline: 2px solid #2563eb; outline-offset: 2px; }
      .feed-meta-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 0.5rem;
        margin-bottom: 0.9rem;
        font-size: 0.84rem;
        color: var(--text-muted);
      }
      .items-list { display: flex; flex-direction: column; gap: 0.85rem; }
      .item-card {
        padding: 1.05rem 1.2rem;
        border-radius: 10px;
        background: var(--bg-surface);
        border: 1px solid var(--border-subtle);
      }
      .item-head {
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 0.5rem;
        margin-bottom: 0.45rem;
      }
      .cat-pill {
        display: inline-flex;
        align-items: center;
        padding: 0.18rem 0.58rem;
        border-radius: 999px;
        background: var(--badge-bg);
        border: 1px solid var(--badge-border);
        font-size: 0.76rem;
        font-weight: 700;
        color: var(--text-primary);
      }
      .pub-date { font-family: var(--font-mono); font-size: 0.78rem; color: var(--text-muted); }
      .item-title { margin: 0 0 0.4rem; font-family: var(--font-serif); font-size: 1.08rem; line-height: 1.35; }
      .item-title a { color: var(--accent-primary); text-decoration: underline; text-underline-offset: 2px; }
      .item-desc { margin: 0; font-size: 0.9rem; color: var(--text-secondary); line-height: 1.55; }
      footer {
        margin-top: 2rem;
        padding-top: 1rem;
        border-top: 1px solid var(--border-subtle);
        font-size: 0.82rem;
        color: var(--text-muted);
      }
    </style>
  </head>
  <body>
    <header class="site-header">
      <div class="container header-row">
        <div>
          <div class="brand-kicker">MPCheckUK · Official RSS 2.0 Feed</div>
          <h1>${escapeHtml(channelTitle)}</h1>
          <p class="header-sub">${escapeHtml(channelDesc)}</p>
        </div>
        <a class="back-link" href="${escapeAttr(channelLink)}">&larr; Back to MP Profile</a>
      </div>
    </header>

    <main class="container">
      <section class="rss-explainer" aria-label="How to subscribe to this RSS feed">
        <p>
          This is an RSS feed for <strong>${escapeHtml(channelTitle)}</strong>.
          Copy this page's URL into your preferred feed reader (such as Feedly, NetNewsWire, or Inoreader) to follow official updates automatically.
        </p>
        <div class="feed-url-bar">
          <code id="feedUrlDisplay" class="feed-url-code">${escapeHtml(canonicalFeedUrl)}</code>
          <button type="button" id="copyFeedBtn" class="copy-btn" data-feed-url="${escapeAttr(canonicalFeedUrl)}">Copy Feed URL</button>
        </div>
      </section>

      <div class="feed-meta-row">
        <span><strong>${itemBlocks.length}</strong> official entries in feed</span>
        <span>Last built: <code>${escapeHtml(lastBuildDate)}</code></span>
      </div>

      <div class="items-list">
        ${itemsHtml}
      </div>

      <footer>
        ${escapeHtml(copyright)} · Zero cookies or user tracking.
      </footer>
    </main>

    <script>
      (function () {
        var btn = document.getElementById("copyFeedBtn");
        if (!btn) return;
        btn.addEventListener("click", function () {
          var urlToCopy = (btn.getAttribute("data-feed-url") || "").trim() || window.location.href;
          if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(urlToCopy).then(showCopied, legacyCopy);
          } else {
            legacyCopy();
          }
          function legacyCopy() {
            var ta = document.createElement("textarea");
            ta.value = urlToCopy;
            ta.style.position = "fixed";
            ta.style.opacity = "0";
            document.body.appendChild(ta);
            ta.select();
            try { document.execCommand("copy"); } catch (e) {}
            document.body.removeChild(ta);
            showCopied();
          }
          function showCopied() {
            btn.textContent = "Copied!";
            clearTimeout(btn._t);
            btn._t = setTimeout(function () {
              btn.textContent = "Copy Feed URL";
            }, 2000);
          }
        });
      })();
    </script>
  </body>
</html>`;
}

function formatGbpSimple(val) {
  const n = Number(val);
  if (!Number.isFinite(n)) return null;
  return `£${n.toLocaleString("en-GB", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

async function getSeoIndex(env, origin) {
  if (cachedSeoIndex) return cachedSeoIndex;
  const resp = await env.ASSETS.fetch(new Request(`${origin}/data/seo-index.json`));
  if (!resp.ok) return null;
  cachedSeoIndex = await resp.json();
  return cachedSeoIndex;
}

function buildMpMeta(mid, mp) {
  const canonicalUrl = `${SITE_ORIGIN}/mp/${mid}`;
  const title = `${mp.n} (${mp.c}) — Expenses, Interests & Voting | MPCheckUK`;

  const parts = [];
  if (mp.in_off === false) {
    parts.push("Recent entrant (not in office during 2025-26)");
  } else if (mp.disc != null) {
    const discStr = formatGbpSimple(mp.disc);
    if (discStr) {
      parts.push(`${discStr} 2025-26 discretionary IPSA expenses${mp.cat ? ` (${mp.cat})` : ""}`);
    }
  }
  if (mp.int_n > 0) {
    parts.push(`${mp.int_n} declared Register of Interests ${mp.int_n === 1 ? "entry" : "entries"}`);
  }
  if (mp.ve > 0 && mp.vp != null) {
    parts.push(`${mp.vp}/${mp.ve} Commons divisions voted`);
  }
  const summaryTail = parts.length ? `: ${parts.join("; ")}.` : ".";
  const description = `Official UK Parliament & IPSA profile for ${mp.n} (${mp.p}, ${mp.c})${summaryTail} Neutral reference under Open Parliament Licence v3.0.`;

  const jsonLd = {
    "@context": "https://schema.org",
    "@graph": [
      {
        "@type": "Person",
        "@id": `${canonicalUrl}#person`,
        name: mp.n,
        jobTitle: "Member of Parliament",
        description: `MP for ${mp.c} (${mp.p})`,
        url: mp.web || canonicalUrl,
        mainEntityOfPage: canonicalUrl,
        ...(mp.em ? { email: mp.em } : {}),
        ...(mp.tel ? { telephone: mp.tel } : {}),
        ...(mp.img ? { image: mp.img } : {}),
        memberOf: [
          { "@type": "Organization", name: mp.p },
          { "@type": "GovernmentOrganization", name: "House of Commons" },
        ],
      },
      {
        "@type": "BreadcrumbList",
        itemListElement: [
          { "@type": "ListItem", position: 1, name: "MPCheckUK", item: `${SITE_ORIGIN}/` },
          { "@type": "ListItem", position: 2, name: `${mp.n} (${mp.c})`, item: canonicalUrl },
        ],
      },
    ],
  };

  return { title, description, canonicalUrl, jsonLd };
}

async function serveRssFeedResponse(request, env, url, assetPath, canonicalFeedUrl, fallbackProfileUrl, fallbackTitle) {
  const isHead = request.method === "HEAD";
  const accept = request.headers.get("Accept") || "";
  const formatParam = (url.searchParams.get("format") || "").toLowerCase();
  const wantsHtmlPreview = accept.includes("text/html") && formatParam !== "xml";

  const assetMethod = wantsHtmlPreview ? "GET" : isHead ? "HEAD" : "GET";
  const feedResp = await env.ASSETS.fetch(new Request(`${url.origin}${assetPath}`, { method: assetMethod }));
  const ct = feedResp.headers.get("Content-Type") || "";
  if (!feedResp.ok || ct.includes("text/html")) {
    return new Response("404 Not Found — RSS feed unavailable\n", {
      status: 404,
      headers: { "Content-Type": "text/plain; charset=utf-8" },
    });
  }

  if (wantsHtmlPreview) {
    const xmlText = isHead ? "" : await feedResp.text();
    const htmlBody = isHead ? null : renderRssHtmlPreview(xmlText, canonicalFeedUrl, fallbackProfileUrl, fallbackTitle);
    return new Response(htmlBody, {
      status: 200,
      headers: {
        "Content-Type": "text/html; charset=utf-8",
        "Cache-Control": "public, max-age=3600",
        "Vary": "Accept",
      },
    });
  }

  return new Response(isHead ? null : feedResp.body, {
    status: 200,
    headers: {
      "Content-Type": "application/rss+xml; charset=utf-8",
      "Cache-Control": "public, max-age=3600",
      "Vary": "Accept",
    },
  });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    // 1. Exact static and subresource routes first
    if (url.pathname.startsWith("/api/v1/")) {
      const method = request.method === "HEAD" ? "HEAD" : "GET";
      const apiResp = await env.ASSETS.fetch(new Request(`${url.origin}${url.pathname}`, { method }));
      const ct = apiResp.headers.get("Content-Type") || "";
      if (!apiResp.ok || ct.includes("text/html")) {
        return new Response(JSON.stringify({ error: "Not Found" }), {
          status: 404,
          headers: {
            "Content-Type": "application/json; charset=utf-8",
            "Access-Control-Allow-Origin": "*",
            "X-Content-Type-Options": "nosniff",
          },
        });
      }
      return new Response(method === "HEAD" ? null : apiResp.body, {
        status: 200,
        headers: {
          "Content-Type": "application/json; charset=utf-8",
          "Access-Control-Allow-Origin": "*",
          "X-Content-Type-Options": "nosniff",
          "Cache-Control": "public, max-age=300, s-maxage=3600",
        },
      });
    }

    const mpFeedMatch = url.pathname.match(/^\/mp\/([^/]+)\/feed\.xml$/);
    if (mpFeedMatch) {
      const rawFeedId = mpFeedMatch[1];
      if (!/^\d+$/.test(rawFeedId)) {
        return new Response("404 Not Found — Invalid Parliament Member ID\n", {
          status: 404,
          headers: { "Content-Type": "text/plain; charset=utf-8" },
        });
      }
      const seoIndex = await getSeoIndex(env, url.origin);
      if (!seoIndex || !seoIndex[rawFeedId]) {
        return new Response("404 Not Found — Unknown Parliament Member ID\n", {
          status: 404,
          headers: { "Content-Type": "text/plain; charset=utf-8" },
        });
      }
      return serveRssFeedResponse(
        request,
        env,
        url,
        `/mp/${rawFeedId}/feed.xml`,
        `${SITE_ORIGIN}/mp/${rawFeedId}/feed.xml`,
        `${SITE_ORIGIN}/mp/${rawFeedId}`,
        `MP #${rawFeedId} — MPCheckUK Updates`
      );
    }

    const ogMatch = url.pathname.match(/^\/mp\/([^/]+)\/og\.png$/);
    if (ogMatch) {
      const rawOgId = ogMatch[1];
      if (!/^\d+$/.test(rawOgId)) {
        return new Response("404 Not Found — Invalid Parliament Member ID\n", {
          status: 404,
          headers: { "Content-Type": "text/plain; charset=utf-8" },
        });
      }
      const seoIndex = await getSeoIndex(env, url.origin);
      if (!seoIndex || !seoIndex[rawOgId]) {
        return new Response("404 Not Found — Unknown Parliament Member ID\n", {
          status: 404,
          headers: { "Content-Type": "text/plain; charset=utf-8" },
        });
      }
      const method = request.method === "HEAD" ? "HEAD" : "GET";
      const ogResp = await env.ASSETS.fetch(new Request(`${url.origin}/mp/${rawOgId}/og.png`, { method }));
      const ct = ogResp.headers.get("Content-Type") || "";
      if (!ogResp.ok || ct.includes("text/html")) {
        return new Response("404 Not Found — OG card unavailable\n", {
          status: 404,
          headers: { "Content-Type": "text/plain; charset=utf-8" },
        });
      }
      return new Response(method === "HEAD" ? null : ogResp.body, {
        status: 200,
        headers: {
          "Content-Type": "image/png",
          "X-Content-Type-Options": "nosniff",
          "Cache-Control": "public, max-age=86400, s-maxage=604800",
        },
      });
    }

    if (url.pathname === "/feed.xml") {
      return serveRssFeedResponse(
        request,
        env,
        url,
        "/feed.xml",
        `${SITE_ORIGIN}/feed.xml`,
        `${SITE_ORIGIN}/`,
        "MPCheckUK — All UK MPs Official Updates"
      );
    }

    const partyFeedMatch = url.pathname.match(/^\/party\/([^/]+)\/feed\.xml$/);
    if (partyFeedMatch) {
      let normPartySlug = "";
      try {
        normPartySlug = slugify(decodeURIComponent(partyFeedMatch[1]));
      } catch {
        normPartySlug = "";
      }
      if (!normPartySlug || !slugMap.party_slugs?.[normPartySlug]) {
        return new Response("404 Not Found — Unknown Parliamentary Party\n", {
          status: 404,
          headers: { "Content-Type": "text/plain; charset=utf-8" },
        });
      }
      return serveRssFeedResponse(
        request,
        env,
        url,
        `/party/${normPartySlug}/feed.xml`,
        `${SITE_ORIGIN}/party/${normPartySlug}/feed.xml`,
        `${SITE_ORIGIN}/`,
        `${slugMap.party_slugs[normPartySlug]} MPs — MPCheckUK Updates`
      );
    }

    if (url.pathname === "/methodology" || url.pathname === "/methodology/") {
      return Response.redirect(`${url.origin}/methodology.html`, 301);
    }

    if (url.pathname === "/methodology.html") {
      const method = request.method === "HEAD" ? "HEAD" : "GET";
      const methResp = await env.ASSETS.fetch(new Request(`${url.origin}/methodology.html`, { method }));
      if (!methResp.ok) {
        return new Response("404 Not Found\n", {
          status: 404,
          headers: { "Content-Type": "text/plain; charset=utf-8" },
        });
      }
      const headers = new Headers(methResp.headers);
      headers.set("Content-Type", "text/html; charset=utf-8");
      headers.set("Cache-Control", "public, max-age=3600");
      headers.set("X-Content-Type-Options", "nosniff");
      headers.set("Referrer-Policy", "strict-origin-when-cross-origin");
      return new Response(method === "HEAD" ? null : methResp.body, { status: 200, headers });
    }

    // 2. Numeric /mp/{id} handling (strict 404 for unknown numeric Member IDs)
    const mpNumericMatch = url.pathname.match(/^\/mp\/(\d+)\/?$/);
    if (mpNumericMatch) {
      const mid = mpNumericMatch[1];
      const seoIndex = await getSeoIndex(env, url.origin);
      const mp = seoIndex ? seoIndex[mid] : null;
      if (!mp) {
        return new Response("404 Not Found — Unknown Parliament Member ID\n", {
          status: 404,
          headers: { "Content-Type": "text/plain; charset=utf-8" },
        });
      }

      const indexResp = await env.ASSETS.fetch(new Request(`${url.origin}/`, { method: "GET" }));
      if (!indexResp.ok) {
        return indexResp;
      }

      const meta = buildMpMeta(mid, mp);
      const feedUrl = `${SITE_ORIGIN}/mp/${mid}/feed.xml`;
      const feedTitle = `${mp.n} — MPCheckUK Updates`;
      const ogImageUrl = `${SITE_ORIGIN}/mp/${mid}/og.png`;
      const ogImageAlt = `MPCheckUK summary card for ${mp.n}, MP for ${mp.c} (${mp.p})`;
      const safeJsonLd = JSON.stringify(meta.jsonLd).replace(/</g, "\\u003c");
      const injectedTags = [
        `<link rel="canonical" href="${escapeAttr(meta.canonicalUrl)}" />`,
        `<link rel="alternate" type="application/rss+xml" title="${escapeAttr(feedTitle)}" href="${escapeAttr(feedUrl)}" />`,
        `<meta property="og:type" content="profile" />`,
        `<meta property="og:site_name" content="MPCheckUK" />`,
        `<meta property="og:title" content="${escapeAttr(meta.title)}" />`,
        `<meta property="og:description" content="${escapeAttr(meta.description)}" />`,
        `<meta property="og:url" content="${escapeAttr(meta.canonicalUrl)}" />`,
        `<meta property="og:image" content="${escapeAttr(ogImageUrl)}" />`,
        `<meta property="og:image:width" content="1200" />`,
        `<meta property="og:image:height" content="630" />`,
        `<meta property="og:image:alt" content="${escapeAttr(ogImageAlt)}" />`,
        `<meta name="twitter:card" content="summary_large_image" />`,
        `<meta name="twitter:title" content="${escapeAttr(meta.title)}" />`,
        `<meta name="twitter:description" content="${escapeAttr(meta.description)}" />`,
        `<meta name="twitter:image" content="${escapeAttr(ogImageUrl)}" />`,
        `<script type="application/ld+json">${safeJsonLd}</script>`,
      ].join("\n  ");

      const headingText = `${mp.n} (${mp.c})`;
      const subHeadingText = "MPCheckUK — Official UK Parliament & IPSA profile";

      const rewritten = new HTMLRewriter()
        .on("title", {
          element(el) {
            el.setInnerContent(escapeHtml(meta.title), { html: true });
          },
        })
        .on('meta[name="description"]', {
          element(el) {
            el.setAttribute("content", meta.description);
          },
        })
        .on('link[rel="canonical"]', {
          element(el) {
            el.remove();
          },
        })
        .on("script#homeJsonLd", {
          element(el) {
            el.remove();
          },
        })
        .on("head", {
          element(el) {
            el.append(`\n  ${injectedTags}\n`, { html: true });
          },
        })
        .on("h1.brand-title", {
          element(el) {
            el.setInnerContent(headingText);
          },
        })
        .on("p.brand-sub", {
          element(el) {
            el.setInnerContent(subHeadingText);
          },
        })
        .transform(indexResp);

      const headers = new Headers(rewritten.headers);
      headers.set("Content-Type", "text/html; charset=utf-8");
      return new Response(rewritten.body, { status: 200, headers });
    }

    // 3. Non-numeric /mp/{slug} and /constituency/{slug} 301 redirects (drop query string)
    const mpSlugMatch = url.pathname.match(/^\/mp\/([^/]+)\/?$/);
    if (mpSlugMatch) {
      let normSlug = "";
      try {
        normSlug = slugify(decodeURIComponent(mpSlugMatch[1]));
      } catch {
        normSlug = "";
      }
      const targetId = normSlug ? slugMap.mp_slugs?.[normSlug] : null;
      if (targetId) {
        return Response.redirect(`${url.origin}/mp/${targetId}`, 301);
      }
      return new Response("404 Not Found — Unknown MP\n", {
        status: 404,
        headers: { "Content-Type": "text/plain; charset=utf-8" },
      });
    }

    const constSlugMatch = url.pathname.match(/^\/constituency\/([^/]+)\/?$/);
    if (constSlugMatch) {
      let normConst = "";
      try {
        normConst = slugify(decodeURIComponent(constSlugMatch[1]));
      } catch {
        normConst = "";
      }
      const targetId = normConst ? slugMap.constituency_slugs?.[normConst] : null;
      if (targetId) {
        return Response.redirect(`${url.origin}/mp/${targetId}`, 301);
      }
      return new Response("404 Not Found — Unknown Constituency\n", {
        status: 404,
        headers: { "Content-Type": "text/plain; charset=utf-8" },
      });
    }

    // 4. Existing fallbacks
    return env.ASSETS.fetch(new Request(`${url.origin}/`, { method: "GET" }));
  },
};
