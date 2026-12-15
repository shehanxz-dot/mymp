"""Build-time static HTML pre-rendering for index.html and methodology.html (v2.5).

Uses the shared public/templates.js module via Node.js so build-time markup,
HTML escaping, and UTC freshness dates match client-side app.js byte-for-byte.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_PUBLIC_DIR = ROOT_DIR / "public"
DEFAULT_TEMPLATES_JS = DEFAULT_PUBLIC_DIR / "templates.js"

FALLBACK_FEATURED_LEADERS = [
    {"member_id": 1427, "office_title": "Prime Minister & Labour Party Leader"},
    {"member_id": 4597, "office_title": "Leader of the Opposition & Conservative Party Leader"},
    {"member_id": 188, "office_title": "Liberal Democrat Leader"},
    {"member_id": 5091, "office_title": "Reform UK Leader"},
    {"member_id": 5249, "office_title": "Green Party Commons Leader"},
    {"member_id": 4736, "office_title": "SNP Westminster Leader"},
    {"member_id": 5158, "office_title": "Restore Britain Leader"},
]


def _replace_marker_block(html: str, marker: str, replacement: str) -> str:
    start_tag = f"<!-- PRERENDER:{marker} -->"
    end_tag = f"<!-- /PRERENDER:{marker} -->"
    pattern = re.compile(re.escape(start_tag) + r".*?" + re.escape(end_tag), re.DOTALL)
    if not pattern.search(html):
        raise ValueError(f"Missing prerender marker block {start_tag} ... {end_tag} in HTML template.")
    return pattern.sub(lambda _: f"{start_tag}{replacement}{end_tag}", html, count=1)


def _render_via_node(
    mps_doc: dict[str, Any],
    meth_doc: dict[str, Any] | None,
    templates_js_path: Path = DEFAULT_TEMPLATES_JS,
    page_size: int = 9,
) -> dict[str, Any]:
    """Invoke shared public/templates.js in Node.js (TZ=UTC) to render banner and cards."""
    if not templates_js_path.exists():
        raise FileNotFoundError(f"Shared template module not found: {templates_js_path}")

    roster = (meth_doc or {}).get("featured_officeholders") or FALLBACK_FEATURED_LEADERS
    payload = {
        "metadata": mps_doc.get("metadata"),
        "mps": mps_doc.get("mps") or [],
        "roster": roster,
        "pageSize": page_size,
    }

    node_script = (
        "const fs = require('fs');\n"
        "const tpl = require(process.argv[1]);\n"
        "const input = JSON.parse(fs.readFileSync(0, 'utf8'));\n"
        "const meta = input.metadata;\n"
        "if (!meta || typeof meta !== 'object') throw new Error('Snapshot metadata is missing.');\n"
        "const bannerText = tpl.buildFreshnessBannerText(meta);\n"
        "const syncInfo = tpl.parseSnapshotTimestamp(meta.generated_at);\n"
        "const lastSyncStr = tpl.formatUtcDateDMonY(syncInfo.dateUtc);\n"
        "const nextSyncStr = tpl.formatUtcDateDMonY(tpl.computeNextScheduledSync(meta.generated_at));\n"
        "const ipsaPeriod = tpl.formatIpsaPeriodCovered(meta.financial_years);\n"
        "const mpById = new Map(input.mps.map((m) => [Number(m.member_id), m]));\n"
        "const leadersHtml = input.roster.map((entry) => {\n"
        "  const mp = mpById.get(Number(entry.member_id));\n"
        "  return mp ? tpl.renderLeaderCardHtml(mp) : '';\n"
        "}).join('');\n"
        "const visible = input.mps.slice(0, input.pageSize);\n"
        "const mpGridHtml = visible.map((mp) => tpl.renderMpCardHtml(mp)).join('');\n"
        "const totalCount = input.mps.length;\n"
        "const dirCountText = `Showing 1–${visible.length} of ${tpl.formatInt(totalCount)} matching MPs (${tpl.formatInt(totalCount)} total)`;\n"
        "const footerSyncText = `Last Sync: ${lastSyncStr} UTC`;\n"
        "process.stdout.write(JSON.stringify({\n"
        "  bannerText,\n"
        "  lastSyncStr,\n"
        "  nextSyncStr,\n"
        "  ipsaPeriod,\n"
        "  leadersHtml,\n"
        "  mpGridHtml,\n"
        "  dirCountText,\n"
        "  footerSyncText,\n"
        "  totalCount,\n"
        "}));\n"
    )

    import os
    env = dict(os.environ)
    env["TZ"] = "UTC"
    proc = subprocess.run(
        ["node", "-e", node_script, str(templates_js_path.resolve())],
        input=json.dumps(payload, ensure_ascii=False),
        text=True,
        encoding="utf-8",
        capture_output=True,
        env=env,
        check=False,
    )
    if proc.returncode != 0:
        err_msg = (proc.stderr or proc.stdout or "Unknown Node render error").strip()
        raise ValueError(f"Failed to prerender static fragments from snapshot metadata: {err_msg}")
    return json.loads(proc.stdout)


def _esc(val: Any) -> str:
    return (
        str(val or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#39;")
    )


def build_methodology_html(
    mps_doc: dict[str, Any],
    meth_doc: dict[str, Any] | None,
    rendered: dict[str, Any],
) -> str:
    """Build standalone public/methodology.html matching the site's design system and zero-leakage rules."""
    meta = mps_doc.get("metadata") or {}
    cfg = (meth_doc or {}).get("committed_config") or {}
    peer_sum = (meth_doc or {}).get("peer_summary") or {}
    recon = (meth_doc or {}).get("reconciliation_against_ipsa_total_spend") or {}
    pilot = (meth_doc or {}).get("pilot_sample_validation") or {}

    mp_count = int(meta.get("mp_count") or len(mps_doc.get("mps") or []))
    primary_yr = str(meta.get("primary_comparison_year") or "2025-26").replace("-", "–")
    min_peer = int((cfg.get("distance_bands") or {}).get("min_peer_group_size") or 15)
    min_days = int((cfg.get("edge_cases") or {}).get("part_year_min_days_in_primary_fy") or 330)
    comp_count = int(peer_sum.get("comparable_mp_count") or 0)
    excl_count = int(peer_sum.get("excluded_mp_count") or 0)
    unstable_count = int(peer_sum.get("sensitivity_unstable_count") or 0)
    pilot_count = int(pilot.get("pilot_sample_count") or 20)

    banner_html = _esc(rendered["bannerText"])
    last_sync = _esc(rendered["lastSyncStr"])
    next_sync = _esc(rendered["nextSyncStr"])
    ipsa_period = _esc(rendered["ipsaPeriod"])

    by_year = recon.get("by_year") or {}
    recon_rows_list = []
    for fy in sorted(by_year.keys()):
        r = by_year[fy]
        recon_rows_list.append(
            "<tr>"
            f"<td><strong>{_esc(fy)}</strong></td>"
            f"<td class=\"num-cell\">{int(r.get('members_in_total_spend') or 0):,}</td>"
            f"<td class=\"num-cell\">&pound;{float(r.get('official_office_gbp') or 0):,.2f}</td>"
            f"<td class=\"num-cell\">&pound;{float(r.get('office_diff_gbp') or 0):,.2f}</td>"
            f"<td class=\"num-cell\">&pound;{float(r.get('official_accommodation_gbp') or 0):,.2f}</td>"
            f"<td class=\"num-cell\">&pound;{float(r.get('accommodation_diff_gbp') or 0):,.2f}</td>"
            f"<td class=\"num-cell\">&pound;{float(r.get('official_staffing_gbp') or 0):,.2f}</td>"
            f"<td class=\"num-cell\">&pound;{float(r.get('staffing_diff_gbp') or 0):,.2f}</td>"
            "</tr>"
        )
    recon_rows_html = "\n              ".join(recon_rows_list)

    page_title = "Methodology & Verification Rules — MPCheckUK"
    page_desc = (
        "How MPCheckUK groups UK MPs by Westminster distance band, calculates neutral interquartile ranges, "
        "separates staffing from discretionary spending, applies exclusion rules, and verifies official IPSA and Parliament datasets."
    )
    canonical_url = "https://mpcheck.uk/methodology.html"

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{_esc(page_title)}</title>
  <meta name="description" content="{_esc(page_desc)}" />
  <link rel="canonical" href="{canonical_url}" />
  <meta property="og:type" content="article" />
  <meta property="og:site_name" content="MPCheckUK" />
  <meta property="og:title" content="{_esc(page_title)}" />
  <meta property="og:description" content="{_esc(page_desc)}" />
  <meta property="og:url" content="{canonical_url}" />
  <meta name="twitter:card" content="summary" />
  <meta name="twitter:title" content="{_esc(page_title)}" />
  <meta name="twitter:description" content="{_esc(page_desc)}" />
  <link rel="icon" type="image/svg+xml" href="/favicon.svg" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link
    href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500;700&family=Source+Serif+4:wght@600;700&display=swap"
    rel="stylesheet"
  />
  <link rel="stylesheet" href="/styles.css" />
