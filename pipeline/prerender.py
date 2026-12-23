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

from .api_export import get_major_parties, slugify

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
    {"member_id": 467, "office_title": "Speaker of the House of Commons"},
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
        "const bannerTooltip = tpl.buildFreshnessBannerTooltip(meta);\n"
        "const syncInfo = tpl.getLatestSnapshotTimestamp(meta);\n"
        "const lastSyncStr = tpl.formatUtcDateDMonY(syncInfo.dateUtc);\n"
        "const nextSyncStr = 'Checked Daily (04:00 UTC)';\n"
        "const ipsaPeriod = tpl.formatIpsaPeriodCovered(meta.financial_years);\n"
        "const mpById = new Map(input.mps.map((m) => [Number(m.member_id), m]));\n"
        "const leadersHtml = input.roster.map((entry) => {\n"
        "  const mp = mpById.get(Number(entry.member_id));\n"
        "  return mp ? tpl.renderLeaderCardHtml(mp) : '';\n"
        "}).join('');\n"
        "const visible = input.mps.slice(0, input.pageSize);\n"
        "const mpGridHtml = visible.map((mp) => tpl.renderMpCardHtml(mp)).join('');\n"
        "const totalCount = input.mps.length;\n"
        "const comparableCount = input.mps.filter((m) => (m.comparison && m.comparison.comparison_category) !== 'Not enough data to compare').length;\n"
        "const dirCountText = `Showing 1–${visible.length} of ${tpl.formatInt(totalCount)} matching MPs (${tpl.formatInt(totalCount)} total)`;\n"
        "const dirCountHtml = tpl.buildDirectoryCountHtml(1, visible.length, totalCount, totalCount, comparableCount);\n"
        "const footerSyncText = `Data Updated: ${lastSyncStr} UTC`;\n"
        "process.stdout.write(JSON.stringify({\n"
        "  bannerText,\n"
        "  bannerTooltip,\n"
        "  lastSyncStr,\n"
        "  nextSyncStr,\n"
        "  ipsaPeriod,\n"
        "  leadersHtml,\n"
        "  mpGridHtml,\n"
        "  dirCountText,\n"
        "  dirCountHtml,\n"
        "  footerSyncText,\n"
        "  totalCount,\n"
        "  comparableCount,\n"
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
    banner_title = _esc(rendered.get("bannerTooltip") or rendered["bannerText"])
    last_sync = _esc(rendered["lastSyncStr"])
    next_sync = _esc(rendered["nextSyncStr"])
    ipsa_period = _esc(rendered["ipsaPeriod"])
    ds = meta.get("data_sources") or {}
    source_dates = [
        ("IPSA", (ds.get("ipsa_expenses") or {}).get("retrieved_at")),
        ("Register of Interests", (ds.get("financial_interests") or {}).get("retrieved_at")),
        ("Members", (ds.get("parliament_members") or {}).get("retrieved_at")),
        ("Activity & Votes", meta.get("activity_retrieved_at") or (ds.get("commons_votes") or {}).get("retrieved_at")),
        ("Contacts", meta.get("contacts_retrieved_at")),
    ]
    source_dates_html = " &middot; ".join(
        f"<strong>{_esc(lbl)}:</strong> {_esc(str(ts)[:10])}" for lbl, ts in source_dates if ts
    )

    def _fmt_gbp(val: Any) -> str:
        num = float(val or 0)
        if num < 0:
            return f"-&pound;{abs(num):,.2f}"
        return f"&pound;{num:,.2f}"

    by_year = recon.get("by_year") or {}
    recon_rows_list = []
    for fy in sorted(by_year.keys()):
        r = by_year[fy]
        recon_rows_list.append(
            "<tr>"
            f"<td><strong>{_esc(fy)}</strong></td>"
            f"<td class=\"num-cell\">{int(r.get('total_spend_mp_count') or 0):,}</td>"
            f"<td class=\"num-cell\">{_fmt_gbp(r.get('office_spend_total_spend_gbp'))}</td>"
            f"<td class=\"num-cell\">{_fmt_gbp(r.get('office_diff_gbp'))}</td>"
            f"<td class=\"num-cell\">{_fmt_gbp(r.get('accommodation_spend_total_spend_gbp'))}</td>"
            f"<td class=\"num-cell\">{_fmt_gbp(r.get('accommodation_diff_gbp'))}</td>"
            f"<td class=\"num-cell\">{_fmt_gbp(r.get('staffing_total_spend_gbp'))}</td>"
            f"<td class=\"num-cell\">{_fmt_gbp(r.get('staffing_diff_gbp'))}</td>"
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
  <meta property="og:image" content="https://mpcheck.uk/og-default.png" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta property="og:image:alt" content="MPCheckUK — Official UK Parliament &amp; IPSA Reference" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{_esc(page_title)}" />
  <meta name="twitter:description" content="{_esc(page_desc)}" />
  <meta name="twitter:image" content="https://mpcheck.uk/og-default.png" />
  <link rel="icon" href="/favicon.ico" sizes="any" />
  <link rel="icon" type="image/svg+xml" href="/favicon.svg" />
  <link rel="icon" type="image/png" sizes="48x48" href="/favicon-48x48.png" />
  <link rel="icon" type="image/png" sizes="96x96" href="/favicon-96x96.png" />
  <link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png" />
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
      <div id="dataBannerText" class="data-banner-line" title="{banner_title}">{banner_html}</div>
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
        <a href="/directory/" class="nav-btn">Directory</a>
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
        <p><strong>IPSA Period Covered:</strong> {ipsa_period} &middot; <strong>Data Updated:</strong> {last_sync} &middot; <strong>Update Schedule:</strong> Checked daily at 04:00 UTC (deploys automatically when official UK Parliament or IPSA data changes).</p>
        {f'<p class="kpi-sub"><strong>Official Source Refresh Dates (UTC):</strong> {source_dates_html}</p>' if source_dates_html else ''}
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
      <p>
        <strong>Multi-year trends &amp; 2024 intake setup context:</strong> Profiles display completed financial years alongside incomplete year-to-date (<code>YTD</code>) figures kept visually distinct. Year-over-year percentage changes (<code>2024-25 &rarr; 2025-26</code>) are shown only for MPs with a full-year <code>2024-25</code> baseline (<code>earliest_commons_start_date &lt; 2024-07-04</code>); MPs first elected in July 2024 or subsequent by-elections (<code>is_2024_intake</code>) show a neutral partial-baseline label instead of a calendar-skewed percentage spike. For 2024-intake MPs, IPSA <code>equipment - purchase</code> and <code>maintenance, redecorations</code> claims are also summarised separately as setup context without altering discretionary totals or peer percentiles.
      </p>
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
        <li><strong>July 2024 intake &amp; setup spend (v2.10):</strong> Year-over-year <code>2024–25 &rarr; 2025–26</code> percentage deltas are suppressed whenever an MP served fewer than {min_days} days in <code>2024–25</code> or <code>{primary_yr}</code> (covering July 2024 first-term MPs with <code>earliest_commons_start_date &gt;= 2024-07-04</code>, returning-after-gap MPs, and May 2024 by-election MPs) rather than displaying a skewed partial-year jump. IPSA-classified <code>equipment - purchase</code> and <code>maintenance, redecorations</code> claims are broken out separately as factual setup context without altering distance-band quartiles.</li>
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
        <strong>Update schedule &amp; verification:</strong> Upstream UK Parliament and IPSA release markers are checked automatically every day at <strong>04:00 UTC</strong>; a full refresh and deploy runs whenever official data changes (with weekly contact checks on Mondays). Before any update is published, automated checks verify all {mp_count:,} Member IDs, reconcile each MP&#39;s headline totals to within &pound;0.01 against their summed <code>individualBusinessCosts</code> IPSA claim rows, log category-level reconciliation against IPSA&#39;s separate annual <code>totalSpend</code> release, validate a {pilot_count}-MP stratified pilot sample, and run unit tests.
      </p>
      <p>
        <strong>Privacy &amp; third-party requests:</strong> MPCheckUK uses <strong>no cookies, no analytics, no ads, and no trackers</strong> (including no Cloudflare Web Analytics beacon). MP portrait photos load directly from UK Parliament's servers (<code>members-api.parliament.uk</code>) and typography loads from Google Fonts (<code>fonts.googleapis.com</code>).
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
      <p class="kpi-sub" style="margin-top: 0.65rem;">
        <strong>Note:</strong> <em>MPs in Release</em> counts every Member ID in IPSA&#39;s annual <code>totalSpend</code> file (including former, outgoing, and newly elected MPs across election cycles, which is why counts exceed {mp_count:,}). While each MP&#39;s profile totals reconcile to within &pound;0.01 against their own summed <code>individualBusinessCosts</code> CSV claim rows, the <em>Diff</em> columns above compare full-release summed claim CSVs against IPSA&#39;s separate <code>totalSpend</code> category totals; positive or negative variances reflect category-mapping differences (such as uncapped or demand-led lines grouped differently between files), publication timing, credit/repayment adjustments, or rounding.
      </p>
    </section>

    <section id="open-data-api" class="profile-section" aria-labelledby="meth-api">
      <div class="section-kicker">6. Open Data &amp; Subscriptions</div>
      <h2 id="meth-api">Open Data API &amp; Feeds</h2>
      <p>
        All public datasets are served as static, CORS-enabled JSON (<code>v1</code> envelope) and RSS 2.0 XML feeds, checked daily at <strong>04:00 UTC</strong> and updated automatically whenever official UK Parliament or IPSA data changes under the <a href="https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/" target="_blank" rel="noopener noreferrer">Open Parliament Licence v3.0 &nearr;</a>. Every JSON response includes <code>meta.source</code>, <code>meta.license</code>, <code>meta.api_version</code>, <code>meta.last_sync</code>, and <code>meta.ipsa_period</code>.
      </p>
      <p>
        Human-readable URLs such as <code>/mp/andy-burnham</code> and <code>/constituency/makerfield</code> issue permanent <code>301</code> redirects to canonical <code>/mp/&#123;member_id&#125;</code> profile pages.
      </p>
      <pre class="api-examples-pre"><code># 1. All sitting MPs index ({mp_count:,} MPs)
curl -s https://mpcheck.uk/api/v1/mps.json

# 2. Single MP snapshot by numeric Parliament Member ID
curl -s https://mpcheck.uk/api/v1/mp/1427.json

# 3. Global RSS 2.0 feed across all sitting MPs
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
        <span>Data Updated: {last_sync} UTC</span>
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


def _load_distance_bands(config_path: Path = ROOT_DIR / "config.json") -> list[tuple[str, str]]:
    """Load primary distance bands from config.json and derive URL-safe slugs."""
    if config_path.exists():
        cfg = json.loads(config_path.read_text(encoding="utf-8"))
        primary = (cfg.get("distance_bands") or {}).get("primary") or []
        if primary:
            return [
                (str(item["label"]), slugify(str(item["label"]).replace("+", " plus ")))
                for item in primary
                if item.get("label")
            ]
    return [
        ("London", "london"),
        ("Under 100 Miles", "under-100-miles"),
        ("100–250 Miles", "100-250-miles"),
        ("250+ Miles", "250-plus-miles"),
    ]


DISTANCE_BANDS: list[tuple[str, str]] = _load_distance_bands()


def get_directory_urls(mps_doc: dict[str, Any], site_url: str = "https://mpcheck.uk") -> list[str]:
    """Return deterministic list of static HTML directory URLs derived from snapshot data."""
    mps = mps_doc.get("mps") or []
    major_parties = get_major_parties(mps)
    urls = [f"{site_url}/directory/"]
    for p in major_parties:
        urls.append(f"{site_url}/directory/party/{p['slug']}/")
    for _, band_slug in DISTANCE_BANDS:
        urls.append(f"{site_url}/directory/band/{band_slug}/")
    return urls


def write_llms_and_ard(mp_count: int, public_dir: Path) -> None:
    """Write public/llms.txt and public/.well-known/ard.json with data-derived MP count."""
    llms_text = (
        "# MPCheckUK — MP Spending in Context\n"
        f"> Official, neutral UK parliamentary transparency reference covering all {mp_count:,} sitting House of Commons MPs: IPSA business costs (2023–27), Register of Members' Financial Interests, Commons voting records, Written Questions with official ministerial answers, and active Select Committees.\n\n"
        "All records are matched strictly by official UK Parliament numeric Member ID and republished without editorial scoring or verdict labels under the Open Parliament Licence v3.0 and IPSA Publication Terms.\n\n"
        "## Site Navigation\n"
        f"- [MP Directory](https://mpcheck.uk/): Search and filter all {mp_count:,} sitting UK MPs by name, constituency, UK postcode, party, parliamentary role, or Westminster distance band.\n"
        "- [A–Z, Party & Distance-Band Directory](https://mpcheck.uk/directory/): Plain-link HTML directory of all sitting UK MPs.\n"
        "- [Compare Two MPs](https://mpcheck.uk/#compare): Side-by-side comparison of official IPSA multi-year spending, peer-group interquartile position, declared interests, and role context.\n"
        "- [Methodology & Verification Rules](https://mpcheck.uk/methodology.html): Full peer-group thresholds, quartile math, budget separation, exclusion rules, and verification checks.\n"
        "- [Contact & Right-of-Reply](https://mpcheck.uk/#contact): Report data corrections, IPSA repayments, or right-of-reply notes.\n\n"
        "## Open Data API & Feeds\n"
        "Static, CORS-enabled JSON endpoints (`v1` envelope with `meta.source`, `meta.license`, `meta.api_version`, `meta.last_sync`, and `meta.ipsa_period`) and RSS 2.0 XML feeds. Upstream UK Parliament and IPSA sources are checked daily at 04:00 UTC and redeployed automatically when official data changes. Clean human-readable URLs (`/mp/{name-slug}` and `/constituency/{constituency-slug}`) issue 301 redirects to canonical `/mp/{member_id}` pages.\n\n"
        "```bash\n"
        f"# All {mp_count:,} sitting MPs index\n"
        "curl -s https://mpcheck.uk/api/v1/mps.json\n\n"
        "# Single MP snapshot by numeric Parliament Member ID\n"
        "curl -s https://mpcheck.uk/api/v1/mp/1427.json\n\n"
        f"# Global RSS 2.0 feed (all {mp_count:,} MPs)\n"
        "curl -s https://mpcheck.uk/feed.xml\n\n"
        "# Party RSS 2.0 feed (major parliamentary parties)\n"
        "curl -s https://mpcheck.uk/party/labour/feed.xml\n\n"
        "# Force raw RSS 2.0 XML in a browser or HTTP client\n"
        "curl -s \"https://mpcheck.uk/mp/1427/feed.xml?format=xml\"\n"
        "```\n\n"
        "## Public Machine-Readable Datasets (JSON & XML)\n"
        f"- [Open Data API v1 Index](https://mpcheck.uk/api/v1/mps.json): Lightweight index of all {mp_count:,} sitting MPs with Member ID, slugs, party, constituency, distance band, and headline totals.\n"
        f"- [All {mp_count:,} MPs Full Dataset](https://mpcheck.uk/data/mps.json): Full dataset with multi-year IPSA summaries, peer-group percentiles, Register of Interests items, and parliamentary activity summaries.\n"
        "- [Methodology & Reconciliation Metadata](https://mpcheck.uk/data/methodology.json): Committed config thresholds, peer-band statistics, IPSA totalSpend reconciliation, and pilot validation results.\n"
        f"- [Global RSS 2.0 Feed](https://mpcheck.uk/feed.xml): Dataset sync updates and recent Register of Financial Interests declarations across all {mp_count:,} MPs.\n"
        f"- [Sitemap](https://mpcheck.uk/sitemap.xml): Canonical URLs for the homepage, methodology page, directory pages, global feed, and all {mp_count:,} `/mp/{{member_id}}` profiles.\n\n"
        "## Official Licences & Attribution\n"
        "- [Open Parliament Licence v3.0](https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/): UK Parliament Members, Interests, Commons Votes, Written Questions, Committees, and Contact APIs.\n"
        "- [IPSA Annual Publications](https://www.theipsa.org.uk/mp-staffing-business-costs/annual-publications): Independent Parliamentary Standards Authority business costs and pay data.\n"
    )
    (public_dir / "llms.txt").write_text(llms_text, encoding="utf-8")

    ard_obj = {
        "$schema": "https://agenticregistry.org/schemas/ard/0.91.json",
        "version": "0.91",
        "publisher": {
            "name": "MPCheckUK",
            "url": "https://mpcheck.uk",
            "contact": "mailto:contact@mpcheck.uk",
        },
        "documentation": {
            "section": "Open Data API & Feeds",
            "schedule": "Checked daily at 04:00 UTC; deploys automatically when official UK Parliament or IPSA data changes",
            "license": "Open Parliament Licence v3.0",
            "envelope_fields": [
                "meta.source",
                "meta.license",
                "meta.api_version",
                "meta.last_sync",
                "meta.ipsa_period",
                "data",
            ],
            "slug_redirects": {
                "mp_profile": "301 redirect from /mp/{name-slug} to /mp/{member_id}",
                "constituency": "301 redirect from /constituency/{constituency-slug} to /mp/{member_id}",
            },
            "curl_examples": [
                "curl -s https://mpcheck.uk/api/v1/mps.json",
                "curl -s https://mpcheck.uk/api/v1/mp/1427.json",
                "curl -s https://mpcheck.uk/feed.xml",
                "curl -s https://mpcheck.uk/party/labour/feed.xml",
                'curl -s "https://mpcheck.uk/mp/1427/feed.xml?format=xml"',
            ],
        },
        "entries": [
            {
                "identifier": "urn:air:mpcheck:api:v1:mps",
                "displayName": f"MPCheckUK Open Data API v1 ({mp_count} MPs Index)",
                "description": f"CORS-enabled lightweight JSON index of all {mp_count} sitting UK MPs wrapped in the v1 envelope with snapshot-derived last_sync and ipsa_period.",
                "type": "dataset",
                "url": "https://mpcheck.uk/api/v1/mps.json",
                "mediaType": "application/json",
                "license": "https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/",
            },
            {
                "identifier": "urn:air:mpcheck:dataset:mps-summary",
                "displayName": f"MPCheckUK All {mp_count} UK MPs Summary Dataset",
                "description": f"Official IPSA business costs (2023-27), Register of Members' Financial Interests, peer-group interquartile comparisons, and parliamentary activity summaries for all {mp_count} sitting House of Commons MPs.",
                "type": "dataset",
                "url": "https://mpcheck.uk/data/mps.json",
                "mediaType": "application/json",
                "license": "https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/",
            },
            {
                "identifier": "urn:air:mpcheck:dataset:methodology",
                "displayName": "MPCheckUK Methodology & IPSA Reconciliation Metadata",
                "description": "Committed peer-group thresholds, Westminster distance-band statistics, sensitivity checks, and IPSA totalSpend reconciliation tables.",
                "type": "dataset",
                "url": "https://mpcheck.uk/data/methodology.json",
                "mediaType": "application/json",
                "license": "https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/",
            },
            {
                "identifier": "urn:air:mpcheck:feed:global",
                "displayName": "MPCheckUK Global RSS 2.0 Feed",
                "description": f"RSS 2.0 XML feed of official dataset syncs and major Register of Financial Interests declarations across all {mp_count} MPs.",
                "type": "dataset",
                "url": "https://mpcheck.uk/feed.xml",
                "mediaType": "application/rss+xml",
                "license": "https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/",
            },
            {
                "identifier": "urn:air:mpcheck:dataset:sitemap",
                "displayName": "MPCheckUK Sitemap",
                "description": f"Canonical URLs for the homepage, methodology page, directory pages, global feed, and all {mp_count} sitting House of Commons MPs.",
                "type": "dataset",
                "url": "https://mpcheck.uk/sitemap.xml",
                "mediaType": "application/xml",
                "license": "https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/",
            },
        ],
    }
    ard_path = public_dir / ".well-known" / "ard.json"
    ard_path.parent.mkdir(parents=True, exist_ok=True)
    ard_path.write_text(json.dumps(ard_obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _render_mp_profiles_via_node(
    mps_doc: dict[str, Any],
    meth_doc: dict[str, Any] | None,
    templates_js_path: Path,
    major_party_slugs: list[str],
) -> dict[str, dict[str, Any]]:
    """Render all MP profile body fragments in one Node.js pass using public/templates.js."""
    payload = {
        "metadata": mps_doc.get("metadata"),
        "mps": mps_doc.get("mps") or [],
        "methodology": meth_doc,
        "majorPartySlugs": major_party_slugs,
    }
    node_script = (
        "const fs = require('fs');\n"
        "const tpl = require(process.argv[1]);\n"
        "const input = JSON.parse(fs.readFileSync(0, 'utf8'));\n"
        "const majorSet = new Set(input.majorPartySlugs || []);\n"
        "const out = {};\n"
        "for (const mp of input.mps) {\n"
        "  const res = tpl.renderProfileBodyHtml(mp, input.metadata, {\n"
        "    allMps: input.mps,\n"
        "    methodology: input.methodology,\n"
        "    majorPartySlugs: majorSet,\n"
        "    isStaticPrerender: true,\n"
        "  });\n"
        "  out[String(mp.member_id)] = res;\n"
        "}\n"
        "process.stdout.write(JSON.stringify(out));\n"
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
        raise ValueError(f"Failed to prerender MP profile fragments: {err_msg}")
    return json.loads(proc.stdout)


def _build_mp_jsonld(mp: dict[str, Any], canonical_url: str, og_image_url: str, desc: str) -> str:
    con = mp.get("contact") or {}
    person: dict[str, Any] = {
        "@type": "Person",
        "name": mp.get("name") or "",
        "jobTitle": "Member of Parliament",
        "affiliation": {"@type": "Organization", "name": mp.get("party") or "Independent"},
        "workLocation": {"@type": "Place", "name": f"{mp.get('constituency') or ''} Constituency"},
        "url": canonical_url,
    }
    if mp.get("thumbnail_url"):
        person["image"] = mp["thumbnail_url"]
    if con.get("parliamentary_email"):
        person["email"] = f"mailto:{con['parliamentary_email']}"
    if con.get("constituency_phone"):
        person["telephone"] = con["constituency_phone"]
    if con.get("website"):
        person["sameAs"] = [con["website"]]

    json_ld = {
        "@context": "https://schema.org",
        "@graph": [
            person,
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "MPCheckUK", "item": "https://mpcheck.uk/"},
                    {"@type": "ListItem", "position": 2, "name": "Directory", "item": "https://mpcheck.uk/directory/"},
                    {"@type": "ListItem", "position": 3, "name": f"{mp.get('name')} ({mp.get('constituency')})", "item": canonical_url},
                ],
            },
        ],
    }
    return json.dumps(json_ld, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def build_mp_profile_page_html(
    mp: dict[str, Any],
    rendered: dict[str, Any],
    profile_res: dict[str, Any],
) -> str:
    mid = int(mp["member_id"])
    name = str(mp.get("name") or f"MP #{mid}")
    constituency = str(mp.get("constituency") or "")
    party = str(mp.get("party") or "Independent")
    page_title = f"{name} ({constituency}) — Expenses, Interests & Voting | MPCheckUK"
    page_desc = (
        f"Explore official IPSA expenses, registered financial interests, voting record, and "
        f"peer-group spending context for {name} ({party}, {constituency}) on MPCheckUK."
    )
    canonical_url = f"https://mpcheck.uk/mp/{mid}"
    feed_url = f"https://mpcheck.uk/mp/{mid}/feed.xml"
    feed_title = f"{name} — MPCheckUK Updates"
    og_image_url = f"https://mpcheck.uk/mp/{mid}/og.png"
    og_image_alt = f"MPCheckUK summary card for {name}, MP for {constituency} ({party})"
    json_ld_str = _build_mp_jsonld(mp, canonical_url, og_image_url, page_desc)

    banner_html = _esc(rendered["bannerText"])
    banner_title = _esc(rendered.get("bannerTooltip") or rendered["bannerText"])
    last_sync = _esc(rendered["lastSyncStr"])
    has_contact = bool(profile_res.get("hasContactCard"))
    is_limited = bool(profile_res.get("isLimitedNoClaimsMp"))
    insufficient_data = bool(profile_res.get("insufficientData"))

    contact_jump = '<a href="#sec-mp-contact">Contact MP</a>' if has_contact else ""
    if is_limited:
        jump_links = (
            '<a href="#sec-overview">1. Overview &amp; Context</a>\n'
            f'          {contact_jump}\n'
            '          <a href="#sec-expenses">2. Expenses &amp; Peer Band</a>\n'
            '          <a href="#sec-interests">3. Declared Interests</a>\n'
            '          <a href="#sec-activity">4. Activity &amp; Voting</a>\n'
            '          <a href="#sec-sources">5. Sources &amp; Corrections</a>'
        )
    else:
        jump_links = (
            '<a href="#sec-overview">1. Overview &amp; Context</a>\n'
            f'          {contact_jump}\n'
            '          <a href="#sec-expenses">2. Discretionary Expenses</a>\n'
            '          <a href="#sec-staffing">3. Demand-Led &amp; Staffing</a>\n'
            '          <a href="#sec-interests">4. Declared Interests</a>\n'
            '          <a href="#sec-activity">5. Activity &amp; Voting</a>\n'
            '          <a href="#sec-sources">6. Sources &amp; Corrections</a>'
        )

    share_disabled = " disabled" if insufficient_data else ""
    share_label = (
        "Share Card Unavailable (Insufficient Data)"
        if insufficient_data
        else "Download / Copy Share Card (PNG)"
    )

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{_esc(page_title)}</title>
  <meta name="description" content="{_esc(page_desc)}" />
  <link rel="canonical" href="{_esc(canonical_url)}" />
  <link rel="alternate" type="application/rss+xml" title="{_esc(feed_title)}" href="{_esc(feed_url)}" />
  <meta property="og:type" content="profile" />
  <meta property="og:site_name" content="MPCheckUK" />
  <meta property="og:title" content="{_esc(page_title)}" />
  <meta property="og:description" content="{_esc(page_desc)}" />
  <meta property="og:url" content="{_esc(canonical_url)}" />
  <meta property="og:image" content="{_esc(og_image_url)}" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta property="og:image:alt" content="{_esc(og_image_alt)}" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{_esc(page_title)}" />
  <meta name="twitter:description" content="{_esc(page_desc)}" />
  <meta name="twitter:image" content="{_esc(og_image_url)}" />
  <script type="application/ld+json">{json_ld_str}</script>
  <link rel="icon" href="/favicon.ico" sizes="any" />
  <link rel="icon" type="image/svg+xml" href="/favicon.svg" />
  <link rel="icon" type="image/png" sizes="48x48" href="/favicon-48x48.png" />
  <link rel="icon" type="image/png" sizes="96x96" href="/favicon-96x96.png" />
  <link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png" />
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
      <div id="dataBannerText" class="data-banner-line" title="{banner_title}">{banner_html}</div>
    </div>
  </div>

  <header class="site-header">
    <div class="container">
      <div class="header-top-row">
        <a href="/" id="brandHomeLink" class="brand-link">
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
            <h1 class="brand-title">{_esc(name)} ({_esc(constituency)})</h1>
            <p class="brand-sub">MPCheckUK — Official UK Parliament &amp; IPSA profile</p>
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
        <a href="/directory/" class="nav-btn">Directory</a>
        <a href="/#compare" class="nav-btn">Compare MPs</a>
        <a href="/methodology.html" class="nav-btn">Methodology</a>
        <a href="/#about-methodology" class="nav-btn">About &amp; FAQ</a>
        <a href="/#contact" class="nav-btn">Contact</a>
      </nav>
    </div>
  </header>

  <main id="mainContent" class="container main-content" tabindex="-1">
    <form action="/" method="get" class="profile-search-form" role="search" aria-label="Search another UK MP">
      <label for="profilePageSearchInput" class="sr-only">Search another MP by name, constituency, or UK postcode</label>
      <input id="profilePageSearchInput" name="q" type="search" placeholder="Search another MP by name, constituency, or UK postcode..." />
      <button type="submit" class="btn-secondary">Find MP</button>
    </form>

    <section id="view-profile" class="view-section" aria-label="MP Profile">
      <div class="profile-top-bar">
        <a href="/" id="backToDirectoryBtn" class="btn-secondary">← Back to MP Directory</a>
        <div style="display: flex; gap: 0.5rem; flex-wrap: wrap;">
          <a href="/#compare" id="compareThisMpBtn" class="btn-secondary">Compare with another MP</a>
          <button type="button" id="openShareCardBtn" class="btn-secondary"{share_disabled}>{_esc(share_label)}</button>
        </div>
      </div>

      <nav class="section-jump-nav" aria-label="Profile sections">
        {jump_links}
      </nav>

      <div id="profileContainer" data-prerendered-mp-id="{mid}">{profile_res["html"]}</div>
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
        <span>Data Updated: {last_sync} UTC</span>
        <span>Contains Parliamentary information licensed under the Open Parliament Licence v3.0 &middot; IPSA Publication Terms &middot; <a href="/#contact">Corrections &amp; Contact</a></span>
      </div>
    </div>
  </footer>

  <dialog id="shareModal" class="civic-modal" aria-labelledby="shareModalTitle">
    <div class="modal-header">
      <h2 id="shareModalTitle">MPCheckUK Neutral Summary Card (1200&times;630 PNG)</h2>
      <button type="button" id="closeShareModalBtn" class="btn-secondary" aria-label="Close dialog">Close</button>
    </div>
    <div class="modal-body">
      <img id="sharePreviewImg" class="share-preview-img" alt="Neutral factual summary card preview for the selected MP" />
      <canvas id="shareCanvas" width="1200" height="630" hidden></canvas>
      <div class="modal-actions">
        <button type="button" id="downloadSharePngBtn" class="btn-secondary">Download PNG Card</button>
        <button type="button" id="copyShareImageBtn" class="btn-secondary">Copy Card Image</button>
        <button type="button" id="copyShareTextBtn" class="btn-secondary">Copy Factual Summary Text</button>
      </div>
    </div>
  </dialog>

  <div id="infoTipPopover" class="info-tip-popover" role="tooltip" hidden></div>
  <div id="toast" class="toast" hidden role="status" aria-live="polite"></div>

  <script src="/templates.js" defer></script>
  <script src="/app.js" defer></script>
</body>
</html>
"""


def _build_directory_shell(
    page_title: str,
    heading: str,
    subtitle: str,
    description: str,
    canonical_url: str,
    body_html: str,
    rendered: dict[str, Any],
) -> str:
    banner_html = _esc(rendered["bannerText"])
    banner_title = _esc(rendered.get("bannerTooltip") or rendered["bannerText"])
    last_sync = _esc(rendered["lastSyncStr"])
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{_esc(page_title)}</title>
  <meta name="description" content="{_esc(description)}" />
  <link rel="canonical" href="{_esc(canonical_url)}" />
  <meta property="og:type" content="website" />
  <meta property="og:site_name" content="MPCheckUK" />
  <meta property="og:title" content="{_esc(page_title)}" />
  <meta property="og:description" content="{_esc(description)}" />
  <meta property="og:url" content="{_esc(canonical_url)}" />
  <meta property="og:image" content="https://mpcheck.uk/og-default.png" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta property="og:image:alt" content="MPCheckUK — Official UK Parliament &amp; IPSA Reference" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{_esc(page_title)}" />
  <meta name="twitter:description" content="{_esc(description)}" />
  <meta name="twitter:image" content="https://mpcheck.uk/og-default.png" />
  <link rel="icon" href="/favicon.ico" sizes="any" />
  <link rel="icon" type="image/svg+xml" href="/favicon.svg" />
  <link rel="icon" type="image/png" sizes="48x48" href="/favicon-48x48.png" />
  <link rel="icon" type="image/png" sizes="96x96" href="/favicon-96x96.png" />
  <link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png" />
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
      <div id="dataBannerText" class="data-banner-line" title="{banner_title}">{banner_html}</div>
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
            <h1 class="brand-title">{_esc(heading)}</h1>
            <p class="brand-sub">{_esc(subtitle)}</p>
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
        <a href="/directory/" class="nav-btn" aria-current="page">Directory</a>
        <a href="/#compare" class="nav-btn">Compare MPs</a>
        <a href="/methodology.html" class="nav-btn">Methodology</a>
        <a href="/#about-methodology" class="nav-btn">About &amp; FAQ</a>
        <a href="/#contact" class="nav-btn">Contact</a>
      </nav>
    </div>
  </header>

  <main id="mainContent" class="container main-content" tabindex="-1">
    {body_html}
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
        <span>Data Updated: {last_sync} UTC</span>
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


def _initials(name: str) -> str:
    parts = [p for p in str(name or "").strip().split() if p]
    if not parts:
        return "MP"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def _render_mp_link_list_html(mps: list[dict[str, Any]]) -> str:
    items = []
    for m in mps:
        mid = int(m["member_id"])
        raw_name = m.get("name") or f"MP #{mid}"
        name = _esc(raw_name)
        const = _esc(m.get("constituency") or "")
        party = _esc(m.get("party") or "Independent")
        thumb_url = _esc(
            m.get("thumbnail_url")
            or f"https://members-api.parliament.uk/api/Members/{mid}/Thumbnail"
        )
        initials = _esc(_initials(raw_name))
        items.append(
            f'<li><a href="/mp/{mid}" class="directory-mp-link">'
            f'<span class="directory-mp-avatar">'
            f'<img src="{thumb_url}" alt="" loading="lazy" decoding="async" onerror="this.remove();" />'
            f'<span aria-hidden="true">{initials}</span>'
            f"</span>"
            f'<span class="directory-mp-text">'
            f"<strong>{name}</strong>"
            f'<span class="directory-mp-meta">{const} &middot; {party}</span>'
            f"</span>"
            f"</a></li>"
        )
    return f'<ul class="directory-list-grid">{"".join(items)}</ul>'


def generate_directory_pages(
    mps_doc: dict[str, Any],
    public_dir: Path,
    rendered: dict[str, Any],
) -> int:
    """Write crawlable static HTML directory pages: A-Z index, per-party, and per-distance-band."""
    mps = sorted(
        mps_doc.get("mps") or [],
        key=lambda m: (str(m.get("name") or "").lower(), int(m["member_id"])),
    )
    dir_root = public_dir / "directory"
    party_dir = dir_root / "party"
    band_dir = dir_root / "band"
    party_dir.mkdir(parents=True, exist_ok=True)
    band_dir.mkdir(parents=True, exist_ok=True)

    # Clean stale files in directory/, party/, and band/
    import shutil
    for old_root_item in dir_root.iterdir():
        if old_root_item.is_file() and old_root_item.name != "index.html":
            old_root_item.unlink()
    for old_item in list(party_dir.iterdir()) + list(band_dir.iterdir()):
        if old_item.is_dir():
            shutil.rmtree(old_item)
        else:
            old_item.unlink()

    major_parties = get_major_parties(mps)
    party_links_html = " ".join(
        f'<a href="/directory/party/{_esc(p["slug"])}/" class="btn-secondary">{_esc(p["party"])} ({p["mp_count"]})</a>'
        for p in major_parties
    )
    band_links_html = " ".join(
        f'<a href="/directory/band/{_esc(bslug)}/" class="btn-secondary">{_esc(blabel)}</a>'
        for blabel, bslug in DISTANCE_BANDS
    )

    # Group MPs A-Z by first character of name
    by_letter: dict[str, list[dict[str, Any]]] = {}
    for m in mps:
        ch = str(m.get("name") or "?").strip()[:1].upper()
        letter = ch if "A" <= ch <= "Z" else "#"
        by_letter.setdefault(letter, []).append(m)
    letters = sorted(by_letter.keys())
    az_pills = "".join(
        f'<a href="#az-{_esc(l)}" class="directory-az-pill">{_esc(l)}</a>' for l in letters
    )
    az_sections = "".join(
        f'<section id="az-{_esc(l)}" class="profile-section" aria-labelledby="h-az-{_esc(l)}">'
        f'<h2 id="h-az-{_esc(l)}">{_esc(l)} ({len(by_letter[l])})</h2>'
        f'{_render_mp_link_list_html(by_letter[l])}'
        f"</section>"
        for l in letters
    )

    hub_body = (
        '<section class="profile-section" aria-labelledby="dir-hub-h">'
        '<div class="section-kicker">Plain-Link Directory</div>'
        f'<h2 id="dir-hub-h">Browse All {len(mps):,} Sitting UK MPs</h2>'
        '<p class="kpi-sub">Browse by parliamentary party, Westminster distance band, or alphabetical index below.</p>'
        '<h3 style="margin-top: 0.9rem;">By Major Parliamentary Party</h3>'
        f'<div class="peer-crawl-links-row">{party_links_html}</div>'
        '<h3 style="margin-top: 0.9rem;">By Westminster Distance Band</h3>'
        f'<div class="peer-crawl-links-row">{band_links_html}</div>'
        '<h3 id="az" style="margin-top: 0.9rem;">A–Z Index</h3>'
        f'<nav class="directory-az-nav" aria-label="Alphabetical jump links">{az_pills}</nav>'
        "</section>"
        f"{az_sections}"
    )
    (dir_root / "index.html").write_text(
        _build_directory_shell(
            page_title="UK MP Directory (A–Z, Party & Distance Band) — MPCheckUK",
            heading="UK MP Directory",
            subtitle=f"Complete A–Z, party, and Westminster distance-band index of all {len(mps):,} sitting UK MPs.",
            description=f"Browse all {len(mps):,} sitting UK Members of Parliament by name (A–Z), parliamentary party, or Westminster distance band on MPCheckUK.",
            canonical_url="https://mpcheck.uk/directory/",
            body_html=hub_body,
            rendered=rendered,
        ),
        encoding="utf-8",
    )

    count_written = 1
    for p in major_parties:
        p_mps = [m for m in mps if str(m.get("party") or "").strip() == p["party"]]
        p_body = (
            '<section class="profile-section">'
            '<div class="section-kicker">Parliamentary Party Directory</div>'
            f'<h2>{_esc(p["party"])} ({len(p_mps):,} MPs)</h2>'
            '<p><a href="/directory/" class="btn-secondary">← Back to A–Z Directory</a></p>'
            f"{_render_mp_link_list_html(p_mps)}"
            "</section>"
        )
        p_out_dir = party_dir / p["slug"]
        p_out_dir.mkdir(parents=True, exist_ok=True)
        (p_out_dir / "index.html").write_text(
            _build_directory_shell(
                page_title=f"{p['party']} MPs Directory — MPCheckUK",
                heading=f"{p['party']} MPs",
                subtitle=f"All {len(p_mps):,} sitting {p['party']} Members of Parliament with official expense, interest, and voting profiles.",
                description=f"Directory of all {len(p_mps):,} sitting {p['party']} MPs on MPCheckUK.",
                canonical_url=f"https://mpcheck.uk/directory/party/{p['slug']}/",
                body_html=p_body,
                rendered=rendered,
            ),
            encoding="utf-8",
        )
        count_written += 1

    for blabel, bslug in DISTANCE_BANDS:
        b_mps = [
            m
            for m in mps
            if (
                (m.get("comparison") or {}).get("assigned_band_label")
                or (m.get("comparison") or {}).get("primary_band_candidate")
            )
            == blabel
        ]
        b_body = (
            '<section class="profile-section">'
            '<div class="section-kicker">Westminster Distance Band Directory</div>'
            f'<h2>{_esc(blabel)} ({len(b_mps):,} MPs)</h2>'
            '<p><a href="/directory/" class="btn-secondary">← Back to A–Z Directory</a></p>'
            f"{_render_mp_link_list_html(b_mps)}"
            "</section>"
        )
        b_out_dir = band_dir / bslug
        b_out_dir.mkdir(parents=True, exist_ok=True)
        (b_out_dir / "index.html").write_text(
            _build_directory_shell(
                page_title=f"{blabel} Distance Band MPs — MPCheckUK",
                heading=f"{blabel} MPs",
                subtitle=f"Sitting UK MPs grouped in the {blabel} Westminster distance peer band ({len(b_mps):,} MPs).",
                description=f"Directory of sitting UK MPs in the {blabel} Westminster distance band on MPCheckUK.",
                canonical_url=f"https://mpcheck.uk/directory/band/{bslug}/",
                body_html=b_body,
                rendered=rendered,
            ),
            encoding="utf-8",
        )
        count_written += 1

    return count_written


def prerender_static_pages(
    public_dir: Path = DEFAULT_PUBLIC_DIR,
    mps_json_path: Path | None = None,
    methodology_json_path: Path | None = None,
    templates_js_path: Path | None = None,
) -> dict[str, Any]:
    """Pre-render index.html, methodology.html, llms.txt, ard.json, all /mp/{id}/index.html, and directory pages."""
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
    mp_count = int(rendered["totalCount"])

    index_html = index_path.read_text(encoding="utf-8")
    index_html = _replace_marker_block(index_html, "BANNER", _esc(rendered["bannerText"]))
    index_html = _replace_marker_block(index_html, "MP_COUNT", str(mp_count))
    index_html = _replace_marker_block(index_html, "LEADERS", rendered["leadersHtml"])
    index_html = _replace_marker_block(index_html, "DIRCOUNT", rendered["dirCountHtml"])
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
    write_llms_and_ard(mp_count, public_dir)

    mps = mps_doc.get("mps") or []
    active_mp_dirs = {str(int(m["member_id"])) for m in mps}
    mp_root_dir = public_dir / "mp"
    if mp_root_dir.exists():
        import shutil
        for entry in mp_root_dir.iterdir():
            if entry.is_dir() and entry.name not in active_mp_dirs:
                shutil.rmtree(entry)
    major_party_slugs = [p["slug"] for p in get_major_parties(mps)]
    profile_fragments = _render_mp_profiles_via_node(mps_doc, meth_doc, tpl_path, major_party_slugs)

    page_sizes: list[int] = []
    for mp in mps:
        mid = int(mp["member_id"])
        mp_dir = public_dir / "mp" / str(mid)
        mp_dir.mkdir(parents=True, exist_ok=True)
        prof_html = build_mp_profile_page_html(mp, rendered, profile_fragments[str(mid)])
        encoded_len = len(prof_html.encode("utf-8"))
        if encoded_len > 250 * 1024:
            raise ValueError(f"Pre-rendered MP page /mp/{mid}/index.html exceeds 250 KB limit ({encoded_len} bytes).")
        page_sizes.append(encoded_len)
        (mp_dir / "index.html").write_text(prof_html, encoding="utf-8")

    dir_pages_written = generate_directory_pages(mps_doc, public_dir, rendered)
    avg_bytes = round(sum(page_sizes) / len(page_sizes)) if page_sizes else 0
    max_bytes = max(page_sizes) if page_sizes else 0

    return {
        "banner_text": rendered["bannerText"],
        "last_sync": rendered["lastSyncStr"],
        "next_sync": rendered["nextSyncStr"],
        "ipsa_period": rendered["ipsaPeriod"],
        "index_path": str(index_path),
        "methodology_path": str(methodology_out_path),
        "mp_pages_written": len(page_sizes),
        "mp_page_avg_bytes": avg_bytes,
        "mp_page_max_bytes": max_bytes,
        "directory_pages_written": dir_pages_written,
    }
