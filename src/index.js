/**
 * MPCheckUK Cloudflare Worker — Server-Side SEO, Open Graph & JSON-LD injection for /mp/:id.
 * Static assets (/, /styles.css, /app.js, /llms.txt, /.well-known/ard.json, /data/*) are served
 * directly by Cloudflare Static Assets before this Worker runs.
 */

const SITE_ORIGIN = "https://mpcheck.uk";
let cachedSeoIndex = null;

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

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const mpMatch = url.pathname.match(/^\/mp\/(\d+)\/?$/);

    // Fetch root HTML from static assets (requesting /index.html triggers a 307 redirect to /)
    const indexResp = await env.ASSETS.fetch(new Request(`${url.origin}/`, { method: "GET" }));
    if (!mpMatch || !indexResp.ok) {
      return indexResp;
    }

    const mid = mpMatch[1];
    const seoIndex = await getSeoIndex(env, url.origin);
    const mp = seoIndex ? seoIndex[mid] : null;
    if (!mp) {
      return indexResp;
    }

    const meta = buildMpMeta(mid, mp);
    const safeJsonLd = JSON.stringify(meta.jsonLd).replace(/</g, "\\u003c");
    const injectedTags = [
      `<link rel="canonical" href="${escapeAttr(meta.canonicalUrl)}" />`,
      `<meta property="og:type" content="profile" />`,
      `<meta property="og:site_name" content="MPCheckUK" />`,
      `<meta property="og:title" content="${escapeAttr(meta.title)}" />`,
      `<meta property="og:description" content="${escapeAttr(meta.description)}" />`,
      `<meta property="og:url" content="${escapeAttr(meta.canonicalUrl)}" />`,
      `<meta name="twitter:card" content="summary" />`,
      `<meta name="twitter:title" content="${escapeAttr(meta.title)}" />`,
      `<meta name="twitter:description" content="${escapeAttr(meta.description)}" />`,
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
  },
};
