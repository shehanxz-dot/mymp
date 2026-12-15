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
    if (p.includes("independent") || p.includes("restore")) return "independent";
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
    if (edge.is_part_year) badges.push("Part-year service in 2025-26");
    if ((mp.committee_memberships || []).some((c) => c.is_current)) {
      badges.push("Select Committee Member");
    }
    if (mp.constituency_changed_2024) badges.push("2024 constituency change");
    return badges;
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

  function buildFreshnessBannerText(meta) {
    if (!meta || typeof meta !== "object") {
      throw new Error("Snapshot metadata object is missing.");
    }
    const rawSync = meta.generated_at;
    const { dateUtc: syncDt } = parseSnapshotTimestamp(rawSync);
    const nextSyncDt = computeNextScheduledSync(rawSync);
    const lastSyncStr = formatUtcDateDMonY(syncDt);
    const nextSyncStr = formatUtcDateDMonY(nextSyncDt);
    const ipsaPeriod = formatIpsaPeriodCovered(meta.financial_years);
    const divCount = Number(meta.activity_division_count_since_2024 || 676);

    return `${formatInt(meta.mp_count)} MPs · ${formatInt(meta.claim_count)} IPSA claims · ${formatInt(meta.interest_count)} registered interests · ${formatInt(divCount)} Commons divisions · IPSA Period: ${ipsaPeriod} · Last Sync: ${lastSyncStr} · Next Sync: ${nextSyncStr} · Open Parliament Licence v3.0 & IPSA`;
  }

  function renderPercentileBarHtml(mp, compact) {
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
      </div>
    `;
  }

  function renderLeaderCardHtml(mp) {
    const comp = mp.comparison || {};
    const stateLabel = comp.comparison_category || "Not enough data to compare";
    const isUnstable = comp.comparison_stability === "Unstable";
    const bandNote = isUnstable
      ? "Band withheld (Unstable)"
      : comp.assigned_band_label || (stateLabel === "Not enough data to compare" ? "Part-year / excluded" : "");
    const rawId = String(mp.member_id);
    const isPm = Number(mp.member_id) === 1427;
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
            ${isPm ? `<div class="leader-pm-label">Prime Minister</div>` : ""}
            <h3 class="mp-name">${escapeHtml(mp.name)}</h3>
            <div class="mp-sub">${escapeHtml(mp.constituency)} · ID #${idAttr}</div>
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
    formatUtcDateDMonY,
    computeNextScheduledSync,
    formatIpsaPeriodCovered,
    buildFreshnessBannerText,
    renderPercentileBarHtml,
    renderLeaderCardHtml,
    renderMpCardHtml,
  };
});