</head>
<body>
  <a href="#mainContent" class="skip-link">Skip to main content</a>

  <div id="dataBanner" class="data-banner" role="region" aria-label="Dataset status and official sources">
    <div class="container data-banner-inner">
      <div id="dataBannerText" class="data-banner-line" title="{banner_html}">{banner_html}</div>
    </div>
  </div>

  <header class="site-header">
    <div class="container">
      <div class="header-top-row">
        <a href="/" class="brand-link">
          <span class="brand-mark" aria-hidden="true">
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="44" height="44" aria-hidden="true" focusable="false">
              <defs>
                <linearGradient id="bgGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stop-color="#1e293b"/>
                  <stop offset="100%" stop-color="#0f172a"/>
                </linearGradient>
              </defs>
              <rect x="2" y="2" width="60" height="60" rx="14" fill="url(#bgGrad)" stroke="#334155" stroke-width="2"/>
              <text x="31" y="43" text-anchor="middle" fill="#ffffff" font-family="Georgia, 'Times New Roman', serif" font-weight="bold" font-size="25" letter-spacing="-0.5">MP</text>
              <circle cx="49" cy="15" r="7.5" fill="#10b981" stroke="#182232" stroke-width="2"/>
              <path d="M45.5 15.2 L47.8 17.5 L52.5 12.8" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
          </span>
          <div>
            <h1 class="brand-title">Methodology &amp; Verification</h1>
            <p class="brand-sub">How MPCheckUK groups MPs fairly, separates budgets, and verifies official parliamentary datasets.</p>
          </div>
        </a>
        <button
          type="button"
          id="themeToggleBtn"
          class="theme-switch"
          role="switch"
          aria-checked="true"
          aria-label="Toggle light or dark mode"
          title="Toggle light or dark mode"
        >
          <span class="theme-switch-icon theme-switch-icon-moon" aria-hidden="true">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>
          </span>
          <span class="theme-switch-icon theme-switch-icon-sun" aria-hidden="true">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><circle cx="12" cy="12" r="4.5"/><path d="M12 2v2.2M12 19.8V22M4.93 4.93l1.55 1.55M17.52 17.52l1.55 1.55M2 12h2.2M19.8 12H22M4.93 19.07l1.55-1.55M17.52 6.48l1.55-1.55"/></svg>
          </span>
          <span class="theme-switch-thumb" aria-hidden="true"></span>
        </button>
      </div>

      <nav class="main-nav" aria-label="Primary navigation">
        <a href="/" class="nav-btn">Browse MPs</a>
        <a href="/#compare" class="nav-btn">Compare MPs</a>
        <a href="/methodology.html" class="nav-btn" aria-current="page">Methodology</a>
        <a href="/#about-methodology" class="nav-btn">About &amp; FAQ</a>
        <a href="/#contact" class="nav-btn">Contact</a>
      </nav>
    </div>
  </header>

  <main id="mainContent" class="container main-content" tabindex="-1">
    <section class="profile-section" aria-labelledby="meth-intro">
      <div class="section-kicker">Neutral Civic Reference</div>
      <h2 id="meth-intro">How MPCheckUK Contextualises MP Spending</h2>
      <p>
        MPCheckUK applies one fixed, transparent rulebook identically across all <strong>{mp_count:,}</strong> sitting Members of the House of Commons. No editorial scoring, traffic-light labels, or manual exceptions are ever used.
      </p>
      <div class="context-box" style="margin-top: 0.85rem;">
        <p><strong>IPSA Period Covered:</strong> {ipsa_period} &middot; <strong>Last Sync:</strong> {last_sync} &middot; <strong>Next Scheduled Sync:</strong> {next_sync} (monthly on the 1st of the month at 04:00 UTC).</p>
      </div>
    </section>

    <section id="distance-bands" class="profile-section" aria-labelledby="meth-bands">
      <div class="section-kicker">1. Geographic Context</div>
      <h2 id="meth-bands">Westminster Distance Bands</h2>
      <p>
        An MP representing a remote Scottish or Northern Irish constituency incurs very different travel and accommodation costs from a London MP. Rather than ranking all MPs in a single raw table, MPCheckUK groups MPs into four distance bands measured from the Palace of Westminster to each constituency's geographic centroid:
      </p>
      <ul>
        <li><strong>London</strong> (up to 16 miles from Westminster)</li>
        <li><strong>Under 100 Miles</strong> (16 to 100 miles from Westminster)</li>
        <li><strong>100–250 Miles</strong> (100 to 250 miles from Westminster)</li>
        <li><strong>250+ Miles</strong> (over 250 miles from Westminster)</li>
      </ul>
      <p>
        Each band requires a minimum peer group size of <strong>n &ge; {min_peer}</strong> comparable MPs. We also run a sensitivity check using alternative band cutoffs (20, 85, and 220 miles); any MP whose peer category changes across those boundary definitions ({unstable_count} MPs) is marked <strong>Unstable across band definitions</strong> with the band label withheld.
      </p>
    </section>

    <section id="iqr-math" class="profile-section" aria-labelledby="meth-iqr">
      <div class="section-kicker">2. Statistical Method</div>
      <h2 id="meth-iqr">Percentile &amp; Interquartile Range (IQR) Comparisons</h2>
      <p>
        Within each Westminster distance band, MPCheckUK computes the empirical percentile rank and the <strong>interquartile range (IQR)</strong>—the middle 50% of comparable peers between the <strong>25th percentile (Q25)</strong> and <strong>75th percentile (Q75)</strong>—alongside the median (50th) and 90th percentile. Using quartiles prevents extreme outliers from skewing the peer benchmark.
      </p>
      <p>Every comparable MP receives one of five neutral, non-judgmental status descriptions for {primary_yr}:</p>
      <ul>
        <li><strong>Below interquartile range:</strong> below the 25th percentile of peers in the same band</li>
        <li><strong>Within interquartile range:</strong> between the 25th and 75th percentiles (the typical middle 50%)</li>
        <li><strong>Above interquartile range:</strong> above the 75th percentile up to the 90th percentile</li>
        <li><strong>Well above interquartile range:</strong> above the 90th percentile</li>
        <li><strong>Not enough data to compare:</strong> excluded due to part-year service or parliamentary role</li>
      </ul>
    </section>

    <section id="budget-separation" class="profile-section" aria-labelledby="meth-budgets">
      <div class="section-kicker">3. Budget Separation</div>
      <h2 id="meth-budgets">Discretionary Spending vs. Demand-Led Staffing Budgets</h2>
      <p>
        IPSA splits parliamentary funding into distinct budgets with different drivers. MPCheckUK never merges staffing payroll into peer expense comparisons:
      </p>
      <ul>
        <li><strong>Discretionary Expenses (compared across peers):</strong> Office running costs, MP accommodation, and MP parliamentary travel.</li>
        <li><strong>Staffing Payroll &amp; Staff Travel (shown separately):</strong> Caseworker and parliamentary assistant payroll and pooled staffing services, which reflect constituency caseload rather than personal MP spending.</li>
        <li><strong>Demand-Led &amp; Specialist Costs (shown separately):</strong> Security equipment, disability assistance, dependant travel, winding-up costs, and contingency support.</li>
      </ul>
    </section>

    <section id="exclusion-rules" class="profile-section" aria-labelledby="meth-exclusions">
      <div class="section-kicker">4. Fairness &amp; Cohort Rules</div>
      <h2 id="meth-exclusions">Exclusion Rules</h2>
      <p>
        Currently <strong>{comp_count:,}</strong> MPs are included in peer-group comparisons and <strong>{excl_count:,}</strong> MPs are excluded to prevent misleading comparisons:
      </p>
      <ul>
        <li><strong>Non-sitting MPs:</strong> Abstentionist MPs (Sinn F&eacute;in) who do not take their seats in the House of Commons or draw an MP salary.</li>
        <li><strong>Speaker &amp; Deputy Speakers:</strong> The Speaker and Deputy Speakers hold impartial House-wide officeholder roles with distinct operational arrangements.</li>
        <li><strong>First-year, part-year &amp; mid-term by-election cohorts:</strong> MPs with fewer than {min_days} days of continuous service in the primary comparison financial year ({primary_yr}) are excluded from peer benchmarking until a full financial year of IPSA claims is published.</li>
      </ul>
    </section>

    <section id="sources-verification" class="profile-section" aria-labelledby="meth-sources">
      <div class="section-kicker">5. Sources &amp; Audits</div>
      <h2 id="meth-sources">Official Data Sources, Reconciliation &amp; Update Schedule</h2>
      <p>
        All records are joined strictly by official numeric <strong>UK Parliament Member ID</strong>—never by name matching—so MPs with similar names or changed constituencies are never conflated.
      </p>
      <ul>
        <li><strong>Independent Parliamentary Standards Authority (IPSA):</strong> Annual and quarterly business costs, total spend reconciliation files, and parliamentary salary publications (<a href="https://www.theipsa.org.uk/mp-staffing-business-costs/annual-publications" target="_blank" rel="noopener noreferrer">theipsa.org.uk &nearr;</a>).</li>
        <li><strong>UK Parliament APIs:</strong> Members, Register of Members' Financial Interests, Commons Votes, Written Questions, Committees, and Contact records (<a href="https://developer.parliament.uk/" target="_blank" rel="noopener noreferrer">developer.parliament.uk &nearr;</a>), republished under the <a href="https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/" target="_blank" rel="noopener noreferrer">Open Parliament Licence v3.0 &nearr;</a>.</li>
        <li><strong>ONS &amp; Boundary Commissions:</strong> Post-July 2024 parliamentary constituency codes, registered electorates, and land area measurements.</li>
      </ul>
      <p>
        <strong>Update schedule &amp; verification:</strong> Data refreshes run automatically once a month on the <strong>1st of the month at 04:00 UTC</strong> via a scheduled automated workflow. Before any update is published, automated checks verify all 650 Member IDs, reconcile summed IPSA claim lines to within &pound;0.01 against official annual totals, validate a {pilot_count}-MP stratified pilot sample, and run unit tests.
      </p>

      <h3>Official IPSA Total Spend Reconciliation</h3>
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Financial Year</th>
              <th class="num-cell">MPs in Release</th>
              <th class="num-cell">Office (Official)</th>
              <th class="num-cell">Office Diff</th>
              <th class="num-cell">Accommodation</th>
              <th class="num-cell">Accom Diff</th>
              <th class="num-cell">Staffing</th>
              <th class="num-cell">Staffing Diff</th>
            </tr>
          </thead>
          <tbody>
            {recon_rows_html}
          </tbody>
        </table>
      </div>
    </section>

    <section id="open-data-api" class="profile-section" aria-labelledby="meth-api">
      <div class="section-kicker">6. Open Data &amp; Subscriptions</div>
      <h2 id="meth-api">Open Data API &amp; Feeds</h2>
      <p>
        All public datasets are served as static, CORS-enabled JSON (<code>v1</code> envelope) and RSS 2.0 XML feeds, updated monthly on the <strong>1st of the month at 04:00 UTC</strong> under the <a href="https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/" target="_blank" rel="noopener noreferrer">Open Parliament Licence v3.0 &nearr;</a>. Every JSON response includes <code>meta.source</code>, <code>meta.license</code>, <code>meta.api_version</code>, <code>meta.last_sync</code>, and <code>meta.ipsa_period</code>.
      </p>
      <p>
        Human-readable URLs such as <code>/mp/andy-burnham</code> and <code>/constituency/makerfield</code> issue permanent <code>301</code> redirects to canonical <code>/mp/&#123;member_id&#125;</code> profile pages.
      </p>
      <pre class="api-examples-pre"><code># 1. All 650 sitting MPs index
