/* MPCheckUK Shared Templates, Date Helpers & Escaper (Browser + Node.js) */
(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.MPCheckTemplates = factory();
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const UTC_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  /**
   * Normalise a name, constituency, or party into a URL-safe slug:
   * lowercase, strip diacritics, remove apostrophes, collapse any other
   * non-alphanumeric run to a single hyphen, trim hyphens.
   */
  function slugify(str) {
    return String(str ?? "")
      .normalize("NFKD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase()
      .replace(/['\u2018\u2019`]/g, "")
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "");
  }

  function formatInt(n) {
    return Number(n || 0).toLocaleString("en-GB");
  }

  function formatGBP(amount) {
    const num = Number(amount || 0);
    return new Intl.NumberFormat("en-GB", {
      style: "currency",
      currency: "GBP",
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(num);
  }

  function formatOrdinal(value) {
    const str = String(value);
    const num = Number(value);
    if (!Number.isFinite(num)) return `${str}th`;
    if (str.includes(".")) {
      const dec = str.split(".")[1];
      if (dec.endsWith("11") || dec.endsWith("12") || dec.endsWith("13")) return `${str}th`;
      if (dec.endsWith("1")) return `${str}st`;
      if (dec.endsWith("2")) return `${str}nd`;
      if (dec.endsWith("3")) return `${str}rd`;
      return `${str}th`;
    }
    const absInt = Math.abs(Math.trunc(num));
    const mod100 = absInt % 100;
    if (mod100 >= 11 && mod100 <= 13) return `${str}th`;
    const mod10 = absInt % 10;
    if (mod10 === 1) return `${str}st`;
    if (mod10 === 2) return `${str}nd`;
    if (mod10 === 3) return `${str}rd`;
    return `${str}th`;
  }

  function getInitials(name) {
    const parts = String(name || "").trim().split(/\s+/).filter(Boolean);
    if (!parts.length) return "MP";
    if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  }

  function getPartySlug(partyName) {
    const p = String(partyName || "").toLowerCase();
    if (p.includes("social democratic")) return "sdlp";
    if (p.includes("labour")) return "labour";
    if (p.includes("conservative")) return "conservative";
    if (p.includes("liberal democrat")) return "libdem";
    if (p.includes("scottish national") || p === "snp") return "snp";
    if (p.includes("green")) return "green";
    if (p.includes("reform")) return "reform";
    if (p.includes("plaid cymru")) return "plaid";
    if (p.includes("sinn f")) return "sinnfein";
    if (p.includes("democratic unionist") || p === "dup") return "dup";
    if (p.includes("speaker")) return "speaker";
    if (p.includes("restore")) return "restore";
    if (p.includes("independent")) return "independent";
    return "other";
  }

  function renderPartyBadge(partyName) {
    const slug = getPartySlug(partyName);
    return `<span class="party-pill party-${slug}">${escapeHtml(partyName || "Independent")}</span>`;
  }

  function isYearNotInOffice(yrObj) {
    return Boolean(yrObj && yrObj.in_office === false);
  }

  function getRoleBadges(mp) {
    const badges = [];
    const edge = mp.edge_cases || {};
    if (mp.is_minister) badges.push("Government Minister");
    if (edge.is_speaker_or_deputy) badges.push("Speaker / Deputy Speaker");
    if (edge.is_non_sitting) badges.push("Non-sitting MP");
    if (edge.is_first_year) badges.push("First year in post");
    if (edge.is_2024_intake) badges.push("2024 intake (first term)");
    if (edge.is_part_year) badges.push("Part-year service in 2025-26");
    if ((mp.committee_memberships || []).some((c) => c.is_current)) {
      badges.push("Select Committee Member");
    }
    if (mp.constituency_changed_2024) badges.push("2024 constituency change");
    return badges;
  }

  const INFO_TIPS = {
    iqr: "The middle 50% of comparable peers (25th to 75th percentile), showing the typical spending range without being skewed by extreme outliers.",
    discretionary: "MP office running costs, accommodation, and personal parliamentary travel—the IPSA budget lines used for peer-group comparisons.",
    demandLed: "Constituency caseworker payroll, staff travel, security, disability adjustments, dependant travel, and winding-up costs—always shown separately and excluded from peer comparisons.",
    distanceBand: "Groups MPs by how far their constituency sits from Westminster so travel and accommodation allowances are compared fairly among peers with similar geographic needs.",
    constituencyContext: "Large geographic land areas or high registered electorates can increase constituency travel and casework demand among MPs within the same Westminster distance band.",
    peerEligibility: "Peer comparisons include full-year sitting MPs with complete 2025-26 data. The Commons Speaker, Deputy Speakers, non-sitting MPs (Sinn Féin), and part-year or recent by-election MPs are excluded so peer averages stay fair.",
  };

  function infoTipBtnHtml(label, tipKey) {
    const tip = INFO_TIPS[tipKey] || "";
    return `<button type="button" class="info-tip-btn" aria-label="Explain ${escapeHtml(label)}" data-tip="${escapeHtml(tip)}">?</button>`;
  }

  function buildDirectoryCountHtml(rangeStart, rangeEnd, filteredCount, totalCount, comparableCount) {
    const tipBtn = infoTipBtnHtml("Peer comparison eligibility", "peerEligibility");
    if (filteredCount === 0) {
      return `Showing 0 of ${formatInt(totalCount)} sitting MPs · ${formatInt(comparableCount)} included in peer comparisons ${tipBtn}`;
    }
    if (filteredCount === totalCount) {
      return `Showing ${formatInt(rangeStart)}–${formatInt(rangeEnd)} of ${formatInt(totalCount)} sitting MPs · ${formatInt(comparableCount)} included in peer comparisons ${tipBtn}`;
    }
    return `Showing ${formatInt(rangeStart)}–${formatInt(rangeEnd)} of ${formatInt(filteredCount)} matching MPs (${formatInt(totalCount)} sitting · ${formatInt(comparableCount)} in peer comparisons ${tipBtn})`;
  }

  function getDistanceBandSlug(bandLabel) {
    const raw = String(bandLabel || "").trim();
    if (!raw) return "";
    if (raw === "250+ Miles") return "250-plus-miles";
    return slugify(raw);
  }

  function formatDateShort(isoStr) {
    if (!isoStr) return "N/A";
    const m = String(isoStr).trim().match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (!m) return String(isoStr).slice(0, 10);
    const y = Number(m[1]);
    const mo = Number(m[2]);
    const d = Number(m[3]);
    if (mo < 1 || mo > 12 || d < 1 || d > 31) return String(isoStr).slice(0, 10);
    return `${d} ${UTC_MONTHS[mo - 1]} ${y}`;
  }

  function formatMonthYear(isoStr) {
    if (!isoStr) return "recent by-election";
    const m = String(isoStr).trim().match(/^(\d{4})-(\d{2})/);
    if (!m) return String(isoStr).slice(0, 7);
    const y = Number(m[1]);
    const mo = Number(m[2]);
    if (mo < 1 || mo > 12) return String(isoStr).slice(0, 7);
    return `${UTC_MONTHS[mo - 1]} ${y}`;
  }

  function wasInParliamentOnDate(mp, dateStr) {
    const d = String(dateStr || "").slice(0, 10);
    if (!d) return true;
    const reps = (mp.representations || [])
      .filter((r) => r && r.start_date)
      .map((r) => ({
        s: String(r.start_date).slice(0, 10),
        e: r.end_date ? String(r.end_date).slice(0, 10) : "9999-12-31",
      }))
      .sort((a, b) => a.s.localeCompare(b.s));
    if (reps.length > 0) {
      const merged = [Object.assign({}, reps[0])];
      for (let i = 1; i < reps.length; i += 1) {
        const prev = merged[merged.length - 1];
        const cur = reps[i];
        if (prev.e === "9999-12-31") continue;
        const curMs = Date.parse(`${cur.s}T00:00:00Z`);
        const prevMs = Date.parse(`${prev.e}T00:00:00Z`);
        const gapDays = (curMs - prevMs) / 86400000;
        if (gapDays <= 90) {
          if (cur.e > prev.e) prev.e = cur.e;
        } else {
          merged.push(Object.assign({}, cur));
        }
      }
      return merged.some((iv) => d >= iv.s && d <= iv.e);
    }
    const seatStart = String(mp.edge_cases?.current_seat_start_date || mp.membership_start_date || "").slice(0, 10);
    return !seatStart || d >= seatStart;
  }

  function formatVoteLabel(mp, v) {
    const raw = String(v.vote || "").trim();
    if (!wasInParliamentOnDate(mp, v.date)) return "Not in Parliament on this date";
    if (raw && raw.toLowerCase() !== "no vote recorded") return raw;
    if (mp.edge_cases?.is_speaker_or_deputy) return "Does not vote (Speaker)";
    if (mp.edge_cases?.is_non_sitting) return "Has not taken seat";
    if (mp.is_minister) return "No vote recorded (Minister)";
    return "No vote recorded";
  }

  function formatClaimAmount(amount, row) {
    if (String(row?.status || "").trim().toLowerCase() === "repaid" && Number(amount || 0) === 0) {
      return "Nil (repaid)";
    }
    return formatGBP(amount);
  }

  function hasIpsaRedaction(claims) {
    return (claims || []).some((r) => /\[\*+\]|\[\]\[|\[\s*\]/.test(`${r.details || ""} ${r.short_description || ""}`));
  }

  function getInterestCategoryEntries(ints) {
    const items = (ints?.items || []).filter((it) => !it.is_parent_container && Number(it.amount_gbp || 0) > 0);
    if (!items.length) return [];
    const buckets = {
      "In-kind support & donations": 0,
      "Gifts & hospitality": 0,
      "Employment & royalties": 0,
      "Other / property / shares": 0,
    };
    for (const it of items) {
      const cat = String(it.category || "").toLowerCase();
      const amt = Number(it.amount_gbp || 0);
      if (cat.includes("donation") || cat.includes("support") || cat.includes("sponsorship")) {
        buckets["In-kind support & donations"] += amt;
      } else if (cat.includes("gift") || cat.includes("hospitality") || cat.includes("visit")) {
        buckets["Gifts & hospitality"] += amt;
      } else if (cat.includes("employment") || cat.includes("earning") || cat.includes("royalt")) {
        buckets["Employment & royalties"] += amt;
      } else {
        buckets["Other / property / shares"] += amt;
      }
    }
    return Object.entries(buckets)
      .filter(([, val]) => val > 0)
      .sort((a, b) => b[1] - a[1])
      .map(([label, value]) => ({ label, value }));
  }

  function renderInterestBreakdownListHtml(entries, totalGbp, entryCount = 0) {
    if (!entries.length) {
      if (entryCount > 0) {
        const noun = entryCount === 1 ? "entry" : "entries";
        return `<div class="kpi-value" style="font-size: 1.0rem;">No monetary value declared</div><div class="kpi-sub">${formatInt(entryCount)} non-monetary ${noun} in current Register</div>`;
      }
      return `<div class="kpi-value" style="font-size: 1.05rem;">None declared</div><div class="kpi-sub">No entries in current Register</div>`;
    }
    const itemsHtml = entries
      .map(
        (e) =>
          `<li><span>${escapeHtml(e.label)}</span><span class="interests-breakdown-amt">${formatGBP(e.value)}</span></li>`
      )
      .join("");
    return `
      <ul class="interests-breakdown-list">${itemsHtml}</ul>
      <div class="interests-combined-sub"><span>Combined declared value</span><span class="interests-breakdown-amt">${formatGBP(totalGbp)}</span></div>
    `;
  }

  function formatYearRangeList(years) {
    if (!years.length) return "";
    if (years.length === 1) return years[0];
    return `${years[0]} to ${years[years.length - 1]}`;
  }

  function explainDistanceBand(comp, stats) {
    const band = comp.assigned_band_label;
    const n = stats?.peer_count ? formatInt(stats.peer_count) : null;
    if (comp.comparison_category === "Not enough data to compare") {
      return "";
    }
    if (comp.comparison_stability === "Unstable") {
      return `Constituency sits near a distance-band boundary (${comp.primary_band_candidate || "boundary"}); band label is withheld because peer category changes under alternative band cutoffs.`;
    }
    if (!band || !n) return "";
    if (band === "London") {
      return `Grouped with ${n} MPs whose constituencies sit within 16 miles of Westminster (no second-home accommodation allowance required).`;
    }
    if (band === "Under 100 Miles") {
      return `Grouped with ${n} MPs whose constituencies lie 16–100 miles from Westminster.`;
    }
    if (band === "100–250 Miles") {
      return `Grouped with ${n} MPs whose constituencies lie 100–250 miles from Westminster.`;
    }
    if (band === "250+ Miles") {
      return `Grouped with ${n} MPs whose constituencies lie over 250 miles from Westminster.`;
    }
    return "";
  }

  function formatTelHref(rawPhone) {
    const cleaned = String(rawPhone || "").replace(/[^+\d]/g, "");
    return cleaned ? `tel:${cleaned}` : "";
  }

  function renderMpContactCardHtml(mp) {
    const con = mp.contact || {};
    const email = con.parliamentary_email ? String(con.parliamentary_email).trim() : "";
    const phone = con.constituency_phone ? String(con.constituency_phone).trim() : "";
    const address = con.constituency_address ? String(con.constituency_address).trim() : "";
    const website = con.website ? String(con.website).trim() : "";
    const socials = Array.isArray(con.social_links) ? con.social_links.filter((s) => s && s.url) : [];

    if (!email && !phone && !address && !website && socials.length === 0) {
      return "";
    }

    const items = [];
    if (email) {
      items.push(`
        <div class="mp-contact-item">
          <div class="kpi-label">Parliamentary Email</div>
          <div class="mp-contact-val"><a href="mailto:${escapeHtml(email)}">${escapeHtml(email)}</a></div>
          <p class="mp-contact-note">Note: MPs&#39; offices generally require your full name and constituency postal address to respond.</p>
        </div>
      `);
    }
    if (phone) {
      const telHref = formatTelHref(phone);
      items.push(`
        <div class="mp-contact-item">
          <div class="kpi-label">Constituency Office Phone</div>
          <div class="mp-contact-val">${
            telHref ? `<a href="${escapeHtml(telHref)}">${escapeHtml(phone)}</a>` : escapeHtml(phone)
          }</div>
        </div>
      `);
    }
    if (address) {
      items.push(`
        <div class="mp-contact-item">
          <div class="kpi-label">Constituency Office Address</div>
          <div class="mp-contact-val">${escapeHtml(address)}</div>
        </div>
      `);
    }

    const linkChips = [];
    if (website) {
      linkChips.push(
        `<a href="${escapeHtml(website)}" class="mp-social-chip is-website" target="_blank" rel="noopener noreferrer">Official Website ↗</a>`
      );
    }
    for (const s of socials) {
      linkChips.push(
        `<a href="${escapeHtml(s.url)}" class="mp-social-chip" target="_blank" rel="noopener noreferrer">${escapeHtml(s.platform || "Link")} ↗</a>`
      );
    }
    if (linkChips.length > 0) {
      items.push(`
        <div class="mp-contact-item mp-contact-links-item">
          <div class="kpi-label">Official Website &amp; Verified Social Links</div>
          <div class="mp-social-chips">${linkChips.join("")}</div>
        </div>
      `);
    }

    return `
      <section id="sec-mp-contact" class="profile-section mp-contact-section" aria-labelledby="h-sec-mp-contact">
        <div class="section-kicker">Official UK Parliament Contact</div>
        <h2 id="h-sec-mp-contact">Contact Your MP</h2>
        <div class="mp-contact-grid">
          ${items.join("")}
        </div>
      </section>
    `;
  }

  /**
   * Deterministic plain-English summary generated from data using identical wording rules for every MP.
   */
  function buildMpComparisonSummary(mp) {
    const exp = mp.expenses || {};
    const primaryYr = String(exp.primary_year || "2025-26");
    const primarySum = exp.primary_year_summary || {};
    const comp = mp.comparison || {};
    const stats = comp.peer_group_stats;
    const edge = mp.edge_cases || {};
    const ints = mp.interests || {};
    const act = mp.activity_summary || {};
    const name = mp.name || `MP #${mp.member_id}`;
    const party = mp.party || "Independent";
    const constituency = mp.constituency || "UK Constituency";
    const band = comp.assigned_band_label || comp.primary_band_candidate;

    if (edge.is_non_sitting) {
      return `${name} (${party}, ${constituency}) is a non-sitting MP who has not taken their seat in the House of Commons, does not draw an MP salary, and is excluded from standard MP peer spending comparisons.`;
    }
    if (edge.is_speaker_or_deputy) {
      return `${name} (${party}, ${constituency}) serves as Speaker or Deputy Speaker and is excluded from standard MP peer spending comparisons. For ${primaryYr}, recorded discretionary office and travel costs totalled ${formatGBP(primarySum.discretionary_gbp)}, with ${formatGBP(primarySum.staffing_gbp)} in staffing costs reported separately.`;
    }
    if (primarySum.in_office === false || comp.comparison_category === "Not enough data to compare") {
      const bandClause = band ? ` in the ${band} Westminster distance band` : "";
      return `${name} (${party}, ${constituency}) does not have a full financial year of comparable IPSA claims for ${primaryYr}${bandClause} and is excluded from peer spending comparisons until a full year is published.`;
    }
    const pctText = comp.percentile_rank != null ? `${formatOrdinal(comp.percentile_rank)} percentile` : "unranked";
    const peerN = stats?.peer_count ? ` among ${formatInt(stats.peer_count)} peers` : "";
    const bandDesc =
      comp.comparison_stability === "Unstable"
        ? "near a Westminster distance-band boundary (band label withheld)"
        : `in the ${band || "N/A"} Westminster distance band`;
    const intTotal = Number(ints.total_declared_gbp || 0);
    const intCount = Number(ints.entry_count_counted || 0);
    const intClause = intCount > 0
      ? ` Declared financial interests total ${formatGBP(intTotal)} across ${formatInt(intCount)} counted entries`
      : " No entries are currently counted in the Register of Financial Interests";
    const wqText = act.written_questions_total != null ? `, alongside ${formatInt(act.written_questions_total)} written questions tabled.` : ".";
    return `${name} (${party}, ${constituency}) sits ${bandDesc}. For ${primaryYr}, discretionary office, accommodation, and travel spending totalled ${formatGBP(primarySum.discretionary_gbp)} (${comp.comparison_category}, ${pctText}${peerN}); staffing costs (${formatGBP(primarySum.staffing_gbp)}) are reported separately and excluded from peer comparisons.${intClause}${wqText}`;
  }

  /**
   * Select up to `limit` comparable peers deterministically by nearest percentile rank in the same distance band.
   */
  function selectNearestPeers(mp, allMps, limit = 5) {
    if (!Array.isArray(allMps) || allMps.length === 0) return [];
    const myId = Number(mp.member_id);
    const comp = mp.comparison || {};
    const myBand = comp.assigned_band_label || comp.primary_band_candidate || "";
    const myPct = comp.percentile_rank;

    const candidates = allMps.filter((other) => Number(other.member_id) !== myId);
    if (myPct != null && Number.isFinite(Number(myPct)) && myBand) {
      const sameBandRanked = candidates
        .filter((other) => {
          const oc = other.comparison || {};
          const oBand = oc.assigned_band_label || oc.primary_band_candidate || "";
          return oBand === myBand && oc.percentile_rank != null && Number.isFinite(Number(oc.percentile_rank));
        })
        .sort((a, b) => {
          const da = Math.abs(Number(a.comparison.percentile_rank) - Number(myPct));
          const db = Math.abs(Number(b.comparison.percentile_rank) - Number(myPct));
          if (da !== db) return da - db;
          return Number(a.member_id) - Number(b.member_id);
        });
      if (sameBandRanked.length > 0) return sameBandRanked.slice(0, limit);
    }

    const sameBandAny = myBand
      ? candidates.filter((other) => {
          const oc = other.comparison || {};
          return (oc.assigned_band_label || oc.primary_band_candidate || "") === myBand;
        })
      : [];
    const pool = sameBandAny.length > 0 ? sameBandAny : candidates;
    return pool.sort((a, b) => Number(a.member_id) - Number(b.member_id)).slice(0, limit);
  }

  function renderStaticInterestsMountHtml(mp, defaultRows = 5) {
    const ints = mp.interests || {};
    const interestItems = ints.items || [];
    const sorted = [...interestItems].sort((a, b) =>
      String(b.registration_date || "").localeCompare(String(a.registration_date || ""))
    );
    if (sorted.length === 0) {
      return `<div class="empty-state">No active entries in the Register of Members&#39; Financial Interests for this Member ID. <a href="${escapeHtml(mp.source_links?.financial_interests || "")}" target="_blank" rel="noopener noreferrer">Verify on parliament.uk ↗</a></div>`;
    }
    const shown = sorted.slice(0, defaultRows);
    const idEnc = escapeHtml(encodeURIComponent(String(mp.member_id)));
    return `
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Registered</th>
              <th>Official Register Category</th>
              <th>Published Summary &amp; Notices</th>
              <th>Beneficiary</th>
              <th class="num-cell">Amount / Band</th>
              <th>Source</th>
            </tr>
          </thead>
          <tbody>
            ${shown
              .map(
                (it) => `
              <tr>
                <td><code>${escapeHtml(it.registration_date || "—")}</code></td>
                <td><strong>${escapeHtml(it.category)}</strong></td>
                <td>
                  <div>${escapeHtml(it.summary)}</div>
                  <div class="role-badges-row" style="margin-top: 0.3rem;">
                    ${it.is_parent_container ? `<span class="role-chip">Parent record (child payments counted separately)</span>` : ""}
                    ${it.late_registration_flag ? `<span class="role-chip">Published &gt;28 days after event (${escapeHtml(it.days_to_register)} days)</span>` : ""}
                    ${it.rectified ? `<span class="role-chip">Standards rectification recorded</span>` : ""}
                  </div>
                </td>
                <td><span class="beneficiary-badge">${escapeHtml(it.beneficiary)}</span></td>
                <td class="num-cell">${
                  it.amount_gbp != null
                    ? formatGBP(it.amount_gbp)
                    : it.amount_band
                      ? escapeHtml(it.amount_band)
                      : "Not stated"
                }</td>
                <td class="source-cell"><a href="${escapeHtml(it.source_url)}" target="_blank" rel="noopener noreferrer">Register ↗</a></td>
              </tr>
            `
              )
              .join("")}
          </tbody>
        </table>
      </div>
      ${
        sorted.length > defaultRows
          ? `<div style="display: flex; align-items: center; justify-content: space-between; gap: 0.75rem; margin-top: 0.65rem; flex-wrap: wrap;">
              <span class="kpi-sub">Showing ${formatInt(shown.length)} of ${formatInt(sorted.length)} registered interests (most recent first). Full JSON: <a href="/api/v1/mp/${idEnc}.json">/api/v1/mp/${idEnc}.json</a>.</span>
              <button type="button" id="toggleInterestsBtn" class="btn-secondary">Show All (${formatInt(sorted.length)} interests)</button>
            </div>`
          : ""
      }
    `;
  }

  function renderStaticActivityMountHtml(mp, maxVotes = 15) {
    const allVotes = (mp.votes || []).slice(0, maxVotes);
    const comms = (mp.committee_memberships || []).filter((c) => c.is_current);
    const idEnc = escapeHtml(encodeURIComponent(String(mp.member_id)));
    if (allVotes.length === 0 && comms.length === 0) {
      return `<p class="compact-notice">No recent Commons divisions or active committee memberships recorded for this snapshot. <a href="/api/v1/mp/${idEnc}.json">View MP JSON snapshot</a>.</p>`;
    }
    const votesPart = allVotes.length > 0
      ? `<div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr><th>Date</th><th>Division</th><th>Recorded Vote</th><th>Division Result</th><th>Source</th></tr>
            </thead>
            <tbody>
              ${allVotes
                .map(
                  (v) => `
                <tr>
                  <td><code>${escapeHtml(v.date || "—")}</code></td>
                  <td>${escapeHtml(v.title)}</td>
                  <td class="vote-cell"><strong>${escapeHtml(formatVoteLabel(mp, v))}</strong></td>
                  <td class="division-result-cell">Ayes ${formatInt(v.aye_count)} / Noes ${formatInt(v.no_count)}</td>
                  <td class="source-cell"><a href="${escapeHtml(v.source_url)}" target="_blank" rel="noopener noreferrer">Parliament Votes ↗</a></td>
                </tr>
              `
                )
                .join("")}
            </tbody>
          </table>
        </div>`
      : "";
    const commPart = comms.length > 0
      ? `<p class="kpi-sub" style="margin-top: 0.6rem;"><strong>Active Select Committees:</strong> ${comms.map((c) => escapeHtml(c.name)).join(" · ")}</p>`
      : "";
    return `${votesPart}${commPart}`;
  }

  function renderProfilePeerLinksSectionHtml(mp, allMps, majorPartySlugs) {
    const bandLabel = mp.comparison?.assigned_band_label || mp.comparison?.primary_band_candidate || "";
    const bandSlug = getDistanceBandSlug(bandLabel);
    const partyName = String(mp.party || "Independent").trim();
    const partySlug = slugify(partyName);
    const hasPartyPage = majorPartySlugs instanceof Set
      ? majorPartySlugs.has(partySlug)
      : Array.isArray(majorPartySlugs) && majorPartySlugs.includes(partySlug);

    const peers = selectNearestPeers(mp, allMps, 5);
    const peerLinksHtml = peers
      .map((p) => {
        const pHref = escapeHtml(`/mp/${encodeURIComponent(String(p.member_id))}`);
        const pct = p.comparison?.percentile_rank;
        const pctNote = pct != null ? ` (${formatOrdinal(pct)} pct)` : "";
        return `<a href="${pHref}" class="peer-crawl-link">${escapeHtml(p.name)} — ${escapeHtml(p.constituency)}${escapeHtml(pctNote)}</a>`;
      })
      .join("");

    return `
      <section id="sec-peer-links" class="profile-section" aria-labelledby="h-sec-peer-links">
        <div class="section-kicker">Explore Related MPs</div>
        <h2 id="h-sec-peer-links" style="margin-bottom: 0.65rem;">Directory &amp; Peer Group Links</h2>
        <div class="peer-crawl-links-row">
          <a href="/directory/" class="btn-secondary">A–Z MP Directory</a>
          ${hasPartyPage ? `<a href="/directory/party/${escapeHtml(encodeURIComponent(partySlug))}/" class="btn-secondary">All ${escapeHtml(partyName)} MPs</a>` : ""}
          ${bandSlug ? `<a href="/directory/band/${escapeHtml(encodeURIComponent(bandSlug))}/" class="btn-secondary">${escapeHtml(bandLabel)} Band MPs</a>` : ""}
        </div>
        ${
          peerLinksHtml
            ? `<div style="margin-top: 0.85rem;">
                <div class="kpi-label" style="margin-bottom: 0.4rem;">Comparable Peers${bandLabel ? ` in ${escapeHtml(bandLabel)}` : ""}</div>
                <div class="peer-crawl-grid">${peerLinksHtml}</div>
              </div>`
            : ""
        }
      </section>
    `;
  }

  function renderProfileBodyHtml(mp, meta, options = {}) {
    const sal = mp.salary;
    const exp = mp.expenses;
    const primaryYr = exp.primary_year;
    const primarySum = exp.primary_year_summary;
    const comp = mp.comparison;
    const stats = comp.peer_group_stats;
    const ints = mp.interests;
    const edge = mp.edge_cases;
    const roles = getRoleBadges(mp);
    const allMps = options.allMps || [];
    const methodology = options.methodology || null;
    const isStaticPrerender = Boolean(options.isStaticPrerender);

    const peerDefText =
      comp.comparison_stability === "Unstable"
        ? `Band label withheld (Unstable between primary and alternative distance bands; candidate band: ${comp.primary_band_candidate || "N/A"})`
        : comp.assigned_band_label
          ? `${comp.assigned_band_label} Westminster distance band (${mp.distance_from_westminster_miles != null ? `${mp.distance_from_westminster_miles} miles from Westminster` : "distance N/A"})`
          : comp.primary_band_candidate
            ? `${comp.primary_band_candidate} distance band (${mp.distance_from_westminster_miles != null ? `${mp.distance_from_westminster_miles} miles from Westminster` : "distance N/A"})`
            : "Westminster distance band unavailable";

    const bandExplanation = explainDistanceBand(comp, stats);
    const primaryNotInOffice = isYearNotInOffice(primarySum);
    const totalAllYearClaims = exp.multi_year.reduce((acc, y) => acc + Number(y.claim_count || 0), 0);
    const isSpeakerExcluded = Boolean(edge.is_speaker_or_deputy);
    const isNonSittingExcluded = Boolean(edge.is_non_sitting) && !isSpeakerExcluded;
    const isRoleExcluded = isSpeakerExcluded || isNonSittingExcluded;
    const nonSittingNoClaims = isNonSittingExcluded && totalAllYearClaims === 0;
    const isLimitedNoClaimsMp = !isRoleExcluded && primaryNotInOffice && totalAllYearClaims === 0;
    const roleExclusionNoticeHtml = isSpeakerExcluded
      ? `<p><strong>Speaker / Deputy Speaker — excluded from standard MP peer comparison.</strong> Expense claims are published normally below; only peer benchmarking is excluded.</p>`
      : isNonSittingExcluded
        ? `<p><strong>Non-sitting MP (abstentionist)</strong> — Member has not taken their seat in the House of Commons, does not draw an MP salary, and is excluded from standard MP peer benchmarking.</p>`
        : "";
    const seatStartMonthYr = formatMonthYear(edge.current_seat_start_date || mp.membership_start_date);
    const seatStartFull = formatDateShort(edge.current_seat_start_date || mp.membership_start_date);
    const interestEntries = getInterestCategoryEntries(ints);
    const interestEntryCount = Number(ints.entry_count_counted || (ints.items || []).length || 0);
    const interestBreakdownHtml = renderInterestBreakdownListHtml(interestEntries, ints.total_declared_gbp, interestEntryCount);
    const candidateBand = comp.primary_band_candidate || comp.assigned_band_label;
    let candidatePeerCount = null;
    if (candidateBand) {
      const fromMeth = methodology?.peer_summary?.primary_band_stats?.[candidateBand]?.peer_count;
      if (fromMeth != null) {
        candidatePeerCount = Number(fromMeth);
      } else if (allMps.length > 0) {
        const c = allMps.filter(
          (m) => m.comparison?.primary_band_candidate === candidateBand && m.edge_cases?.eligible_for_peer_comparison
        ).length;
        candidatePeerCount = c > 0 ? c : null;
      }
    }

    const preOfficeYears = exp.multi_year.filter((y) => isYearNotInOffice(y)).map((y) => y.financial_year);
    const preOfficeRangeStr = formatYearRangeList(preOfficeYears);
    const inOfficeYears = exp.multi_year.filter((y) => !isYearNotInOffice(y));

    const latestInOfficeYearObj = primaryNotInOffice
      ? [...exp.multi_year].reverse().find((y) => !isYearNotInOffice(y)) || null
      : primarySum;
    const headlineYearLabel = latestInOfficeYearObj
      ? `${latestInOfficeYearObj.financial_year}${latestInOfficeYearObj.is_complete_year ? "" : " YTD"}`
      : primaryYr;
    const headlineNoClaimsYet = Boolean(
      latestInOfficeYearObj &&
        !latestInOfficeYearObj.is_complete_year &&
        Number(latestInOfficeYearObj.claim_count || 0) === 0
    );

    const discHeadlineVal = nonSittingNoClaims ? "Not applicable (seat not taken)" : primaryNotInOffice
      ? headlineNoClaimsYet
        ? "No claims published yet"
        : latestInOfficeYearObj
          ? formatGBP(latestInOfficeYearObj.discretionary_gbp)
          : "Not in office"
      : formatGBP(primarySum.discretionary_gbp);
    const isZeroDiscWithStaffing =
      !primaryNotInOffice &&
      !nonSittingNoClaims &&
      Number(primarySum.discretionary_gbp || 0) === 0 &&
      Number(primarySum.staffing_gbp || 0) > 0;
    const discHeadlineSub = nonSittingNoClaims
      ? "Member has not taken their seat"
      : primaryNotInOffice
        ? `Seat started ${seatStartMonthYr} · IPSA publishes with a reporting lag`
        : isZeroDiscWithStaffing
          ? "No discretionary claims recorded; staffing costs are published separately."
          : "Office, Accommodation &amp; MP Travel · Net paid after recorded repayments &amp; amendments in IPSA CSVs";

    const staffHeadlineVal = nonSittingNoClaims ? "Not applicable (seat not taken)" : primaryNotInOffice
      ? headlineNoClaimsYet
        ? "No claims published yet"
        : latestInOfficeYearObj
          ? formatGBP(latestInOfficeYearObj.staffing_gbp)
          : "Not in office"
      : formatGBP(primarySum.staffing_gbp);
    const staffHeadlineSub = nonSittingNoClaims ? "Member has not taken their seat" : primaryNotInOffice
      ? `Excluded from peer comparisons · IPSA reporting lag`
      : "Excluded from peer comparisons";

    const demandHeadlineVal = nonSittingNoClaims ? "Not applicable (seat not taken)" : primaryNotInOffice
      ? headlineNoClaimsYet
        ? "No claims published yet"
        : latestInOfficeYearObj
          ? formatGBP(latestInOfficeYearObj.demand_led_gbp)
          : "Not in office"
      : formatGBP(primarySum.demand_led_gbp);

    const yoy = exp.yoy_trend_2024_25_to_2025_26 || {};
    const earliestStr = String(mp.earliest_commons_start_date || mp.membership_start_date || "").slice(0, 10);
    const is2024Intake = Boolean(edge.is_2024_intake || (earliestStr && earliestStr >= "2024-07-04"));
    const isFullYearBaseline = Boolean(yoy.is_full_year_baseline && !is2024Intake);

    let yoyPillHtml = "";
    if (!nonSittingNoClaims && !headlineNoClaimsYet) {
      if (is2024Intake) {
        const isJul2024 = earliestStr === "2024-07-04";
        yoyPillHtml = `<span class="role-chip yoy-pill">${isJul2024 ? "Partial baseline year (elected Jul 2024)" : "Partial baseline year (elected after Jul 2024)"}</span>`;
      } else if (!isFullYearBaseline) {
        const prevYrObj = (exp.multi_year || []).find((y) => y.financial_year === "2024-25");
        if (prevYrObj && Number(prevYrObj.days_in_office || 0) > 0 && Number(prevYrObj.days_in_office || 0) < 330) {
          yoyPillHtml = `<span class="role-chip yoy-pill">Partial baseline year (${formatInt(prevYrObj.days_in_office)} days in 2024-25)</span>`;
        }
      } else if (isFullYearBaseline && yoy.change_pct != null && yoy.change_gbp != null) {
        const sign = yoy.change_pct >= 0 ? "+" : "";
        const gbpSign = yoy.change_gbp >= 0 ? "+" : "-";
        const absGbp = formatGBP(Math.abs(yoy.change_gbp));
        yoyPillHtml = `<span class="role-chip yoy-pill">2024-25 → 2025-26: ${sign}${Number(yoy.change_pct).toFixed(1)}% (${gbpSign}${absGbp})</span>`;
      }
    }

    const chartYears = [...inOfficeYears].reverse().filter((y) => y && (y.is_complete_year || Number(y.claim_count || 0) > 0));
    const chartMax = Math.max(...chartYears.map((y) => Math.max(0, Number(y.discretionary_gbp || 0))), 1);
    const renderTrendChartHtml = () => {
      if (chartYears.length < 2) return "";
      const w = 440;
      const h = 116;
      const padX = 48;
      const topPad = 24;
      const baseLineY = 86;
      const plotH = baseLineY - topPad;
      const step = chartYears.length > 1 ? (w - padX * 2) / (chartYears.length - 1) : 0;
      const barW = 34;

      const pts = chartYears.map((y, idx) => {
        const val = Math.max(0, Number(y.discretionary_gbp || 0));
        const x = chartYears.length === 1 ? w / 2 : padX + idx * step;
        const barH = val > 0 ? Math.max(4, Math.round((val / chartMax) * plotH)) : 2;
        const topY = baseLineY - barH;
        const isYtd = y.is_complete_year === false;
        const shortLabel = val >= 1000 ? `£${(val / 1000).toFixed(1)}k` : `£${Math.round(val)}`;
        return { y, val, x, barH, topY, isYtd, shortLabel };
      });

      const completePts = pts.filter((p) => !p.isYtd);
      const polyStr = completePts.length >= 2 ? completePts.map((p) => `${p.x.toFixed(1)},${p.topY.toFixed(1)}`).join(" ") : "";

      return `
        <div class="trend-chart-wrap">
          <svg class="trend-svg" viewBox="0 0 ${w} ${h}" role="img" aria-label="Multi-year discretionary expense trajectory for ${escapeHtml(mp.name)}">
            <line x1="${padX - 24}" y1="${baseLineY}" x2="${w - padX + 24}" y2="${baseLineY}" class="trend-axis" />
            ${pts
              .map((p) =>
                p.isYtd
                  ? `<rect x="${(p.x - barW / 2).toFixed(1)}" y="${p.topY.toFixed(1)}" width="${barW}" height="${p.barH}" rx="4" class="trend-bar-ytd" />`
                  : `<rect x="${(p.x - barW / 2).toFixed(1)}" y="${p.topY.toFixed(1)}" width="${barW}" height="${p.barH}" rx="4" class="trend-bar-complete" />`
              )
              .join("")}
            ${polyStr ? `<polyline points="${polyStr}" fill="none" class="trend-line-complete" />` : ""}
            ${pts
              .map(
                (p) => `
              <circle cx="${p.x.toFixed(1)}" cy="${p.topY.toFixed(1)}" r="${p.isYtd ? 3 : 3.8}" class="${p.isYtd ? "trend-dot-ytd" : "trend-dot-complete"}" />
              <text x="${p.x.toFixed(1)}" y="${Math.max(12, p.topY - 7).toFixed(1)}" text-anchor="middle" class="trend-val-label">${escapeHtml(p.shortLabel)}</text>
              <text x="${p.x.toFixed(1)}" y="${baseLineY + 14}" text-anchor="middle" class="trend-yr-label">${escapeHtml(p.y.financial_year)}${p.isYtd ? " YTD" : ""}</text>
            `
              )
              .join("")}
          </svg>
        </div>
      `;
    };

    const setupYears = inOfficeYears.filter((y) => y.financial_year === "2024-25" || y.financial_year === "2025-26");
    const hasSetupData = setupYears.some((y) => y.setup_spend_gbp != null);
    const totalSetup2426 = setupYears.reduce((acc, y) => acc + Number(y.setup_spend_gbp || 0), 0);
    const hasNegSetup = setupYears.some((y) => Number(y.setup_spend_gbp || 0) < 0);
    const setupContextHtml =
      (is2024Intake || totalSetup2426 >= 3000 || hasNegSetup) && hasSetupData && setupYears.length > 0
        ? `
          <div class="setup-context-box">
            <div class="setup-context-title">${is2024Intake ? "2024 Intake Setup vs. Ongoing Operational Spend" : "Office Equipment &amp; Refurbishment (Setup) Context"}</div>
            <div class="setup-context-grid">
              ${setupYears
                .map((y) => {
                  const disc = Number(y.discretionary_gbp || 0);
                  const setup = Number(y.setup_spend_gbp || 0);
                  const ongoing = Math.round((disc - setup) * 100) / 100;
                  const creditNote = setup < 0 ? ` <span class="setup-credit-note">(net of credit/refund)</span>` : "";
                  return `
                    <div class="setup-context-item">
                      <strong>${escapeHtml(y.financial_year)}</strong>:
                      Setup (equipment &amp; refurbishment) <strong>${formatGBP(setup)}</strong>${creditNote} ·
                      Ongoing operational <strong>${formatGBP(ongoing)}</strong>
                    </div>
                  `;
                })
                .join("")}
            </div>
            <div class="kpi-sub" style="margin-top: 0.3rem;">
              Sums IPSA <code>equipment - purchase</code> and <code>maintenance, redecorations</code> claims for context; setup costs remain included in discretionary totals and peer percentiles.
            </div>
          </div>
        `
        : "";

    const maxYearDisc = Math.max(...inOfficeYears.map((y) => Number(y.discretionary_gbp || 0)), 1);
    const multiYearRowsHtml = inOfficeYears
      .map((y) => {
        if (!y.is_complete_year && Number(y.claim_count || 0) === 0) {
          return `
            <tr>
              <td><strong>${escapeHtml(y.financial_year)}</strong> <span class="role-chip">In progress (YTD)</span></td>
              <td colspan="4">
                <strong>No claims published yet</strong>
                <span class="kpi-sub" style="margin-left: 0.45rem;">IPSA publishes with a reporting lag</span>
              </td>
              <td class="num-cell" style="color: var(--text-muted);">—</td>
            </tr>
          `;
        }
        const discVal = Number(y.discretionary_gbp || 0);
        const zeroDiscYearWithStaff = discVal === 0 && Number(y.staffing_gbp || 0) > 0;
        const w = discVal > 0 ? Math.max(2, Math.round((discVal / maxYearDisc) * 100)) : 0;
        return `
          <tr>
            <td><strong>${escapeHtml(y.financial_year)}</strong>${y.is_complete_year ? "" : " <span class='role-chip'>In progress (YTD)</span>"}</td>
            <td class="num-cell">${formatGBP(y.discretionary_gbp)}</td>
            <td>
              ${
                zeroDiscYearWithStaff
                  ? `<span class="kpi-sub" style="margin: 0;">No discretionary claims recorded; staffing costs are published separately.</span>`
                  : `<div class="pct-track" role="img" aria-label="${escapeHtml(y.financial_year)} discretionary expenses: ${formatGBP(y.discretionary_gbp)}"><div class="pct-fill" style="width: ${w}%;"></div></div>`
              }
            </td>
            <td class="num-cell">${formatGBP(y.staffing_gbp)}</td>
            <td class="num-cell">${formatGBP(y.demand_led_gbp)}</td>
            <td class="num-cell">${formatInt(y.claim_count)}</td>
          </tr>
        `;
      })
      .join("");

    const driversHtml =
      (exp.one_off_drivers || []).length > 0
        ? `<ul>${exp.one_off_drivers.map((d) => `<li>${escapeHtml(d)}</li>`).join("")}</ul>`
        : `<p class="kpi-sub">No automated one-off expense drivers flagged for ${escapeHtml(primaryYr)}.</p>`;

    const idEnc = escapeHtml(encodeURIComponent(String(mp.member_id)));
    const staffingMountHtml = headlineNoClaimsYet
      ? `<div id="staffingTableMount"></div>`
      : isStaticPrerender
        ? `<div id="staffingTableMount"><p class="compact-notice">Full individual staffing and demand-led IPSA claim lines are available in <a href="/data/claims/${idEnc}.json">the MP claims dataset</a>.</p></div>`
        : `<div id="staffingTableMount"><p class="compact-notice" role="status" aria-live="polite">Loading individual staffing and demand-led IPSA records...</p></div>`;

    const claimsMountHtml = isStaticPrerender
      ? `<div id="claimsTableMount"><p class="compact-notice">Individual IPSA claim lines are available in <a href="/data/claims/${idEnc}.json">the MP claims JSON</a> and <a href="/api/v1/mp/${idEnc}.json">Open Data API v1</a>.</p></div>`
      : `<div id="claimsTableMount"><p class="compact-notice" role="status" aria-live="polite">Loading individual IPSA claim lines...</p></div>`;

    const interestItems = ints.items || [];
    const overlapNotes = ints.committee_overlap_notes || [];
    const isRecentEntryOrReturn = Boolean(
      edge.is_first_year ||
        primaryNotInOffice ||
        (edge.current_seat_start_date && String(edge.current_seat_start_date).slice(0, 10) >= "2025-04-01")
    );
    const lateTimingNote = isRecentEntryOrReturn
      ? "Published >28 days after receipt/event (includes initial declarations upon entering/returning to Parliament)."
      : "Published >28 days after receipt/event based on Register dates.";

    const emis = mp.emissions || { total_kg_co2e: 0, total_tonnes_co2e: 0, flight_count: 0, methodology_label: "Estimated CO2e (UK Gov DESNZ factors)" };
    const totalSections = isLimitedNoClaimsMp ? 5 : 6;
    const activitySectionNum = isLimitedNoClaimsMp ? 4 : 5;
    const actSum = mp.activity_summary || null;
    const actWinStart = actSum?.division_window_start || "2024-07-04";
    const actPart = Number(actSum?.divisions_participated || 0);
    const actElig = Number(actSum?.eligible_divisions || 0);
    const actPct = actElig > 0 ? ((actPart / actElig) * 100).toFixed(1) : null;
    const actWqTotal = Number(actSum?.written_questions_total || 0);
    const actCommCount = actSum != null
      ? Number(actSum.active_committee_count || 0)
      : (mp.committee_memberships || []).filter((c) => c.is_current).length;

    const mpContactHtml = renderMpContactCardHtml(mp);
    const summarySentence = buildMpComparisonSummary(mp);
    const peerLinksSectionHtml = options.includePeerLinks === false
      ? ""
      : renderProfilePeerLinksSectionHtml(mp, allMps, options.majorPartySlugs);

    const html = `
      <!-- SECTION 1: MEMBER OVERVIEW & CONTEXT -->
      <section id="sec-overview" class="profile-section" aria-labelledby="h-sec-1">
        <div class="section-kicker">Section 1 of ${totalSections}</div>
        <div class="member-overview-head">
          <div class="member-overview-id">
            <div class="profile-avatar">
              ${
                mp.thumbnail_url
                  ? `<img src="${escapeHtml(mp.thumbnail_url)}" alt="${escapeHtml(mp.name)}" loading="eager" decoding="async" onerror="this.remove();" />`
                  : ""
              }
              <span aria-hidden="true">${escapeHtml(getInitials(mp.name))}</span>
            </div>
            <div>
              <h2 id="h-sec-1" style="margin: 0;">${escapeHtml(mp.name)}</h2>
              <div class="role-badges-row" style="margin-top: 0.35rem; align-items: center;">
                ${renderPartyBadge(mp.party)}
                <span class="mp-sub"><strong>${escapeHtml(mp.constituency)}</strong> · Parliament Member ID <code>#${escapeHtml(String(mp.member_id))}</code></span>
              </div>
              <p class="kpi-sub" style="margin: 0.25rem 0 0;">
                Commons start: <code>${escapeHtml(mp.earliest_commons_start_date || "N/A")}</code> ·
                Current seat start: <code>${escapeHtml(edge.current_seat_start_date || mp.membership_start_date || "N/A")}</code>
                ${edge.tenure_years != null ? ` (${escapeHtml(String(edge.tenure_years))} years since first elected)` : ""}
              </p>
              ${edge.tenure_note ? `<p class="tenure-note">${escapeHtml(String(edge.tenure_note).replace(/,([^\s\d])/g, ", $1"))}</p>` : ""}
              <div class="role-badges-row">
                ${roles.length ? roles.map((r) => `<span class="role-chip">${escapeHtml(r)}</span>`).join("") : `<span class="role-chip">Backbench MP</span>`}
              </div>
            </div>
          </div>
        </div>

        <p id="profileComparisonSummary" class="profile-comparison-summary">${escapeHtml(summarySentence)}</p>

        <div class="profile-overview-spectrum">
          ${renderPercentileBarHtml(mp, true, true)}
        </div>

        <div class="constituency-context-card" aria-label="Constituency geography and electorate context">
          <div class="constituency-context-grid">
            <div class="constituency-context-metric">
              <span class="kpi-label">Westminster Distance${infoTipBtnHtml("Westminster Distance Band", "distanceBand")}</span>
              <span class="constituency-context-val">${
                mp.distance_from_westminster_miles != null ? `${escapeHtml(String(mp.distance_from_westminster_miles))} mi` : "N/A"
              }</span>
              <span class="kpi-sub">${escapeHtml(
                comp.comparison_stability === "Unstable"
                  ? "Unstable across band cutoffs"
                  : comp.assigned_band_label || comp.primary_band_candidate || "Distance band N/A"
              )}</span>
            </div>
            <div class="constituency-context-metric">
              <span class="kpi-label">Registered Electorate</span>
              <span class="constituency-context-val">${mp.electorate != null ? formatInt(mp.electorate) : "N/A"}</span>
              <span class="kpi-sub">${mp.gssCode ? `ONS GSS <code>${escapeHtml(mp.gssCode)}</code>` : "ONS Electoral Statistics"}</span>
            </div>
            <div class="constituency-context-metric">
              <span class="kpi-label">Constituency Area</span>
              <span class="constituency-context-val">${
                mp.areaKm2 != null
                  ? `${Number(mp.areaKm2).toLocaleString("en-GB", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} km²`
                  : "N/A"
              }</span>
              <span class="kpi-sub">Post-2024 boundary land area</span>
            </div>
            <div class="constituency-context-metric">
              <span class="kpi-label">Elector Density${infoTipBtnHtml("Constituency Geography & Electorate", "constituencyContext")}</span>
              <span class="constituency-context-val">${
                mp.electorDensityKm2 != null
                  ? `${
                      Number(mp.electorDensityKm2) >= 100
                        ? formatInt(Math.round(Number(mp.electorDensityKm2)))
                        : Number(mp.electorDensityKm2).toFixed(1)
                    } / km²`
                  : "N/A"
              }</span>
              <span class="kpi-sub">Registered electors per km²</span>
            </div>
          </div>
          <p class="constituency-context-note">
            Geographic land area and registered electorate help contextualise constituency travel and casework demand among MPs within the same Westminster distance band.
          </p>
        </div>

        <div id="sec-context" class="context-box" style="margin-bottom: 1.15rem;">
          <h3>How to Read This Data</h3>
          <p>
            <strong>What this shows:</strong> How an MP’s office, accommodation, and travel costs compare with peers at a similar distance from Westminster, plus their full itemized Register of Interests below.
          </p>
          <p>
            <strong>Important context:</strong> IPSA claims fund legitimate parliamentary work and <strong>do not imply misconduct or waste</strong>. Because Register totals combine personal earnings, gifts, and campaign support, check the Section 4 breakdown below for individual entries.
          </p>
        </div>

        <div class="kpi-grid" style="margin-bottom: 0;">
          <div class="kpi-card">
            <div class="kpi-label">MP Base Salary (${escapeHtml(sal.salary_year)})</div>
            <div class="kpi-value" style="${isNonSittingExcluded ? "font-size: 1.05rem;" : ""}">${isNonSittingExcluded ? "Not drawn (abstentionist MP)" : formatGBP(sal.base_salary_gbp)}</div>
            <div class="kpi-sub">
              ${
                isNonSittingExcluded
                  ? "Sinn Féin MPs do not take their seats or draw an MP salary"
                  : sal.additional_salary_gbp > 0
                  ? `+ ${formatGBP(sal.additional_salary_gbp)} (${escapeHtml(String(sal.additional_salary_reason || "Additional parliamentary salary").replace(/,([^\s\d])/g, ", $1"))})`
                  : sal.is_standard_default
                    ? "IPSA standard MP base rate"
                    : "IPSA Individual Financial Data"
              }
            </div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Discretionary Expenses (${escapeHtml(headlineYearLabel)})${infoTipBtnHtml("Discretionary Expenses", "discretionary")}</div>
            <div class="kpi-value" style="${(headlineNoClaimsYet || nonSittingNoClaims) ? "font-size: 1.05rem;" : ""}">${escapeHtml(discHeadlineVal)}</div>
            <div class="kpi-sub">${discHeadlineSub}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Declared Interests &amp; Support</div>
            ${interestBreakdownHtml}
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Staffing Payroll (${escapeHtml(headlineYearLabel)})</div>
            <div class="kpi-value" style="${(headlineNoClaimsYet || nonSittingNoClaims) ? "font-size: 1.05rem;" : ""}">${escapeHtml(staffHeadlineVal)}</div>
            <div class="kpi-sub">${escapeHtml(staffHeadlineSub)}</div>
          </div>
        </div>
      </section>

      ${mpContactHtml}

      <!-- SECTION 2: DISCRETIONARY EXPENSES IN CONTEXT -->
      <section id="sec-expenses" class="profile-section" aria-labelledby="h-sec-2">
        <div class="section-kicker">Section 2 of ${totalSections}</div>
        <h2 id="h-sec-2">${isLimitedNoClaimsMp ? "Discretionary Expenses, Staffing &amp; Peer Band" : `Discretionary Expenses in Context (${escapeHtml(primaryYr)})`}</h2>

        ${
          isLimitedNoClaimsMp
            ? `
          <div class="limited-data-panel">
            <div><span class="peer-badge">Not enough data to compare yet</span></div>
            <p>
              <strong>${escapeHtml(mp.name)}</strong> was not in the House of Commons during ${escapeHtml(preOfficeRangeStr || "2023-24 to 2025-26")}.
              Their current seat (${escapeHtml(mp.constituency)}) started on <strong>${escapeHtml(seatStartFull)}</strong>.
              No discretionary, staffing, or demand-led IPSA claims have been published yet for <strong>2026–27 YTD</strong> (IPSA publishes business costs with a reporting lag).
            </p>
            <p style="font-size: 0.85rem; color: var(--text-secondary);">
              Once published, constituency staffing payroll and demand-led costs (security, disability assistance, dependant travel) are shown in a separate section and excluded from peer comparisons.
            </p>
            ${
              candidateBand
                ? `<div class="limited-data-band-preview"><strong>Assigned distance band (once a full year is published):</strong> ${escapeHtml(candidateBand)}${candidatePeerCount ? ` (n = ${formatInt(candidatePeerCount)} MPs)` : ""}${mp.distance_from_westminster_miles != null ? ` · ${escapeHtml(String(mp.distance_from_westminster_miles))} miles from Westminster` : ""}.</div>`
                : ""
            }
          </div>
        `
            : `
          ${
            isRoleExcluded
              ? `<div class="limited-data-panel" style="margin-bottom: 1rem;">
                  <div><span class="peer-badge">${isSpeakerExcluded ? "Excluded from peer comparison" : "Not taking seat — excluded from peer comparison"}</span></div>
                  ${roleExclusionNoticeHtml}
                  <div class="limited-data-band-preview">
                    <strong>Estimated Travel CO₂e (${escapeHtml(primaryYr)}):</strong>
                    ${
                      nonSittingNoClaims
                        ? "N/A (seat not taken)"
                        : Number(emis.flight_count || 0) === 0 && Number(emis.total_tonnes_co2e || 0) === 0
                          ? "No flight claims recorded"
                          : `${emis.total_tonnes_co2e.toFixed(2)} t CO₂e (${formatInt(emis.flight_count)} flight record(s) · ${escapeHtml(emis.methodology_label)})`
                    }
                  </div>
                </div>`
              : `${renderPercentileBarHtml(mp, false, true)}
          ${bandExplanation ? `<p class="kpi-sub" style="margin-top: 0.55rem;">${escapeHtml(bandExplanation)}</p>` : ""}

          <div class="kpi-grid" style="margin-top: 1rem;">
            <div class="kpi-card">
              <div class="kpi-label">Peer Group Definition${infoTipBtnHtml("Westminster Distance Band", "distanceBand")}</div>
              <div style="font-weight: 700; font-size: 0.92rem; margin-top: 0.25rem;">${escapeHtml(peerDefText)}</div>
              <div class="kpi-sub">${stats ? `Peer group size: n = ${formatInt(stats.peer_count)}` : `Excluded from ${escapeHtml(primaryYr)} full-year peer comparison`}</div>
            </div>
            <div class="kpi-card">
              <div class="kpi-label">Interquartile Range (IQR)${infoTipBtnHtml("Interquartile Range (25th–75th)", "iqr")}</div>
              <div class="kpi-value" style="font-size: 1.05rem;">${stats ? `${formatGBP(stats.q25_gbp)} – ${formatGBP(stats.q75_gbp)}` : "N/A"}</div>
              <div class="kpi-sub">${stats ? `IQR width: ${formatGBP(stats.iqr_gbp)} · Median: ${formatGBP(stats.median_gbp)}` : "N/A"}</div>
            </div>
            <div class="kpi-card">
              <div class="kpi-label">Peer Min / Max Range</div>
              <div class="kpi-value" style="font-size: 1.05rem;">${stats ? `${formatGBP(stats.min_gbp)} – ${formatGBP(stats.max_gbp)}` : "N/A"}</div>
              <div class="kpi-sub">${stats ? `90th percentile: ${formatGBP(stats.p90_gbp)}` : "N/A"}</div>
            </div>
            <div class="kpi-card">
              <div class="kpi-label">Estimated Travel CO₂e</div>
              <div class="kpi-value" style="font-size: 1.05rem;">${primaryNotInOffice ? "N/A" : Number(emis.flight_count || 0) === 0 && Number(emis.total_tonnes_co2e || 0) === 0 ? "No flight claims recorded" : `${emis.total_tonnes_co2e.toFixed(2)} t CO₂e`}</div>
              <div class="kpi-sub">${primaryNotInOffice ? `Not in office during ${escapeHtml(primaryYr)}` : `${escapeHtml(emis.methodology_label)} (${formatInt(emis.flight_count)} flight record(s))`}</div>
            </div>
          </div>`
          }

          <div class="trend-header-row">
            <h3>Multi-Year Expense Trend</h3>
            ${yoyPillHtml}
          </div>
          ${preOfficeRangeStr ? `<p class="pre-office-note">Not in the House of Commons during <strong>${escapeHtml(preOfficeRangeStr)}</strong>.</p>` : ""}
          ${renderTrendChartHtml()}
          ${setupContextHtml}
          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th>Financial Year</th>
                  <th class="num-cell">Discretionary</th>
                  <th style="min-width: 140px;">Relative Scale</th>
                  <th class="num-cell">Staffing (Excl.)</th>
                  <th class="num-cell">Demand-Led (Excl.)</th>
                  <th class="num-cell">All Claims</th>
                </tr>
              </thead>
              <tbody>${multiYearRowsHtml}</tbody>
            </table>
          </div>

          <h3 style="margin-top: 1.1rem;">Documented One-Off Drivers</h3>
          ${driversHtml}

          <h3 style="margin-top: 1.2rem;">Discretionary Expense Claims (IPSA Budget Lines)</h3>
          <div id="claimsToolbar" class="table-toolbar">
            <select id="claimYearFilter" aria-label="Filter claims by financial year">
              <option value="All">All Financial Years</option>
              ${inOfficeYears.map((y) => `<option value="${escapeHtml(y.financial_year)}">${escapeHtml(y.financial_year)}</option>`).join("")}
            </select>
            <select id="claimCatFilter" aria-label="Filter claims by IPSA budget category">
              <option value="All">All Discretionary IPSA Categories</option>
              <option value="Office Costs">Office Costs</option>
              <option value="Accommodation">Accommodation</option>
              <option value="MP Travel">MP Travel</option>
            </select>
            <input id="claimKwFilter" type="search" placeholder="Search cost type or description..." aria-label="Search claims by keyword" />
          </div>
          ${claimsMountHtml}
        `
        }
      </section>

      ${
        isLimitedNoClaimsMp
          ? ""
          : `
      <!-- SECTION 3: DEMAND-LED & STAFFING COSTS (SHOWN SEPARATELY) -->
      <section id="sec-staffing" class="profile-section" aria-labelledby="h-sec-3">
        <div class="section-kicker">Section 3 of ${totalSections}</div>
        <h2 id="h-sec-3">Demand-Led &amp; Staffing Costs (Excluded from Peer Comparisons)${infoTipBtnHtml("Demand-Led and Staffing Costs", "demandLed")}</h2>
        <div class="context-box" style="margin-bottom: 1rem;">
          <p>
            Constituency caseworker payroll, staff travel, security measures, disability / reasonable adjustments, dependant travel, and winding-up costs are shown here for full transparency and are <strong>excluded from peer comparisons</strong>.
          </p>
        </div>

        <div class="two-col-grid" style="margin-bottom: 1rem;">
          <div class="kpi-card">
            <div class="kpi-label">Staffing Costs (${escapeHtml(headlineYearLabel)})</div>
            <div class="kpi-value" style="${(headlineNoClaimsYet || nonSittingNoClaims) ? "font-size: 1.05rem;" : ""}">${escapeHtml(staffHeadlineVal)}</div>
            <div class="kpi-sub">Staffing payroll, bought-in staffing, staff travel &amp; pooled staffing</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Demand-Led Context Costs (${escapeHtml(headlineYearLabel)})</div>
            <div class="kpi-value" style="${(headlineNoClaimsYet || nonSittingNoClaims) ? "font-size: 1.05rem;" : ""}">${escapeHtml(demandHeadlineVal)}</div>
            <div class="kpi-sub">Security, disability assistance, dependant travel &amp; uncapped demand-led lines</div>
          </div>
        </div>

        ${staffingMountHtml}
      </section>
      `
      }

      <!-- SECTION ${isLimitedNoClaimsMp ? 3 : 4}: DECLARED INTERESTS & SUPPORT -->
      <section id="sec-interests" class="profile-section" aria-labelledby="h-sec-4">
        <div class="section-kicker">Section ${isLimitedNoClaimsMp ? 3 : 4} of ${totalSections}</div>
        <h2 id="h-sec-4" style="margin-bottom: 0.25rem;">Declared Interests &amp; Support</h2>
        <p class="kpi-sub" style="margin-top: 0;">
          Includes personal earnings/royalties, hospitality/gifts, and non-cash support for office or campaign activities.
        </p>

        <div class="kpi-grid" style="margin-top: 0.75rem; margin-bottom: 0.5rem;">
          <div class="kpi-card">
            <div class="kpi-label">Category Breakdown</div>
            ${interestBreakdownHtml}
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Counted Declarations</div>
            <div class="kpi-value">${formatInt(ints.entry_count_counted)}</div>
            <div class="kpi-sub">Register period: ${escapeHtml(ints.register_period)} (zero double-counting)</div>
          </div>
          ${
            interestItems.length === 0
              ? ""
              : `<div class="kpi-card">
            <div class="kpi-label">Published &gt;28 Days After Event</div>
            <div class="kpi-value">${formatInt(ints.late_registration_count)}</div>
            <div class="kpi-sub">${escapeHtml(lateTimingNote)}</div>
          </div>`
          }
          <div class="kpi-card">
            <div class="kpi-label">Rectified Records</div>
            <div class="kpi-value">${formatInt(ints.rectified_count)}</div>
            <div class="kpi-sub">Never merged into expense peer comparisons</div>
          </div>
        </div>

        ${
          overlapNotes.length > 0
            ? `
          <div class="context-box" style="margin: 0.9rem 0;">
            <h3>Documented Select Committee &amp; Register Overlaps</h3>
            ${overlapNotes
              .map(
                (o) => `
              <p>
                ${escapeHtml(o.context_note)}
                <a href="${escapeHtml(o.committee_source_url)}" target="_blank" rel="noopener noreferrer">Committee record ↗</a> ·
                <a href="${escapeHtml(o.interest_source_url)}" target="_blank" rel="noopener noreferrer">Register entry ↗</a>
              </p>
            `
              )
              .join("")}
          </div>
        `
            : ""
        }

        <div id="interestsTableMount">${isStaticPrerender ? renderStaticInterestsMountHtml(mp, 5) : ""}</div>
      </section>

      <!-- SECTION ${activitySectionNum}: PARLIAMENTARY ACTIVITY & VOTING (STRICTLY SEPARATE FROM FINANCES) -->
      <section id="sec-activity" class="profile-section" aria-labelledby="h-sec-activity">
        <div class="section-kicker">Section ${activitySectionNum} of ${totalSections}</div>
        <h2 id="h-sec-activity">Parliamentary Activity &amp; Voting</h2>

        <div class="activity-kpi-grid">
          <div class="kpi-card">
            <div class="kpi-label">Divisions Participated</div>
            <div class="kpi-value">${
              actSum
                ? isSpeakerExcluded
                  ? "Speaker / Deputy"
                  : isNonSittingExcluded
                    ? "Seat not taken"
                    : `${formatInt(actPart)} / ${formatInt(actElig)}`
                : "Loading..."
            }</div>
            <div class="kpi-sub">${
              actSum
                ? isSpeakerExcluded
                  ? "Does not normally vote (impartial Chair)"
                  : isNonSittingExcluded
                    ? "Does not participate in Commons divisions"
                    : `${actPct != null ? `${actPct}% of ` : ""}${formatInt(actElig)} eligible divisions since ${escapeHtml(formatDateShort(actWinStart))}`
                : "Commons Votes API"
            }</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Written Questions Tabled</div>
            <div id="activityWqTotalVal" class="kpi-value">${actSum ? formatInt(actWqTotal) : "—"}</div>
            <div class="kpi-sub">Official UK Parliament Written Questions record</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Active Select Committees</div>
            <div class="kpi-value">${formatInt(actCommCount)}</div>
            <div class="kpi-sub">Current House of Commons committee roles</div>
          </div>
        </div>

        <div class="context-box" style="margin-bottom: 0.9rem;">
          <p>
            <strong>Context:</strong> Eligible divisions are counted strictly from this MP’s active tenure start (<strong>${escapeHtml(formatDateShort(actWinStart))}</strong>) onward so recent by-election MPs are not penalised. Speakers, Deputy Speakers, non-sitting MPs, paired MPs, and Ministers on official government business do not vote in every division. Financial figures and parliamentary activity are strictly separated—MPCheckUK never calculates cost-per-vote ratios.
          </p>
          <p>
            <strong>Spoken contributions (Hansard):</strong>
            <a href="https://hansard.parliament.uk/search/MemberContributions?memberId=${idEnc}&amp;type=Spoken" target="_blank" rel="noopener noreferrer">View spoken contributions in Hansard ↗</a> ·
            <a href="https://members.parliament.uk/member/${idEnc}/contributions" target="_blank" rel="noopener noreferrer">Debate index on parliament.uk ↗</a>.
            Parliamentary rules restrict the Speaker, Deputy Speakers, Whips, and non-sitting MPs from speaking in standard debates; MPCheckUK does not count or rank speeches.
          </p>
        </div>

        <div class="activity-tabs-bar">
          <div class="activity-tab-buttons" role="tablist" aria-label="Parliamentary activity records">
            <button type="button" class="activity-tab-btn" role="tab" data-activity-tab="votes" aria-selected="true">Recent Votes (${formatInt(Math.min(15, actElig))})</button>
            <button type="button" class="activity-tab-btn" role="tab" data-activity-tab="questions" aria-selected="false">Written Questions (${formatInt(actWqTotal)})</button>
            <button type="button" class="activity-tab-btn" role="tab" data-activity-tab="committees" aria-selected="false">Active Committees (${formatInt(actCommCount)})</button>
          </div>
          <input id="activitySearchInput" type="search" class="activity-search-input" placeholder="Filter votes, questions, or committees..." aria-label="Filter parliamentary activity" />
        </div>

        <div id="activityContentMount">
          ${
            isStaticPrerender
              ? renderStaticActivityMountHtml(mp, 15)
              : `<p class="compact-notice" role="status" aria-live="polite">Loading official UK Parliament activity records...</p>`
          }
        </div>
      </section>

      ${peerLinksSectionHtml}

      <!-- SECTION ${totalSections}: COMPACT SOURCES, LICENCE & CORRECTIONS FOOTER -->
      <section id="sec-sources" class="profile-section" aria-labelledby="h-sec-5">
        <div class="section-kicker">Section ${totalSections} of ${totalSections}</div>
        <h2 id="h-sec-5" style="margin-bottom: 0.65rem;">Data Period, Official Sources &amp; Corrections</h2>
        <div id="sec-corrections" class="profile-footer-block">
          <div>
            <strong>Data period:</strong> ${escapeHtml((meta?.financial_years || []).join(", "))} (${
              isSpeakerExcluded
                ? "comparison status: <strong>Excluded by parliamentary role</strong>"
                : isNonSittingExcluded
                  ? "comparison status: <strong>Excluded — non-sitting MP</strong>"
                  : isLimitedNoClaimsMp
                    ? "comparison status: <strong>Not enough full-year data yet</strong>"
                    : `primary comparison: <strong>${escapeHtml(primaryYr)}</strong>`
            }) ·
            <strong>Retrieved:</strong> <code>${escapeHtml((meta?.generated_at || "N/A").slice(0, 10))}</code> ·
            <strong>Sources:</strong>
            <a href="${escapeHtml(mp.source_links?.parliament_profile || "")}" target="_blank" rel="noopener noreferrer">UK Parliament Profile ↗</a> ·
            <a href="https://hansard.parliament.uk/search/MemberContributions?memberId=${idEnc}&amp;type=Spoken" target="_blank" rel="noopener noreferrer">Hansard Spoken Contributions ↗</a> ·
            <a href="${escapeHtml(mp.source_links?.financial_interests || "")}" target="_blank" rel="noopener noreferrer">Register of Interests ↗</a> ·
            <a href="${escapeHtml(mp.source_links?.ipsa_publications || "")}" target="_blank" rel="noopener noreferrer">IPSA Releases ↗</a> ·
            <a href="${escapeHtml(sal.source_url || "")}" target="_blank" rel="noopener noreferrer">IPSA Salary ↗</a>
          </div>
          <div class="profile-rss-row">
            <span class="profile-rss-copy">
              <strong>Follow Updates via RSS:</strong> Follow official expense, interest, and voting updates for this MP in a feed reader (e.g. Feedly, NetNewsWire):
            </span>
            <div class="profile-rss-actions">
              <button type="button" id="copyMpRssBtn" class="btn-secondary" data-rss-url="https://mpcheck.uk/mp/${idEnc}/feed.xml">Copy RSS URL</button>
              <a href="/mp/${idEnc}/feed.xml" class="profile-rss-preview-link" target="_blank" rel="noopener noreferrer">Preview Feed ↗</a>
            </div>
          </div>
          <div class="profile-footer-row">
            <span>
              ${escapeHtml(meta?.licences?.parliament?.attribution || "Contains Parliamentary information licensed under the Open Parliament Licence v3.0.")}
              (<a href="${escapeHtml(mp.source_links?.open_parliament_licence || "https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/")}" target="_blank" rel="noopener noreferrer">Open Parliament Licence v3.0 ↗</a>).
              Spotted an error or IPSA repayment for ${escapeHtml(mp.name)} (<code>#${escapeHtml(String(mp.member_id))}</code>)?
            </span>
            <button type="button" id="profileCorrectionsBtn" class="btn-secondary">Report a correction / Right of Reply →</button>
          </div>
        </div>
      </section>
    `;

    return {
      html,
      hasContactCard: Boolean(mpContactHtml),
      isLimitedNoClaimsMp,
      headlineNoClaimsYet,
      insufficientData: comp.comparison_category === "Not enough data to compare",
    };
  }

  /**
   * Parse an ISO-8601 UTC timestamp or date-only YYYY-MM-DD string.
   * Returns { dateUtc: Date, isDateOnly: boolean }. Throws on missing or invalid input.
   */
  function parseSnapshotTimestamp(raw) {
    if (typeof raw !== "string" || !raw.trim()) {
      throw new Error("Snapshot metadata timestamp is missing.");
    }
    const text = raw.trim();
    const dateOnlyMatch = text.match(/^(\d{4})-(\d{2})-(\d{2})$/);
    if (dateOnlyMatch) {
      const y = Number(dateOnlyMatch[1]);
      const m = Number(dateOnlyMatch[2]);
      const d = Number(dateOnlyMatch[3]);
      const dt = new Date(Date.UTC(y, m - 1, d, 0, 0, 0));
      if (dt.getUTCFullYear() !== y || dt.getUTCMonth() !== m - 1 || dt.getUTCDate() !== d) {
        throw new Error(`Invalid snapshot date: ${text}`);
      }
      return { dateUtc: dt, isDateOnly: true };
    }
    const isoMatch = text.match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?(Z|[+-]\d{2}:\d{2})$/i);
    if (!isoMatch) {
      throw new Error(`Unparseable snapshot timestamp: ${text}`);
    }
    const ms = Date.parse(text);
    if (!Number.isFinite(ms)) {
      throw new Error(`Invalid snapshot timestamp: ${text}`);
    }
    return { dateUtc: new Date(ms), isDateOnly: false };
  }

  function formatUtcDateDMonY(dateUtc) {
    if (!(dateUtc instanceof Date) || Number.isNaN(dateUtc.getTime())) {
      throw new Error("Invalid Date passed to formatUtcDateDMonY.");
    }
    const d = dateUtc.getUTCDate();
    const m = UTC_MONTHS[dateUtc.getUTCMonth()];
    const y = dateUtc.getUTCFullYear();
    return `${d} ${m} ${y}`;
  }

  /**
   * Next Sync rule:
   * First "1st of month 04:00:00 UTC" strictly after the snapshot timestamp.
   * A date-only snapshot (e.g. "2027-01-01") has no time, so treat it as
   * "that day's scheduled sync already ran" and advance to the following month.
   */
  function computeNextScheduledSync(rawTimestamp) {
    const { dateUtc, isDateOnly } = parseSnapshotTimestamp(rawTimestamp);
    const y = dateUtc.getUTCFullYear();
    const m = dateUtc.getUTCMonth();

    if (isDateOnly) {
      return new Date(Date.UTC(y, m + 1, 1, 4, 0, 0));
    }

    const thisMonthBoundaryMs = Date.UTC(y, m, 1, 4, 0, 0);
    if (dateUtc.getTime() < thisMonthBoundaryMs) {
      return new Date(thisMonthBoundaryMs);
    }
    return new Date(Date.UTC(y, m + 1, 1, 4, 0, 0));
  }

  function formatIpsaPeriodCovered(financialYears) {
    if (!Array.isArray(financialYears) || financialYears.length === 0) {
      throw new Error("Snapshot metadata financial_years is missing or empty.");
    }
    const first = String(financialYears[0] || "").trim();
    const last = String(financialYears[financialYears.length - 1] || "").trim();
    if (!first || !last) {
      throw new Error("Snapshot metadata financial_years contains empty values.");
    }
    if (first === last) return first;
    const startYr = first.split("-")[0];
    const endYr = last.includes("-") ? last.split("-")[1] : last;
    return `${startYr}–${endYr}`;
  }

  function getLatestSnapshotTimestamp(meta) {
    if (!meta || typeof meta !== "object") {
      throw new Error("Snapshot metadata object is missing.");
    }
    let latest = parseSnapshotTimestamp(meta.generated_at);
    for (const raw of [meta.activity_retrieved_at, meta.contacts_retrieved_at]) {
      if (!raw) continue;
      try {
        const cand = parseSnapshotTimestamp(raw);
        if (cand.dateUtc.getTime() > latest.dateUtc.getTime()) {
          latest = cand;
        }
      } catch (_) {}
    }
    return latest;
  }

  function buildFreshnessBannerText(meta) {
    if (!meta || typeof meta !== "object") {
      throw new Error("Snapshot metadata object is missing.");
    }
    const { dateUtc: syncDt } = getLatestSnapshotTimestamp(meta);
    const lastSyncStr = formatUtcDateDMonY(syncDt);
    const ipsaPeriod = formatIpsaPeriodCovered(meta.financial_years);
    const divCount = Number(meta.activity_division_count_since_2024 || 676);

    return `${formatInt(meta.mp_count)} MPs · ${formatInt(meta.claim_count)} IPSA claims · ${formatInt(meta.interest_count)} registered interests · ${formatInt(divCount)} Commons divisions · IPSA Period: ${ipsaPeriod} · Data Updated: ${lastSyncStr} · Checked Daily (04:00 UTC) · Open Parliament Licence v3.0 & IPSA`;
  }

  function buildFreshnessBannerTooltip(meta) {
    const base = buildFreshnessBannerText(meta);
    const ds = meta.data_sources || {};
    const parts = [];
    const addSourceDate = (label, raw) => {
      if (!raw) return;
      try {
        const { dateUtc } = parseSnapshotTimestamp(raw);
        parts.push(`${label}: ${formatUtcDateDMonY(dateUtc)}`);
      } catch (_) {}
    };
    addSourceDate("IPSA", ds.ipsa_expenses?.retrieved_at);
    addSourceDate("Register", ds.financial_interests?.retrieved_at);
    addSourceDate("Members", ds.parliament_members?.retrieved_at);
    addSourceDate("Activity", meta.activity_retrieved_at || ds.commons_votes?.retrieved_at);
    addSourceDate("Contacts", meta.contacts_retrieved_at);
    return parts.length ? `${base} | Official sources — ${parts.join(", ")}` : base;
  }

  function renderPercentileBarHtml(mp, compact, showHelperNote = false) {
    const isCompact = Boolean(compact);
    const comp = mp.comparison || {};
    const cat = comp.comparison_category || "Not enough data to compare";
    const pct = comp.percentile_rank;
    const bandLabel = comp.assigned_band_label;
    const isUnstable = comp.comparison_stability === "Unstable";
    const stats = comp.peer_group_stats;

    if (cat === "Not enough data to compare" || pct === null || pct === undefined) {
      const reason = comp.note || "Not enough full-year peer data to compare";
      const badgeLabel = reason.startsWith("Not enough data to compare") ? reason : "Not enough data to compare";
      const trackAria = `Peer percentile unavailable: ${reason}`;
      return `
        <div class="pct-bar-wrap">
          <div class="pct-bar-header">
            <span class="peer-badge">${escapeHtml(badgeLabel)}</span>
            <span class="kpi-sub" style="margin-top: 0;">Percentile: N/A</span>
          </div>
          <div class="pct-spectrum-track is-dashed" role="img" aria-label="${escapeHtml(trackAria)}" title="${escapeHtml(trackAria)}"></div>
          ${
            !reason.startsWith("Not enough data to compare") && !isCompact &&
            !(mp.edge_cases?.is_speaker_or_deputy || mp.edge_cases?.is_non_sitting)
              ? `<div class="kpi-sub">${escapeHtml(reason)}</div>`
              : ""
          }
        </div>
      `;
    }

    if (isUnstable) {
      const unstableAria = "Peer percentile marker withheld: unstable across Westminster distance band definitions";
      return `
        <div class="pct-bar-wrap">
          <div class="pct-bar-header">
            <span class="peer-badge">${escapeHtml(cat)}</span>
            <span class="kpi-sub" style="margin-top: 0;">Band unstable</span>
          </div>
          <div class="pct-spectrum-track is-dashed" role="img" aria-label="${escapeHtml(unstableAria)}" title="${escapeHtml(unstableAria)}"></div>
          ${
            isCompact
              ? ""
              : `<div class="kpi-sub" style="margin-top: 0.3rem;"><strong>Unstable across band definitions:</strong> comparison category changed under sensitivity distance bands; band label and marker withheld.</div>`
          }
        </div>
      `;
    }

    const clamped = Math.max(0, Math.min(100, Number(pct)));
    const pctOrd = formatOrdinal(pct);
    const peerGroupLabel = bandLabel
      ? `${bandLabel} Westminster distance peer group`
      : "Westminster distance peer group";
    const trackAria = `${pctOrd} percentile within ${peerGroupLabel} (${cat}; shaded zone marks 25th–75th percentile peer IQR)`;
    const trackTitle = `${pctOrd} percentile within ${peerGroupLabel} — shaded zone marks 25th–75th percentile peer IQR`;

    return `
      <div class="pct-bar-wrap">
        <div class="pct-bar-header">
          <span class="peer-badge ${(cat === "Above interquartile range" || cat === "Well above interquartile range") ? "is-strong" : ""}">${escapeHtml(cat)}</span>
          <strong style="font-family: var(--font-mono); font-size: 0.84rem;">${escapeHtml(pctOrd)} percentile</strong>
        </div>
        <div class="pct-spectrum-track" role="img" aria-label="${escapeHtml(trackAria)}" title="${escapeHtml(trackTitle)}">
          <span class="pct-iqr-zone" aria-hidden="true"></span>
          <span class="pct-marker-dot" style="left: ${clamped.toFixed(1)}%;" aria-hidden="true"></span>
        </div>
        ${
          isCompact
            ? ""
            : `<div class="pct-scale-ticks"><span>0th (Min ${formatGBP(stats?.min_gbp)})</span><span>50th (Median ${formatGBP(stats?.median_gbp)})</span><span>100th (Max ${formatGBP(stats?.max_gbp)})</span></div>`
        }
        ${
          showHelperNote
            ? `<p class="kpi-sub pct-helper-note" style="margin-top: 0.35rem; margin-bottom: 0;">Compares discretionary office, accommodation, and travel claims against MPs at a similar distance from Westminster; higher figures reflect constituency and operational factors and do not by themselves indicate wrongdoing.</p>`
            : ""
        }
      </div>
    `;
  }

  function renderLeaderCardHtml(mp) {
    const comp = mp.comparison || {};
    const stateLabel = comp.comparison_category || "Not enough data to compare";
    const isUnstable = comp.comparison_stability === "Unstable";
    const isSpeaker = Boolean(mp.edge_cases?.is_speaker_or_deputy) || mp.party === "Speaker";
    const bandNote = isUnstable
      ? "Band withheld (Unstable)"
      : comp.assigned_band_label ||
        (stateLabel === "Not enough data to compare"
          ? (isSpeaker ? "Speaker (excluded)" : "Part-year / excluded")
          : "");
    const rawId = String(mp.member_id);
    const isPm = Number(mp.member_id) === 1427;
    const roleKicker = isPm ? "Prime Minister" : mp.party === "Speaker" ? "Speaker of the House" : "";
    const hrefAttr = escapeHtml(`/mp/${encodeURIComponent(rawId)}`);
    const idAttr = escapeHtml(rawId);

    return `
      <article class="leader-card" data-member-id="${idAttr}">
        <div class="mp-card-top">
          <div class="mp-avatar" style="width: 42px; height: 42px; font-size: 0.85rem;">
            ${
              mp.thumbnail_url
                ? `<img src="${escapeHtml(mp.thumbnail_url)}" alt="" loading="lazy" onerror="this.remove();" />`
                : ""
            }
            <span aria-hidden="true">${escapeHtml(getInitials(mp.name))}</span>
          </div>
          <div>
            ${roleKicker ? `<div class="leader-pm-label">${escapeHtml(roleKicker)}</div>` : ""}
            <h3 class="mp-name">${escapeHtml(mp.name)}</h3>
            <div class="mp-sub">${escapeHtml(mp.constituency)}</div>
            <div class="leader-id-line">ID #${idAttr}</div>
          </div>
        </div>

        <div class="role-badges-row" style="margin-top: 0.1rem;">
          ${renderPartyBadge(mp.party)}
          <span class="peer-badge ${(stateLabel === "Above interquartile range" || stateLabel === "Well above interquartile range") ? "is-strong" : ""}">
            ${escapeHtml(stateLabel)}
          </span>
          ${bandNote ? `<span class="role-chip">${escapeHtml(bandNote)}</span>` : ""}
        </div>

        <div class="mp-card-footer" style="justify-content: flex-end;">
          <a href="${hrefAttr}" class="card-profile-link" data-member-id="${idAttr}" aria-label="View MP Profile for ${escapeHtml(mp.name)}, ${escapeHtml(mp.constituency)}" style="font-weight: 700; text-decoration: none;">View MP Profile →</a>
        </div>
      </article>
    `;
  }

  function getInterestCategoryBreakdown(interests) {
    const cats = (interests && interests.totals_by_category_gbp) || {};
    let donations = 0;
    let paid = 0;
    let gifts = 0;
    let other = 0;
    for (const [cat, rawVal] of Object.entries(cats)) {
      const val = Number(rawVal || 0);
      if (!val) continue;
      const lower = String(cat).toLowerCase();
      if (lower.startsWith("donations and other support")) {
        donations += val;
      } else if (lower.startsWith("employment and earnings")) {
        paid += val;
      } else if (lower.startsWith("gifts") || lower.startsWith("visits outside the uk")) {
        gifts += val;
      } else {
        other += val;
      }
    }
    const items = [];
    if (Math.round(donations * 100) > 0) items.push({ label: "Donations & support", amount_gbp: Math.round(donations * 100) / 100 });
    if (Math.round(paid * 100) > 0) items.push({ label: "Paid work", amount_gbp: Math.round(paid * 100) / 100 });
    if (Math.round(gifts * 100) > 0) items.push({ label: "Gifts & visits", amount_gbp: Math.round(gifts * 100) / 100 });
    if (Math.round(other * 100) > 0) items.push({ label: "Other", amount_gbp: Math.round(other * 100) / 100 });
    return items;
  }

  function renderMpCardHtml(mp) {
    const expYr = (mp.expenses && mp.expenses.primary_year_summary) || {};
    const comp = mp.comparison || {};
    const roles = getRoleBadges(mp);
    const bandTxt =
      comp.comparison_stability === "Unstable"
        ? "Unstable across bands"
        : comp.assigned_band_label || comp.primary_band_candidate || "Distance N/A";
    const rawId = String(mp.member_id);
    const hrefAttr = escapeHtml(`/mp/${encodeURIComponent(rawId)}`);
    const idAttr = escapeHtml(rawId);
    const totalInterests = Number((mp.interests && mp.interests.total_declared_gbp) || 0);
    const interestCats = totalInterests > 0 ? getInterestCategoryBreakdown(mp.interests) : [];
    const interestSubHtml = interestCats.length > 0
      ? `<div class="card-interest-breakdown">${interestCats
          .map((c) => `<span>${escapeHtml(c.label)}: ${formatGBP(c.amount_gbp)}</span>`)
          .join("")}</div>`
      : "";

    return `
      <article class="mp-card" data-member-id="${idAttr}">
        <div class="mp-card-top">
          <div class="mp-avatar">
            ${
              mp.thumbnail_url
                ? `<img src="${escapeHtml(mp.thumbnail_url)}" alt="" loading="lazy" onerror="this.remove();" />`
                : ""
            }
            <span aria-hidden="true">${escapeHtml(getInitials(mp.name))}</span>
          </div>
          <div>
            <h2 class="mp-name">${escapeHtml(mp.name)}</h2>
            <div class="mp-sub">${escapeHtml(mp.constituency)}</div>
          </div>
        </div>

        <div class="role-badges-row">
          ${renderPartyBadge(mp.party)}
          <span class="role-chip">ID #${idAttr}</span>
          <span class="role-chip">${escapeHtml(bandTxt)}</span>
          ${roles.slice(0, 2).map((r) => `<span class="role-chip">${escapeHtml(r)}</span>`).join("")}
        </div>

        ${renderPercentileBarHtml(mp, true)}

        <div class="mp-card-metrics">
          <div>
            <div class="kpi-label">Discretionary (${escapeHtml((mp.expenses && mp.expenses.primary_year) || "2025-26")})</div>
            <div style="font-family: var(--font-mono); font-weight: 700;">${isYearNotInOffice(expYr) ? "Not in office" : formatGBP(expYr.discretionary_gbp)}</div>
          </div>
          <div>
            <div class="kpi-label">Declared Interests &amp; Support</div>
            <div style="font-family: var(--font-mono); font-weight: 700;">${formatGBP(mp.interests && mp.interests.total_declared_gbp)}</div>
            ${interestSubHtml}
          </div>
        </div>

        <div class="card-staffing-line">Staffing (excluded): ${isYearNotInOffice(expYr) ? "Not in office" : formatGBP(expYr.staffing_gbp)}</div>

        <div class="mp-card-footer">
          <button type="button" class="btn-secondary card-compare-btn" data-member-id="${idAttr}" aria-label="Add ${escapeHtml(mp.name)} to Compare">Add to Compare</button>
          <a href="${hrefAttr}" class="card-profile-link" data-member-id="${idAttr}" aria-label="View MP Profile for ${escapeHtml(mp.name)}, ${escapeHtml(mp.constituency)}" style="font-weight: 700; text-decoration: none;">View MP Profile →</a>
        </div>
      </article>
    `;
  }

  return {
    escapeHtml,
    slugify,
    formatInt,
    formatGBP,
    formatOrdinal,
    getInitials,
    getPartySlug,
    renderPartyBadge,
    isYearNotInOffice,
    getRoleBadges,
    parseSnapshotTimestamp,
    getLatestSnapshotTimestamp,
    formatUtcDateDMonY,
    computeNextScheduledSync,
    formatIpsaPeriodCovered,
    buildFreshnessBannerText,
    buildFreshnessBannerTooltip,
    renderPercentileBarHtml,
    renderLeaderCardHtml,
    renderMpCardHtml,
    getInterestCategoryBreakdown,
    INFO_TIPS,
    infoTipBtnHtml,
    buildDirectoryCountHtml,
    getDistanceBandSlug,
    formatDateShort,
    formatMonthYear,
    wasInParliamentOnDate,
    formatVoteLabel,
    formatClaimAmount,
    hasIpsaRedaction,
    getInterestCategoryEntries,
    renderInterestBreakdownListHtml,
    formatYearRangeList,
    explainDistanceBand,
    formatTelHref,
    renderMpContactCardHtml,
    buildMpComparisonSummary,
    selectNearestPeers,
    renderStaticInterestsMountHtml,
    renderStaticActivityMountHtml,
    renderProfilePeerLinksSectionHtml,
    renderProfileBodyHtml,
  };
});
