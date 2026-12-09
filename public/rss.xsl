<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet
  version="1.0"
  xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
  xmlns:atom="http://www.w3.org/2005/Atom"
  exclude-result-prefixes="atom"
>
  <xsl:output method="html" version="1.0" encoding="UTF-8" indent="yes" />

  <xsl:template match="/">
    <html lang="en">
      <head>
        <meta charset="UTF-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1.0" />
        <title><xsl:value-of select="/rss/channel/title" /> (RSS Feed)</title>
        <link rel="icon" type="image/svg+xml" href="/favicon.svg" />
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

          *, *::before, *::after {
            box-sizing: border-box;
          }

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

          .container {
            max-width: 920px;
            margin: 0 auto;
          }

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

          .header-sub {
            margin: 0.3rem 0 0;
            font-size: 0.88rem;
            color: #cbd5e1;
          }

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

          .back-link:hover {
            background: rgba(255, 255, 255, 0.18);
          }

          main {
            padding: 1.35rem 1.25rem 2.5rem;
          }

          .rss-explainer {
            padding: 1.1rem 1.2rem;
            border-radius: 10px;
            background: var(--notice-bg);
            border: 1px solid var(--notice-border);
            border-left: 4px solid var(--accent-primary);
            margin-bottom: 1.35rem;
          }

          .rss-explainer p {
            margin: 0 0 0.8rem;
            font-size: 0.92rem;
            color: var(--text-primary);
          }

          .feed-url-bar {
            display: flex;
            align-items: center;
            gap: 0.6rem;
            flex-wrap: wrap;
          }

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

          .copy-btn:hover {
            background: var(--accent-btn-hover);
          }

          .copy-btn:focus-visible,
          .back-link:focus-visible {
            outline: 2px solid #2563eb;
            outline-offset: 2px;
          }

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

          .items-list {
            display: flex;
            flex-direction: column;
            gap: 0.85rem;
          }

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

          .pub-date {
            font-family: var(--font-mono);
            font-size: 0.78rem;
            color: var(--text-muted);
          }

          .item-title {
            margin: 0 0 0.4rem;
            font-family: var(--font-serif);
            font-size: 1.08rem;
            line-height: 1.35;
          }

          .item-title a {
            color: var(--accent-primary);
            text-decoration: underline;
            text-underline-offset: 2px;
          }

          .item-desc {
            margin: 0;
            font-size: 0.9rem;
            color: var(--text-secondary);
            line-height: 1.55;
          }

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
        <xsl:variable name="selfHref" select="/rss/channel/atom:link[@rel='self']/@href" />
        <xsl:variable name="profileHref" select="/rss/channel/link" />

        <header class="site-header">
          <div class="container header-row">
            <div>
              <div class="brand-kicker">MPCheckUK · Official RSS 2.0 Feed</div>
              <h1><xsl:value-of select="/rss/channel/title" /></h1>
              <p class="header-sub"><xsl:value-of select="/rss/channel/description" /></p>
            </div>
            <a class="back-link" href="{$profileHref}">&#8592; Back to MP Profile</a>
          </div>
        </header>

        <main class="container">
          <section class="rss-explainer" aria-label="How to subscribe to this RSS feed">
            <p>
              This is an RSS feed for <strong><xsl:value-of select="/rss/channel/title" /></strong>.
              Copy this page's URL into your preferred feed reader (such as Feedly, NetNewsWire, or Inoreader) to follow official updates automatically.
            </p>
            <div class="feed-url-bar">
              <code id="feedUrlDisplay" class="feed-url-code">
                <xsl:choose>
                  <xsl:when test="string-length($selfHref) &gt; 0">
                    <xsl:value-of select="$selfHref" />
                  </xsl:when>
                  <xsl:otherwise>https://mpcheck.uk</xsl:otherwise>
                </xsl:choose>
              </code>
              <button type="button" id="copyFeedBtn" class="copy-btn" data-feed-url="{$selfHref}">Copy Feed URL</button>
            </div>
          </section>

          <div class="feed-meta-row">
            <span><strong><xsl:value-of select="count(/rss/channel/item)" /></strong> official entries in feed</span>
            <span>Last built: <code><xsl:value-of select="/rss/channel/lastBuildDate" /></code></span>
          </div>

          <div class="items-list">
            <xsl:for-each select="/rss/channel/item">
              <article class="item-card">
                <div class="item-head">
                  <xsl:if test="category">
                    <span class="cat-pill"><xsl:value-of select="category" /></span>
                  </xsl:if>
                  <span class="pub-date"><xsl:value-of select="pubDate" /></span>
                </div>
                <h2 class="item-title">
                  <a href="{link}" target="_blank" rel="noopener noreferrer">
                    <xsl:value-of select="title" />
                  </a>
                </h2>
                <p class="item-desc"><xsl:value-of select="description" /></p>
              </article>
            </xsl:for-each>
          </div>

          <footer>
            <xsl:value-of select="/rss/channel/copyright" /> · Zero cookies or user tracking.
          </footer>
        </main>

        <script>
          (function () {
            var btn = document.getElementById("copyFeedBtn");
            var codeEl = document.getElementById("feedUrlDisplay");
            if (!btn) return;
            var fallbackUrl = (btn.getAttribute("data-feed-url") || "").trim() || window.location.href;
            if (codeEl &amp;&amp; (!codeEl.textContent || codeEl.textContent.trim() === "https://mpcheck.uk")) {
              codeEl.textContent = fallbackUrl;
            }
            btn.addEventListener("click", function () {
              var urlToCopy = (btn.getAttribute("data-feed-url") || "").trim() || window.location.href;
              if (navigator.clipboard &amp;&amp; navigator.clipboard.writeText) {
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
    </html>
  </xsl:template>
</xsl:stylesheet>