curl -s https://mpcheck.uk/api/v1/mps.json

# 2. Single MP snapshot by numeric Parliament Member ID
curl -s https://mpcheck.uk/api/v1/mp/1427.json

# 3. Global RSS 2.0 feed across all 650 MPs
curl -s https://mpcheck.uk/feed.xml

# 4. Major-party RSS 2.0 feed
curl -s https://mpcheck.uk/party/labour/feed.xml

# 5. Force raw RSS 2.0 XML instead of browser HTML preview
curl -s &quot;https://mpcheck.uk/mp/1427/feed.xml?format=xml&quot;</code></pre>
    </section>
  </main>

  <footer class="site-footer">
    <div class="container">
      <div class="coffee-bar">
        <p class="coffee-text">
          This civic transparency tool is 100% free with no signups or tracking. If it helped you check your MP's record today, consider buying me a coffee to help keep the servers and data updates running.
        </p>
        <a
          class="btn-coffee"
          href="https://buymeacoffee.com/mpcheckuk"
          target="_blank"
          rel="noopener noreferrer"
          aria-label="Buy me a coffee to support MPCheckUK"
        >&#9749; Buy me a coffee</a>
      </div>
      <div class="footer-meta">
        <span>MPCheckUK &mdash; MP Spending in Context &middot; Non-partisan UK civic transparency reference</span>
        <span>Last Sync: {last_sync} UTC</span>
        <span>Contains Parliamentary information licensed under the Open Parliament Licence v3.0 &middot; IPSA Publication Terms &middot; <a href="/#contact">Corrections &amp; Contact</a></span>
      </div>
    </div>
  </footer>

  <script>
    (function () {{
      var btn = document.getElementById("themeToggleBtn");
      var saved = null;
      try {{ saved = localStorage.getItem("mpcheckuk_theme"); }} catch (e) {{}}
      var prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
      var theme = saved || (prefersDark ? "dark" : "light");
      document.documentElement.setAttribute("data-theme", theme);
      if (btn) {{
        btn.setAttribute("aria-checked", String(theme === "light"));
        btn.addEventListener("click", function () {{
          var curr = document.documentElement.getAttribute("data-theme") || "light";
          var next = curr === "dark" ? "light" : "dark";
          document.documentElement.setAttribute("data-theme", next);
          btn.setAttribute("aria-checked", String(next === "light"));
          try {{ localStorage.setItem("mpcheckuk_theme", next); }} catch (e) {{}}
        }});
      }}
    }})();
  </script>
</body>
</html>
"""


def prerender_static_pages(
    public_dir: Path = DEFAULT_PUBLIC_DIR,
    mps_json_path: Path | None = None,
    methodology_json_path: Path | None = None,
    templates_js_path: Path | None = None,
) -> dict[str, Any]:
    """Pre-render public/index.html and generate public/methodology.html from snapshot data."""
    mps_path = mps_json_path or (public_dir / "data" / "mps.json")
    meth_path = methodology_json_path or (public_dir / "data" / "methodology.json")
    tpl_path = templates_js_path or (public_dir / "templates.js")
    index_path = public_dir / "index.html"
    methodology_out_path = public_dir / "methodology.html"

    if not mps_path.exists():
        raise FileNotFoundError(f"Snapshot dataset not found: {mps_path}")
    mps_doc = json.loads(mps_path.read_text(encoding="utf-8"))
    meth_doc = json.loads(meth_path.read_text(encoding="utf-8")) if meth_path.exists() else None

    rendered = _render_via_node(mps_doc, meth_doc, templates_js_path=tpl_path, page_size=9)

    index_html = index_path.read_text(encoding="utf-8")
    index_html = _replace_marker_block(index_html, "BANNER", _esc(rendered["bannerText"]))
    index_html = _replace_marker_block(index_html, "LEADERS", rendered["leadersHtml"])
    index_html = _replace_marker_block(index_html, "DIRCOUNT", _esc(rendered["dirCountText"]))
    index_html = _replace_marker_block(index_html, "MPGRID", rendered["mpGridHtml"])
    index_html = _replace_marker_block(index_html, "FOOTER_SYNC", _esc(rendered["footerSyncText"]))
    index_html = index_html.replace(
        '<div id="featuredLeadersGrid" class="featured-leaders-grid" aria-busy="true">',
        '<div id="featuredLeadersGrid" class="featured-leaders-grid" aria-busy="false">',
    ).replace(
        '<div id="mpGrid" class="mp-grid" aria-busy="true">',
        '<div id="mpGrid" class="mp-grid" aria-busy="false">',
    )
    index_path.write_text(index_html, encoding="utf-8")

    methodology_html = build_methodology_html(mps_doc, meth_doc, rendered)
    methodology_out_path.write_text(methodology_html, encoding="utf-8")

    return {
        "banner_text": rendered["bannerText"],
        "last_sync": rendered["lastSyncStr"],
        "next_sync": rendered["nextSyncStr"],
        "ipsa_period": rendered["ipsaPeriod"],
        "index_path": str(index_path),
        "methodology_path": str(methodology_out_path),
    }
