/* MPCheckUK — MP Spending in Context | Neutral Civic Reference Application */

(() => {
  "use strict";

  const UK_FULL_POSTCODE_REGEX = /^[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}$/i;
  const UK_OUTCODE_REGEX = /^[A-Z]{1,2}\d[A-Z\d]?$/i;
  const PAGE_SIZE = 9;
  const DEFAULT_PAGE_TITLE = "MPCheckUK — MP Spending in Context";
  const DEFAULT_BRAND_TITLE = "MPCheckUK";
  const DEFAULT_BRAND_SUB =
    "Check any UK MP's official expenses, registered interests, voting record, and peer-group comparisons.";
  const DEFAULT_META_DESC =
    "Explore official UK MP expenses, registered financial interests, voting records, and peer-group spending comparisons from IPSA and UK Parliament datasets.";

  function setMetaDescription(text) {
    const el = document.querySelector('meta[name="description"]');
    if (el) el.setAttribute("content", text || DEFAULT_META_DESC);
  }

  function syncPageHeaderAndTitle(mp = null) {
    const titleEl = document.querySelector(".brand-title");
    const subEl = document.querySelector(".brand-sub");
    if (mp) {
      document.title = `${mp.name} (${mp.constituency}) — Expenses, Interests & Voting | MPCheckUK`;
      if (titleEl) titleEl.textContent = `${mp.name} (${mp.constituency})`;
      if (subEl) subEl.textContent = "MPCheckUK — Official UK Parliament & IPSA profile";
    } else {
      document.title = DEFAULT_PAGE_TITLE;
      if (titleEl) titleEl.textContent = DEFAULT_BRAND_TITLE;
      if (subEl) subEl.textContent = DEFAULT_BRAND_SUB;
    }
  }

  const FALLBACK_FEATURED_LEADERS = [
    { member_id: 1427, office_title: "Prime Minister & Labour Party Leader" },
    { member_id: 4597, office_title: "Leader of the Opposition & Conservative Party Leader" },
    { member_id: 188, office_title: "Liberal Democrat Leader" },
    { member_id: 5091, office_title: "Reform UK Leader" },
    { member_id: 5249, office_title: "Green Party Commons Leader" },
    { member_id: 4736, office_title: "SNP Westminster Leader" },
    { member_id: 5158, office_title: "Restore Britain Leader" },
  ];

  const state = {
    dataset: null,
    methodology: null,
    currentView: "directory",
    selectedMp: null,
    currentPage: 1,
    claimsCache: new Map(),
    activityCache: new Map(),
    filters: {
      query: "",
      peerState: "All",
      band: "All",
      party: "All",
      minister: false,
      committee: false,
      unstable: false,
      firstYear: false,
      partYear: false,
      highCo2: false,
    },
    claimFilters: {
      year: "2025-26",
      category: "All",
      keyword: "",
    },
    lastShareBlob: null,
    lastShareFilename: "mpcheckuk-summary.png",
  };

  const els = {
    dataBannerText: document.getElementById("dataBannerText"),
    themeToggleBtn: document.getElementById("themeToggleBtn"),
    brandHomeLink: document.getElementById("brandHomeLink"),
    searchForm: document.getElementById("searchForm"),
    searchInput: document.getElementById("searchInput"),
    clearSearchBtn: document.getElementById("clearSearchBtn"),
    postcodeStatus: document.getElementById("postcodeStatus"),
    featuredLeadersGrid: document.getElementById("featuredLeadersGrid"),
    featuredMethodologyLink: document.getElementById("featuredMethodologyLink"),
    kpiGrid: document.getElementById("kpiGrid"),
    stateFilter: document.getElementById("stateFilter"),
    bandFilter: document.getElementById("bandFilter"),
    partyFilter: document.getElementById("partyFilter"),
    toggleMinisterBtn: document.getElementById("toggleMinisterBtn"),
    toggleCommitteeBtn: document.getElementById("toggleCommitteeBtn"),
    advancedFiltersDrawer: document.getElementById("advancedFiltersDrawer"),
    advancedFiltersSummary: document.getElementById("advancedFiltersSummary"),
    advancedFiltersBadge: document.getElementById("advancedFiltersBadge"),
    openTechNotesFromHomeBtn: document.getElementById("openTechNotesFromHomeBtn"),
    resetFiltersBtn: document.getElementById("resetFiltersBtn"),
    directoryCount: document.getElementById("directoryCount"),
    mpGrid: document.getElementById("mpGrid"),
    paginationBar: document.getElementById("paginationBar"),
    directoryEmpty: document.getElementById("directoryEmpty"),
    profileContainer: document.getElementById("profileContainer"),
    backToDirectoryBtn: document.getElementById("backToDirectoryBtn"),
    compareThisMpBtn: document.getElementById("compareThisMpBtn"),
    openShareCardBtn: document.getElementById("openShareCardBtn"),
    compareSelectA: document.getElementById("compareSelectA"),
    compareSelectB: document.getElementById("compareSelectB"),
    compareResult: document.getElementById("compareResult"),
    methodologyContainer: document.getElementById("methodologyContainer"),
    footerGeneratedAt: document.getElementById("footerGeneratedAt"),
    footerContactLink: document.getElementById("footerContactLink"),
    shareModal: document.getElementById("shareModal"),
    closeShareModalBtn: document.getElementById("closeShareModalBtn"),
    shareCanvas: document.getElementById("shareCanvas"),
    sharePreviewImg: document.getElementById("sharePreviewImg"),
    downloadSharePngBtn: document.getElementById("downloadSharePngBtn"),
    copyShareImageBtn: document.getElementById("copyShareImageBtn"),
    copyShareTextBtn: document.getElementById("copyShareTextBtn"),
    contactForm: document.getElementById("contactForm"),
    contactTopic: document.getElementById("contactTopic"),
    contactMpRef: document.getElementById("contactMpRef"),
    contactEmail: document.getElementById("contactEmail"),
    contactMessage: document.getElementById("contactMessage"),
    contactSubmitBtn: document.getElementById("contactSubmitBtn"),
    contactFormStatus: document.getElementById("contactFormStatus"),
    copyContactEmailBtn: document.getElementById("copyContactEmailBtn"),
    infoTipPopover: document.getElementById("infoTipPopover"),
    toast: document.getElementById("toast"),
  };

  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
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

  function formatInt(n) {
    return Number(n || 0).toLocaleString("en-GB");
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

  function normalizeText(value) {
    return String(value || "")
      .toLowerCase()
      .replace(/&/g, " and ")
      .replace(/[^a-z0-9\s]/g, " ")
      .replace(/\s+/g, " ")
      .trim();
  }

  function getInitials(name) {
    const parts = String(name || "").trim().split(/\s+/).filter(Boolean);
    if (!parts.length) return "MP";
    if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  }

  const INFO_TIPS = {
    iqr: "The middle 50% of comparable peers (25th to 75th percentile), showing the typical spending range without being skewed by extreme outliers.",
    discretionary: "MP office running costs, accommodation, and personal parliamentary travel—the IPSA budget lines used for peer-group comparisons.",
    demandLed: "Constituency caseworker payroll, staff travel, security, disability adjustments, dependant travel, and winding-up costs—always shown separately and excluded from peer comparisons.",
    distanceBand: "Groups MPs by how far their constituency sits from Westminster so travel and accommodation allowances are compared fairly among peers with similar geographic needs.",
    constituencyContext: "Large geographic land areas or high registered electorates can increase constituency travel and casework demand among MPs within the same Westminster distance band.",
  };

  function infoTipBtnHtml(label, tipKey) {
    const tip = INFO_TIPS[tipKey] || "";
    return `<button type="button" class="info-tip-btn" aria-label="Explain ${escapeHtml(label)}" data-tip="${escapeHtml(tip)}">?</button>`;
  }

  function showInfoTip(triggerBtn) {
    const pop = els.infoTipPopover;
    if (!pop || !triggerBtn) return;
    const text = triggerBtn.getAttribute("data-tip");
    if (!text) return;
    pop.textContent = text;
    pop.hidden = false;
    pop._trigger = triggerBtn;

    const rect = triggerBtn.getBoundingClientRect();
    const popRect = pop.getBoundingClientRect();
    let top = rect.top - popRect.height - 8;
    if (top < 8) top = rect.bottom + 8;
    let left = rect.left + rect.width / 2 - popRect.width / 2;
    left = Math.max(12, Math.min(window.innerWidth - popRect.width - 12, left));
    pop.style.top = `${Math.round(top)}px`;
    pop.style.left = `${Math.round(left)}px`;
  }

  function hideInfoTip() {
    const pop = els.infoTipPopover;
    if (!pop) return;
    pop.hidden = true;
    pop._trigger = null;
  }

  function csvEscape(val) {
    const s = String(val ?? "");
    if (/[",\r\n]/.test(s)) return `"${s.replace(/"/g, '""')}"`;
    return s;
  }

  function exportFilteredCsv() {
    const filtered = getFilteredMps();
    if (!filtered.length) {
      showToast("No MPs match the current filters to export.");
      return;
    }
    const meta = state.dataset?.metadata || {};
    const years = meta.financial_years || ["2023-24", "2026-27"];
    const yrRange = years.length >= 2 ? `${years[0].slice(0, 4)}-${years[years.length - 1].slice(-2)}` : "2025-26";
    const dateStr = (meta.generated_at || new Date().toISOString()).slice(0, 10);

    const headers = [
      "Member ID",
      "Name",
      "Party",
      "Constituency",
      "gss_code",
      "electorate",
      "area_km2",
      "elector_density_km2",
      "Westminster Distance (miles)",
      "Distance Band",
      "Peer Range Category (2025-26)",
      "Percentile (2025-26)",
      "Discretionary 2025-26 (GBP)",
      "Staffing 2025-26 (GBP)",
      "Demand-Led 2025-26 (GBP)",
      "Declared Interests Total (GBP)",
      "Counted Interests",
      "Divisions Participated",
      "Eligible Divisions",
      "Written Questions Tabled",
      "Active Committees",
      "Profile URL",
    ];
    const lines = [headers.map(csvEscape).join(",")];
    for (const mp of filtered) {
      const comp = mp.comparison || {};
      const psum = mp.expenses?.primary_year_summary || {};
      const notInOff = isYearNotInOffice(psum);
      const act = mp.activity_summary || {};
      const row = [
        mp.member_id,
        mp.name,
        mp.party,
        mp.constituency,
        mp.gssCode || "",
        mp.electorate ?? "",
        mp.areaKm2 != null ? Number(mp.areaKm2).toFixed(2) : "",
        mp.electorDensityKm2 != null ? Number(mp.electorDensityKm2).toFixed(1) : "",
        mp.distance_from_westminster_miles ?? "",
        comp.assigned_band_label || (comp.comparison_stability === "Unstable" ? "Unstable (withheld)" : comp.primary_band_candidate || ""),
        comp.comparison_category || "",
        comp.percentile_rank ?? "",
        notInOff ? "Not in office" : Number(psum.discretionary_gbp || 0).toFixed(2),
        notInOff ? "Not in office" : Number(psum.staffing_gbp || 0).toFixed(2),
        notInOff ? "Not in office" : Number(psum.demand_led_gbp || 0).toFixed(2),
        Number(mp.interests?.total_declared_gbp || 0).toFixed(2),
        mp.interests?.entry_count_counted ?? 0,
        act.divisions_participated ?? "",
        act.eligible_divisions ?? "",
        act.written_questions_total ?? "",
        act.active_committee_count ?? "",
        `https://mpcheck.uk/mp/${mp.member_id}`,
      ];
      lines.push(row.map(csvEscape).join(","));
    }

    const blob = new Blob(["\uFEFF" + lines.join("\r\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const filename = `mpcheckuk-mps-${yrRange}-updated-${dateStr}.csv`;
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    showToast(`Exported ${formatInt(filtered.length)} MPs to ${filename}`);
  }

  function showToast(msg) {
    els.toast.textContent = msg;
    els.toast.hidden = false;
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => {
      els.toast.hidden = true;
    }, 3000);
  }

  function barStateClass(category) {
    if (category === "Well above interquartile range" || category === "Well above peer range") return "state-well-above";
    if (category === "Above interquartile range" || category === "Above peer range") return "state-above";
    if (category === "Not enough data to compare") return "state-nodata";
    return "";
  }

  function getPartySlug(partyName) {
    const p = String(partyName || "").toLowerCase();
    if (p.includes("labour")) return "labour";
    if (p.includes("conservative")) return "conservative";
    if (p.includes("liberal democrat")) return "libdem";
    if (p.includes("reform")) return "reform";
    if (p.includes("green")) return "green";
    if (p.includes("scottish national") || p === "snp") return "snp";
    if (p.includes("plaid cymru")) return "plaid";
    if (p.includes("restore britain")) return "restore";
    return "other";
  }

  function renderPartyBadge(partyName) {
    const slug = getPartySlug(partyName);
    return `<span class="party-pill party-${slug}">${escapeHtml(partyName || "Independent")}</span>`;
  }

  function isYearNotInOffice(yrObj) {
    return Boolean(yrObj && yrObj.in_office === false);
  }

  function formatDateShort(isoStr) {
    if (!isoStr) return "N/A";
    const dt = new Date(`${String(isoStr).slice(0, 10)}T00:00:00Z`);
    if (Number.isNaN(dt.getTime())) return String(isoStr).slice(0, 10);
    return dt.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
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
      // Merge consecutive parliamentary terms across standard dissolution gaps (<= 90 days)
      const merged = [Object.assign({}, reps[0])];
      for (let i = 1; i < reps.length; i += 1) {
        const prev = merged[merged.length - 1];
        const cur = reps[i];
        if (prev.e === "9999-12-31") continue;
        const gapDays = (new Date(`${cur.s}T00:00:00Z`) - new Date(`${prev.e}T00:00:00Z`)) / 86400000;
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
    // Precedence 1: not yet in Parliament on the division date (continuous Commons service)
    if (!wasInParliamentOnDate(mp, v.date)) return "Not in Parliament on this date";
    // Precedence 2: any recorded vote (Aye / No / teller / casting vote) is shown as recorded
    if (raw && raw.toLowerCase() !== "no vote recorded") return raw;
    // Precedence 3: Speaker / Deputy Speaker role
    if (mp.edge_cases?.is_speaker_or_deputy) return "Does not vote (Speaker)";
    // Precedence 4: non-taking MP (Sinn Féin)
    if (mp.edge_cases?.is_non_sitting) return "Has not taken seat";
    // Precedence 5: sitting Government Minister context
    if (mp.is_minister) return "No vote recorded (Minister)";
    // Precedence 6: fallback
    return "No vote recorded";
  }

  function formatClaimAmount(amount, row) {
    if (String(row?.status || "").trim().toLowerCase() === "repaid" && Number(amount || 0) === 0) {
      return "Nil (repaid)";
    }
    return formatGBP(amount);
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

  function hasIpsaRedaction(claims) {
    return (claims || []).some((r) => /\[\*+\]|\[\]\[|\[\s*\]/.test(`${r.details || ""} ${r.short_description || ""}`));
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

  function getCandidateBandPeerCount(bandLabel) {
    if (!bandLabel) return null;
    const fromMeth = state.methodology?.peer_summary?.primary_band_stats?.[bandLabel]?.peer_count;
    if (fromMeth != null) return Number(fromMeth);
    if (!state.dataset?.mps) return null;
    const count = state.dataset.mps.filter(
      (m) => m.comparison?.primary_band_candidate === bandLabel && m.edge_cases?.eligible_for_peer_comparison
    ).length;
    return count > 0 ? count : null;
  }

  function formatMonthYear(isoStr) {
    if (!isoStr) return "recent by-election";
    const dt = new Date(`${String(isoStr).slice(0, 10)}T00:00:00Z`);
    if (Number.isNaN(dt.getTime())) return String(isoStr).slice(0, 7);
    return dt.toLocaleDateString("en-GB", { month: "short", year: "numeric", timeZone: "UTC" });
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
      return `Grouped with ${n} MPs whose constituencies sit 16–100 miles from Westminster to account for regular commuting and travel needs.`;
    }
    if (band === "100–250 Miles") {
      return `Grouped with ${n} MPs whose constituencies sit 100–250 miles from Westminster to account for travel and accommodation needs.`;
    }
    if (band === "250+ Miles") {
      return `Grouped with ${n} MPs whose constituencies sit over 250 miles from Westminster to account for long-distance travel and accommodation needs.`;
    }
    return `Grouped with ${n} MPs in the ${band} Westminster distance band.`;
  }

  /* Reusable Accessible Peer Percentile Visual Spectrum Bar */
  function renderPercentileBarHtml(mp, compact = false) {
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
            !reason.startsWith("Not enough data to compare") && !compact &&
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
            compact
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
          compact
            ? ""
            : `<div class="pct-scale-ticks"><span>0th (Min ${formatGBP(stats?.min_gbp)})</span><span>50th (Median ${formatGBP(stats?.median_gbp)})</span><span>100th (Max ${formatGBP(stats?.max_gbp)})</span></div>`
        }
      </div>
    `;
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

  /* Theme */
  function initTheme() {
    const saved = localStorage.getItem("mpcheckuk_theme");
    const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    applyTheme(saved || (prefersDark ? "dark" : "light"));

    els.themeToggleBtn.addEventListener("click", () => {
      const curr = document.documentElement.getAttribute("data-theme") || "light";
      const next = curr === "dark" ? "light" : "dark";
      applyTheme(next);
      localStorage.setItem("mpcheckuk_theme", next);
    });
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    els.themeToggleBtn.setAttribute("aria-checked", String(theme === "light"));
  }

  /* Navigation & View Switching */
  function showView(viewName, updateHash = true) {
    const resolvedView = viewName === "corrections" ? "contact" : viewName;
    state.currentView = resolvedView;
    if (resolvedView === "profile") {
      syncPageHeaderAndTitle(state.selectedMp || null);
    } else {
      syncPageHeaderAndTitle(null);
      if (resolvedView !== "compare") setMetaDescription(DEFAULT_META_DESC);
    }
    const views = ["directory", "profile", "compare", "methodology", "contact"];
    for (const v of views) {
      const sec = document.getElementById(`view-${v}`);
      if (sec) sec.hidden = v !== resolvedView;
    }

    document.querySelectorAll(".nav-btn[data-view]").forEach((btn) => {
      if (btn.dataset.view === resolvedView) {
        btn.setAttribute("aria-current", "page");
      } else {
        btn.removeAttribute("aria-current");
      }
    });

    if (updateHash) {
      let targetUrl = "/";
      if (resolvedView === "profile" && state.selectedMp) {
        targetUrl = `/mp/${state.selectedMp.member_id}`;
      } else if (resolvedView === "compare" || resolvedView === "methodology" || resolvedView === "contact") {
        targetUrl = `/#${resolvedView}`;
      }
      const currentFull = `${window.location.pathname}${window.location.hash}`;
      if (currentFull !== targetUrl) {
        history.pushState(null, "", targetUrl);
      }
    }

    if (resolvedView === "compare") renderCompareView();
    if (resolvedView === "methodology") renderMethodologyView();
  }

  /* Data Banner */
  function renderBanner() {
    const meta = state.dataset.metadata || {};
    const dt = meta.generated_at ? new Date(meta.generated_at) : null;
    const validDt = dt && !Number.isNaN(dt.getTime());
    const dateOnlyStr = validDt ? dt.toLocaleDateString("en-GB") : (meta.generated_at || "Unknown").slice(0, 10);
    const fullDtStr = validDt ? dt.toLocaleString("en-GB") : (meta.generated_at || "Unknown");
    const divCount = Number(meta.activity_division_count_since_2024 || 676);
    const lineText = `${formatInt(meta.mp_count)} MPs · ${formatInt(meta.claim_count)} IPSA claims · ${formatInt(meta.interest_count)} registered interests · ${formatInt(divCount)} Commons divisions · Updated ${dateOnlyStr} · Open Parliament Licence v3.0 & IPSA`;
    els.dataBannerText.textContent = lineText;
    els.dataBannerText.title = lineText;
    els.footerGeneratedAt.textContent = `Last retrieved: ${fullDtStr}`;
  }

  /* Featured Officeholders & Commons Party Leaders (strictly by Parliament Member ID) */
  function renderFeaturedLeaders() {
    if (!state.dataset || !els.featuredLeadersGrid) return;
    const roster =
      (state.methodology?.featured_officeholders && state.methodology.featured_officeholders.length > 0)
        ? state.methodology.featured_officeholders
        : FALLBACK_FEATURED_LEADERS;

    const mpById = new Map(state.dataset.mps.map((m) => [Number(m.member_id), m]));
    const cardsHtml = roster
      .map((entry) => {
        const mp = mpById.get(Number(entry.member_id));
        if (!mp) return "";
        const comp = mp.comparison || {};
        const stateLabel = comp.comparison_category || "Not enough data to compare";
        const isUnstable = comp.comparison_stability === "Unstable";
        const bandNote = isUnstable
          ? "Band withheld (Unstable)"
          : comp.assigned_band_label || (stateLabel === "Not enough data to compare" ? "Part-year / excluded" : "");
        const isPm = Number(mp.member_id) === 1427;

        return `
          <article class="leader-card" data-member-id="${mp.member_id}">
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
                <div class="mp-sub">${escapeHtml(mp.constituency)} · ID #${mp.member_id}</div>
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
              <a href="/mp/${mp.member_id}" class="card-profile-link" data-member-id="${mp.member_id}" aria-label="View MP Profile for ${escapeHtml(mp.name)}, ${escapeHtml(mp.constituency)}" style="font-weight: 700; text-decoration: none;">View MP Profile →</a>
            </div>
          </article>
        `;
      })
      .join("");

    els.featuredLeadersGrid.innerHTML = cardsHtml;
    els.featuredLeadersGrid.setAttribute("aria-busy", "false");
  }

  function addMemberToCompare(memberId, navigate = false) {
    const idStr = String(memberId);
    const mp = state.dataset.mps.find((m) => String(m.member_id) === idStr);
    if (!mp) return;
    if (!addMemberToCompare._slotBNext) {
      els.compareSelectA.value = idStr;
      addMemberToCompare._slotBNext = true;
      showToast(`Added ${mp.name} to Compare (First MP). Open Compare MPs to view.`);
    } else {
      if (els.compareSelectA.value === idStr) {
        showToast(`${mp.name} is already selected as First MP in Compare MPs.`);
      } else {
        els.compareSelectB.value = idStr;
        addMemberToCompare._slotBNext = false;
        showToast(`Added ${mp.name} to Compare (Second MP). Open Compare MPs to view.`);
      }
    }
    if (navigate) {
      showView("compare");
    }
  }

  /* Directory Filtering */
  function populatePartyFilter() {
    const parties = Array.from(new Set(state.dataset.mps.map((m) => m.party))).sort();
    els.partyFilter.innerHTML =
      `<option value="All">All Parties (${parties.length})</option>` +
      parties.map((p) => `<option value="${escapeHtml(p)}">${escapeHtml(p)}</option>`).join("");
  }

  function getActiveAdvancedFilterCount() {
    const f = state.filters;
    return [f.unstable, f.firstYear, f.partYear, f.highCo2].filter(Boolean).length;
  }

  function updateFilterControlsUi() {
    const f = state.filters;
    if (els.searchInput && els.searchInput.value !== f.query) {
      els.searchInput.value = f.query;
    }
    if (els.clearSearchBtn) {
      els.clearSearchBtn.hidden = f.query.length === 0;
    }
    if (els.stateFilter) els.stateFilter.value = f.peerState;
    if (els.bandFilter) els.bandFilter.value = f.band;
    if (els.partyFilter) els.partyFilter.value = f.party;
    if (els.toggleMinisterBtn) els.toggleMinisterBtn.setAttribute("aria-pressed", String(Boolean(f.minister)));
    if (els.toggleCommitteeBtn) els.toggleCommitteeBtn.setAttribute("aria-pressed", String(Boolean(f.committee)));

    document.querySelectorAll(".adv-filter-toggle[data-adv-filter]").forEach((btn) => {
      const key = btn.dataset.advFilter;
      btn.setAttribute("aria-pressed", String(Boolean(f[key])));
    });

    const advCount = getActiveAdvancedFilterCount();
    if (els.advancedFiltersBadge) {
      els.advancedFiltersBadge.textContent = String(advCount);
      els.advancedFiltersBadge.hidden = advCount === 0;
    }
    if (els.advancedFiltersSummary) {
      els.advancedFiltersSummary.setAttribute(
        "aria-label",
        advCount > 0 ? `Advanced filters, ${advCount} active` : "Advanced filters"
      );
    }
  }

  function syncFiltersToUrl() {
    if (state.currentView !== "directory") return;
    const f = state.filters;
    const params = new URLSearchParams();
    if (f.query.trim()) params.set("q", f.query.trim());
    if (f.peerState !== "All") params.set("state", f.peerState);
    if (f.band !== "All") params.set("band", f.band);
    if (f.party !== "All") params.set("party", f.party);
    if (f.minister) params.set("minister", "1");
    if (f.committee) params.set("committee", "1");
    if (f.unstable) params.set("unstable", "1");
    if (f.firstYear) params.set("first_year", "1");
    if (f.partYear) params.set("part_year", "1");
    if (f.highCo2) params.set("high_co2", "1");
    const qs = params.toString();
    const target = qs ? `/?${qs}` : "/";
    const current = `${window.location.pathname}${window.location.search}`;
    if (current !== target && !window.location.hash) {
      history.replaceState(null, "", target);
    }
  }

  function applyFiltersFromUrlParams(autoExpandDrawer = true) {
    const params = new URLSearchParams(window.location.search);
    if ([...params.keys()].length === 0) {
      updateFilterControlsUi();
      return false;
    }

    const isTruthyParam = (val) => val !== null && !["0", "false", "no", ""].includes(String(val).toLowerCase());
    const f = {
      query: (params.get("q") || "").trim(),
      peerState: "All",
      band: "All",
      party: "All",
      minister: isTruthyParam(params.get("minister")),
      committee: isTruthyParam(params.get("committee")),
      unstable: isTruthyParam(params.get("unstable")),
      firstYear: isTruthyParam(params.get("first_year")) || isTruthyParam(params.get("firstYear")),
      partYear: isTruthyParam(params.get("part_year")) || isTruthyParam(params.get("partYear")),
      highCo2: isTruthyParam(params.get("high_co2")) || isTruthyParam(params.get("highCo2")),
    };

    const rawState = params.get("state");
    if (rawState && els.stateFilter && Array.from(els.stateFilter.options).some((o) => o.value === rawState)) {
      f.peerState = rawState;
    }

    const rawBand = params.get("band");
    if (rawBand) {
      if (rawBand.toLowerCase() === "unstable") {
        f.unstable = true;
      } else if (els.bandFilter && Array.from(els.bandFilter.options).some((o) => o.value === rawBand)) {
        f.band = rawBand;
      }
    }

    const rawParty = params.get("party");
    if (rawParty && els.partyFilter && Array.from(els.partyFilter.options).some((o) => o.value === rawParty)) {
      f.party = rawParty;
    }

    const rawRole = (params.get("role") || "").toLowerCase();
    if (rawRole === "minister") f.minister = true;
    else if (rawRole === "committee") f.committee = true;
    else if (rawRole === "firstyear" || rawRole === "first_year") f.firstYear = true;
    else if (rawRole === "partyear" || rawRole === "part_year") f.partYear = true;
    else if (rawRole === "highco2" || rawRole === "high_co2") f.highCo2 = true;

    const rawAdv = params.get("adv");
    if (rawAdv) {
      for (const token of rawAdv.split(",").map((s) => s.trim().toLowerCase())) {
        if (token === "unstable") f.unstable = true;
        if (token === "firstyear" || token === "first_year") f.firstYear = true;
        if (token === "partyear" || token === "part_year") f.partYear = true;
        if (token === "highco2" || token === "high_co2") f.highCo2 = true;
      }
    }

    state.filters = f;
    state.currentPage = 1;
    updateFilterControlsUi();
    if (autoExpandDrawer && getActiveAdvancedFilterCount() > 0 && els.advancedFiltersDrawer) {
      els.advancedFiltersDrawer.open = true;
    }
    return true;
  }

  function getFilteredMps() {
    if (!state.dataset) return [];
    const { query, peerState, band, party, minister, committee, unstable, firstYear, partYear, highCo2 } = state.filters;
    const qTrim = query.trim();
    const normQ = normalizeText(qTrim);
    const isFullPc = UK_FULL_POSTCODE_REGEX.test(qTrim);
    const isOutcode = UK_OUTCODE_REGEX.test(qTrim);

    return state.dataset.mps.filter((mp) => {
      const comp = mp.comparison || {};
      const edge = mp.edge_cases || {};

      if (peerState !== "All" && comp.comparison_category !== peerState) return false;
      if (band !== "All" && comp.assigned_band_label !== band) return false;
      if (party !== "All" && mp.party !== party) return false;

      if (minister && !mp.is_minister) return false;
      if (committee && !(mp.committee_memberships || []).some((c) => c.is_current)) return false;
      if (unstable && comp.comparison_stability !== "Unstable") return false;
      if (firstYear && !edge.is_first_year) return false;
      if (partYear && edge.eligible_for_peer_comparison) return false;
      if (highCo2 && !mp.emissions?.high_flight_co2) return false;

      if (normQ && !isFullPc && !isOutcode) {
        const hay = normalizeText(`${mp.name} ${mp.constituency} ${mp.party} ${mp.postcode || ""} ${mp.member_id}`);
        if (!hay.includes(normQ)) return false;
      } else if (normQ && isOutcode) {
        const out = qTrim.toUpperCase();
        const mpOut = String(mp.postcode || "").toUpperCase().split(/\s+/)[0];
        const hay = normalizeText(`${mp.name} ${mp.constituency}`);
        if (mpOut !== out && !hay.includes(normQ)) return false;
      }

      return true;
    });
  }

  function renderDirectoryKpis(filtered) {
    const counts = {
      "Below interquartile range": 0,
      "Within interquartile range": 0,
      "Above interquartile range": 0,
      "Well above interquartile range": 0,
      "Not enough data to compare": 0,
    };
    let unstableCount = 0;
    for (const mp of filtered) {
      const c = mp.comparison?.comparison_category || "Not enough data to compare";
      counts[c] = (counts[c] || 0) + 1;
      if (mp.comparison?.comparison_stability === "Unstable") unstableCount += 1;
    }

    const notCompCount = counts["Not enough data to compare"];
    els.kpiGrid.innerHTML = `
      <div class="summary-metric">
        <span class="summary-metric-label">Showing:</span>
        <span class="summary-metric-value">${formatInt(filtered.length)} of ${formatInt(state.dataset.mps.length)} MPs</span>
      </div>
      <div class="summary-metric" title="MPs below the 25th percentile (lower quartile) and within the 25th–75th percentile middle band for their distance from London">
        <span class="summary-metric-label">Below / Within IQR${infoTipBtnHtml("Interquartile Range (25th–75th)", "iqr")}:</span>
        <span class="summary-metric-value">${formatInt(counts["Below interquartile range"])} / ${formatInt(counts["Within interquartile range"])}</span>
      </div>
      <div class="summary-metric" title="MPs above the 75th percentile (75th–90th) and above the 90th percentile for their distance from London">
        <span class="summary-metric-label">Above / Well Above IQR:</span>
        <span class="summary-metric-value">${formatInt(counts["Above interquartile range"])} / ${formatInt(counts["Well above interquartile range"])}</span>
      </div>
      <div class="summary-metric" title="${formatInt(notCompCount)} MPs excluded (by-elections, Speaker/Deputy, non-sitting) and ${formatInt(unstableCount)} MPs sitting right on a distance-band boundary">
        <span class="summary-metric-label">Excluded / Unstable Band:</span>
        <span class="summary-metric-value">${formatInt(notCompCount)} / ${formatInt(unstableCount)}</span>
      </div>
      <button type="button" id="exportCsvBtn" class="btn-secondary csv-export-btn" aria-label="Export ${formatInt(filtered.length)} filtered MPs to CSV">Export CSV (${formatInt(filtered.length)})</button>
    `;
    document.getElementById("exportCsvBtn")?.addEventListener("click", exportFilteredCsv);
  }

  function renderDirectory() {
    const filtered = getFilteredMps();
    renderDirectoryKpis(filtered);

    const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
    if (state.currentPage > totalPages) state.currentPage = totalPages;
    if (state.currentPage < 1) state.currentPage = 1;

    const startIdx = (state.currentPage - 1) * PAGE_SIZE;
    const visible = filtered.slice(startIdx, startIdx + PAGE_SIZE);

    if (filtered.length === 0) {
      els.directoryCount.textContent = `Showing 0 of ${formatInt(state.dataset.mps.length)} MPs`;
      els.mpGrid.innerHTML = "";
      els.paginationBar.hidden = true;
      els.directoryEmpty.hidden = false;
      return;
    }

    const rangeStart = startIdx + 1;
    const rangeEnd = startIdx + visible.length;
    els.directoryCount.textContent = `Showing ${formatInt(rangeStart)}–${formatInt(rangeEnd)} of ${formatInt(filtered.length)} matching MPs (${formatInt(state.dataset.mps.length)} total)`;

    els.directoryEmpty.hidden = true;
    els.mpGrid.setAttribute("aria-busy", "false");
    els.mpGrid.innerHTML = visible
      .map((mp) => {
        const expYr = mp.expenses.primary_year_summary;
        const comp = mp.comparison;
        const roles = getRoleBadges(mp);
        const bandTxt =
          comp.comparison_stability === "Unstable"
            ? "Unstable across bands"
            : comp.assigned_band_label || comp.primary_band_candidate || "Distance N/A";

        return `
          <article class="mp-card" data-member-id="${mp.member_id}">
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
              <span class="role-chip">ID #${mp.member_id}</span>
              <span class="role-chip">${escapeHtml(bandTxt)}</span>
              ${roles.slice(0, 2).map((r) => `<span class="role-chip">${escapeHtml(r)}</span>`).join("")}
            </div>

            ${renderPercentileBarHtml(mp, true)}

            <div class="mp-card-metrics">
              <div>
                <div class="kpi-label">Discretionary (${escapeHtml(mp.expenses.primary_year)})</div>
                <div style="font-family: var(--font-mono); font-weight: 700;">${isYearNotInOffice(expYr) ? "Not in office" : formatGBP(expYr.discretionary_gbp)}</div>
              </div>
              <div>
                <div class="kpi-label">Declared Interests &amp; Support</div>
                <div style="font-family: var(--font-mono); font-weight: 700;">${formatGBP(mp.interests.total_declared_gbp)}</div>
              </div>
            </div>

            <div class="card-staffing-line">Staffing (excluded): ${isYearNotInOffice(expYr) ? "Not in office" : formatGBP(expYr.staffing_gbp)}</div>

            <div class="mp-card-footer">
              <button type="button" class="btn-secondary card-compare-btn" data-member-id="${mp.member_id}" aria-label="Add ${escapeHtml(mp.name)} to Compare">Add to Compare</button>
              <a href="/mp/${mp.member_id}" class="card-profile-link" data-member-id="${mp.member_id}" aria-label="View MP Profile for ${escapeHtml(mp.name)}, ${escapeHtml(mp.constituency)}" style="font-weight: 700; text-decoration: none;">View MP Profile →</a>
            </div>
          </article>
        `;
      })
      .join("");

    if (totalPages > 1) {
      els.paginationBar.hidden = false;
      els.paginationBar.innerHTML = `
        <button type="button" id="prevPageBtn" class="btn-secondary" ${state.currentPage <= 1 ? "disabled" : ""}>← Previous</button>
        <span class="pagination-status" aria-live="polite">Page ${state.currentPage} of ${totalPages}</span>
        <button type="button" id="nextPageBtn" class="btn-secondary" ${state.currentPage >= totalPages ? "disabled" : ""}>Next →</button>
      `;
      document.getElementById("prevPageBtn")?.addEventListener("click", () => {
        if (state.currentPage > 1) {
          state.currentPage -= 1;
          renderDirectory();
          els.mpGrid.scrollIntoView({ behavior: "smooth", block: "start" });
        }
      });
      document.getElementById("nextPageBtn")?.addEventListener("click", () => {
        if (state.currentPage < totalPages) {
          state.currentPage += 1;
          renderDirectory();
          els.mpGrid.scrollIntoView({ behavior: "smooth", block: "start" });
        }
      });
    } else {
      els.paginationBar.hidden = true;
    }
  }

  /* Postcode Lookup via https://api.postcodes.io */
  async function handlePostcodeLookup(rawInput) {
    const cleaned = rawInput.trim().toUpperCase();
    const isFull = UK_FULL_POSTCODE_REGEX.test(cleaned);
    const isOut = UK_OUTCODE_REGEX.test(cleaned);
    if (!isFull && !isOut) return false;

    els.postcodeStatus.hidden = false;
    els.postcodeStatus.textContent = `Looking up ${cleaned} via postcodes.io...`;

    try {
      let record = null;
      if (isFull) {
        const resp = await fetch(`https://api.postcodes.io/postcodes/${encodeURIComponent(cleaned)}`);
        const data = await resp.json();
        if (!resp.ok || data.status !== 200 || !data.result) throw new Error(data.error || "Postcode not found");
        record = data.result;
      } else {
        const resp = await fetch(`https://api.postcodes.io/postcodes?q=${encodeURIComponent(cleaned)}&limit=1`);
        const data = await resp.json();
        if (!resp.ok || data.status !== 200 || !Array.isArray(data.result) || !data.result[0]) {
          throw new Error(data.error || "Outward postcode not found");
        }
        record = data.result[0];
      }

      const constituency = record.parliamentary_constituency_2024 || record.parliamentary_constituency;
      if (!constituency) throw new Error("No parliamentary constituency returned");

      const normConst = normalizeText(constituency);
      const match = state.dataset.mps.find((m) => normalizeText(m.constituency) === normConst);
      if (match) {
        els.postcodeStatus.textContent = `Postcode ${record.postcode || cleaned} maps to ${constituency} — opening MP Profile for ${match.name}.`;
        openProfile(match.member_id);
      } else {
        els.postcodeStatus.textContent = `Postcode ${record.postcode || cleaned} maps to "${constituency}", which was not matched in the current dataset.`;
      }
      return true;
    } catch (err) {
      const compact = cleaned.replace(/\s+/g, "");
      const localMatch = state.dataset.mps.find((m) => {
        const pc = String(m.postcode || "").replace(/\s+/g, "").toUpperCase();
        return isFull ? pc === compact : pc.startsWith(compact);
      });
      if (localMatch) {
        els.postcodeStatus.textContent = `Matched ${cleaned} locally to ${localMatch.constituency} — opening MP Profile for ${localMatch.name}.`;
        openProfile(localMatch.member_id);
        return true;
      }
      els.postcodeStatus.textContent = `Could not resolve postcode "${cleaned}" (${err.message}).`;
      return true;
    }
  }

  function formatTelHref(rawPhone) {
    const cleaned = String(rawPhone || "").replace(/[^\d+]/g, "");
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
          <p class="mp-contact-note">Note: MPs' offices generally require your full name and constituency postal address to respond.</p>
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

  /* MP Profile Page (7 Required Sections) */
  function openProfile(memberId, updateHash = true) {
    const mp = state.dataset.mps.find((m) => Number(m.member_id) === Number(memberId));
    if (!mp) return;
    state.selectedMp = mp;
    state.claimFilters = {
      year: mp.expenses.primary_year || "2025-26",
      category: "All",
      keyword: "",
    };
    renderProfile(mp);
    showView("profile", updateHash);
    syncPageHeaderAndTitle(mp);
    setMetaDescription(
      `Explore official IPSA expenses, registered financial interests, voting record, and peer-group spending context for ${mp.name} (${mp.party}, ${mp.constituency}) on MPCheckUK.`
    );
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function renderProfile(mp) {
    const sal = mp.salary;
    const exp = mp.expenses;
    const primaryYr = exp.primary_year;
    const primarySum = exp.primary_year_summary;
    const comp = mp.comparison;
    const stats = comp.peer_group_stats;
    const ints = mp.interests;
    const edge = mp.edge_cases;
    const meta = state.dataset.metadata;
    const roles = getRoleBadges(mp);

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
    // Non-taking MPs show actual IPSA totals whenever claims exist; "Not applicable" only when none are published
    const nonSittingNoClaims = isNonSittingExcluded && totalAllYearClaims === 0;
    // Limited-data panel is reserved strictly for part-year / recent by-election MPs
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
    const candidatePeerCount = getCandidateBandPeerCount(candidateBand);

    // Pre-office years collapsed into a single summary note
    const preOfficeYears = exp.multi_year.filter((y) => isYearNotInOffice(y)).map((y) => y.financial_year);
    const preOfficeRangeStr = formatYearRangeList(preOfficeYears);
    const inOfficeYears = exp.multi_year.filter((y) => !isYearNotInOffice(y));

    // Default headline cards to the most recent in-office year when not in office during primaryYr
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
          : "Office, Accommodation &amp; MP Travel";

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

    // Disable Share Card button when full-year comparison data is insufficient
    const insufficientData = comp.comparison_category === "Not enough data to compare";
    if (els.openShareCardBtn) {
      els.openShareCardBtn.disabled = insufficientData;
      els.openShareCardBtn.textContent = insufficientData
        ? "Share Card Unavailable (Insufficient Data)"
        : "Download / Copy Share Card (PNG)";
      els.openShareCardBtn.title = insufficientData
        ? "Insufficient full-year data to generate comparison card"
        : "";
    }

    // Multi-year trend rows (in-office years only; pre-office years collapsed into one summary note)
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

    // One-off drivers
    const driversHtml =
      (exp.one_off_drivers || []).length > 0
        ? `<ul>${exp.one_off_drivers.map((d) => `<li>${escapeHtml(d)}</li>`).join("")}</ul>`
        : `<p class="kpi-sub">No automated one-off expense drivers flagged for ${escapeHtml(primaryYr)}.</p>`;

    // Staffing & Demand-led claims mount (omitted when cards already show "No claims published yet")
    const staffingMountHtml = headlineNoClaimsYet
      ? `<div id="staffingTableMount"></div>`
      : `<div id="staffingTableMount"><p class="compact-notice" role="status" aria-live="polite">Loading individual staffing and demand-led IPSA records...</p></div>`;

    // Interests table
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

    // Votes & Emissions context
    const allVotes = mp.votes || [];
    const eligibleVotes = allVotes.filter((v) => wasInParliamentOnDate(mp, v.date));
    const recordedVotesCount = eligibleVotes.filter(
      (v) => String(v.vote || "").trim().toLowerCase() !== "no vote recorded"
    ).length;
    const unrecordedVotesCount = Math.max(0, eligibleVotes.length - recordedVotesCount);
    const votesHtml =
      allVotes.length > 0
        ? `
          <h3 style="margin-top: 1.25rem;">Sample of Recent Commons Divisions (Context)</h3>
          <p class="votes-summary">${
            isSpeakerExcluded
              ? "The Speaker and Deputy Speakers do not normally vote in Commons divisions, except to break a tie."
              : isNonSittingExcluded
                ? "Member has not taken their seat in the House of Commons and does not participate in Commons divisions."
                : mp.is_minister
                  ? `Sample of recent divisions: <strong>${formatInt(eligibleVotes.length)}</strong> (${formatInt(recordedVotesCount)} votes recorded; ${formatInt(unrecordedVotesCount)} without a recorded vote — Government Ministers may be absent on official government business or formally paired).`
                  : `Sample of recent divisions: <strong>${formatInt(eligibleVotes.length)}</strong> (${formatInt(recordedVotesCount)} votes recorded; ${formatInt(unrecordedVotesCount)} without a recorded vote).`
          } This table shows a recent sample of key divisions rather than the MP's complete Commons voting record.</p>
          <div class="table-wrap">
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
                    <td><a href="${escapeHtml(v.source_url)}" target="_blank" rel="noopener noreferrer">Parliament Votes ↗</a></td>
                  </tr>
                `
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
          <p class="votes-footnote">${
            isSpeakerExcluded
              ? "Note: By constitutional convention the Speaker and Deputy Speakers remain strictly impartial and only cast a tie-breaking vote."
              : isNonSittingExcluded
                ? "Note: Members who have not taken their seat do not participate in Commons divisions."
                : mp.is_minister
                  ? `Note: "No vote recorded" for a sitting Government Minister may reflect absence on official government business, a formal pair, or an abstention.`
                  : `Note: "No vote recorded" may reflect an abstention, a formal pair, or parliamentary/ministerial absence.`
          }</p>
        `
        : "";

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

    const hasFullYearComparison = comp.comparison_category !== "Not enough data to compare";
    const whatThisShowsTimeframe = hasFullYearComparison
      ? `during ${escapeHtml(String(primaryYr).replace("-", "–"))}`
      : isRoleExcluded
        ? `during ${escapeHtml(String(primaryYr).replace("-", "–"))} (peer benchmarking is not applied to this role)`
        : "once a full financial year of IPSA claims is published";

    const mpContactHtml = renderMpContactCardHtml(mp);
    const contactJumpLink = mpContactHtml ? `<a href="#sec-mp-contact">Contact MP</a>` : "";

    // Keep sticky jump-pill bar synced with active section structure (5 vs 6 sections)
    const jumpNav = document.querySelector("#view-profile .section-jump-nav");
    if (jumpNav) {
      jumpNav.innerHTML = isLimitedNoClaimsMp
        ? `
          <a href="#sec-overview">1. Overview &amp; Context</a>
          ${contactJumpLink}
          <a href="#sec-expenses">2. Expenses &amp; Peer Band</a>
          <a href="#sec-interests">3. Declared Interests</a>
          <a href="#sec-activity">4. Activity &amp; Voting</a>
          <a href="#sec-sources">5. Sources &amp; Corrections</a>
        `
        : `
          <a href="#sec-overview">1. Overview &amp; Context</a>
          ${contactJumpLink}
          <a href="#sec-expenses">2. Discretionary Expenses</a>
          <a href="#sec-staffing">3. Demand-Led &amp; Staffing</a>
          <a href="#sec-interests">4. Declared Interests</a>
          <a href="#sec-activity">5. Activity &amp; Voting</a>
          <a href="#sec-sources">6. Sources &amp; Corrections</a>
        `;
    }

    els.profileContainer.innerHTML = `
      <!-- SECTION 1: MEMBER OVERVIEW & CONTEXT -->
      <section id="sec-overview" class="profile-section" aria-labelledby="h-sec-1">
        <div class="section-kicker">Section 1 of ${totalSections}</div>
        <div class="member-overview-head">
          <div class="member-overview-id">
            <div class="profile-avatar">
              ${
                mp.thumbnail_url
                  ? `<img src="${escapeHtml(mp.thumbnail_url)}" alt="${escapeHtml(mp.name)}" onerror="this.remove();" />`
                  : ""
              }
              <span aria-hidden="true">${escapeHtml(getInitials(mp.name))}</span>
            </div>
            <div>
              <h2 id="h-sec-1" style="margin: 0;">${escapeHtml(mp.name)}</h2>
              <div class="role-badges-row" style="margin-top: 0.35rem; align-items: center;">
                ${renderPartyBadge(mp.party)}
                <span class="mp-sub"><strong>${escapeHtml(mp.constituency)}</strong> · Parliament Member ID <code>#${mp.member_id}</code></span>
              </div>
              <p class="kpi-sub" style="margin: 0.25rem 0 0;">
                Commons start: <code>${escapeHtml(mp.earliest_commons_start_date || "N/A")}</code> ·
                Current seat start: <code>${escapeHtml(edge.current_seat_start_date || mp.membership_start_date || "N/A")}</code>
                ${edge.tenure_years != null ? ` (${edge.tenure_years} years since first elected)` : ""}
              </p>
              ${edge.tenure_note ? `<p class="tenure-note">${escapeHtml(String(edge.tenure_note).replace(/,([^\s\d])/g, ", $1"))}</p>` : ""}
              <div class="role-badges-row">
                ${roles.length ? roles.map((r) => `<span class="role-chip">${escapeHtml(r)}</span>`).join("") : `<span class="role-chip">Backbench MP</span>`}
              </div>
            </div>
          </div>
        </div>

        <!-- Peer Percentile Visual Spectrum Summary -->
        <div class="profile-overview-spectrum">
          ${renderPercentileBarHtml(mp, true)}
        </div>

        <!-- Post-2024 Constituency Geography & Electorate Context -->
        <div class="constituency-context-card" aria-label="Constituency geography and electorate context">
          <div class="constituency-context-grid">
            <div class="constituency-context-metric">
              <span class="kpi-label">Westminster Distance${infoTipBtnHtml("Westminster Distance Band", "distanceBand")}</span>
              <span class="constituency-context-val">${
                mp.distance_from_westminster_miles != null ? `${mp.distance_from_westminster_miles} mi` : "N/A"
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

        <!-- How to Read This Data (placed above financial figures) -->
        <div id="sec-context" class="context-box" style="margin-bottom: 1.15rem;">
          <h3>How to Read This Data</h3>
          <p>
            <strong>What this shows:</strong> How an MP’s office, accommodation, and travel costs compare with peers at a similar distance from Westminster, plus their full itemized Register of Interests below.
          </p>
          <p>
            <strong>Important context:</strong> IPSA claims fund legitimate parliamentary work and <strong>do not imply misconduct or waste</strong>. Because Register totals combine personal earnings, gifts, and campaign support, check the Section 4 breakdown below for individual entries.
          </p>
        </div>

        <!-- 4-Card Official Compensation & Context Overview -->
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
                ? `<div class="limited-data-band-preview"><strong>Assigned distance band (once a full year is published):</strong> ${escapeHtml(candidateBand)}${candidatePeerCount ? ` (n = ${formatInt(candidatePeerCount)} MPs)` : ""}${mp.distance_from_westminster_miles != null ? ` · ${mp.distance_from_westminster_miles} miles from Westminster` : ""}.</div>`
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
              : `${renderPercentileBarHtml(mp, false)}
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

          <h3>Multi-Year Expense Trend</h3>
          ${preOfficeRangeStr ? `<p class="pre-office-note">Not in the House of Commons during <strong>${escapeHtml(preOfficeRangeStr)}</strong>.</p>` : ""}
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
          <div id="claimsTableMount"><p class="compact-notice" role="status" aria-live="polite">Loading individual IPSA claim lines...</p></div>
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

        <div id="interestsTableMount"></div>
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
            <a href="https://hansard.parliament.uk/search/MemberContributions?memberId=${encodeURIComponent(mp.member_id)}&amp;type=Spoken" target="_blank" rel="noopener noreferrer">View spoken contributions in Hansard ↗</a> ·
            <a href="https://members.parliament.uk/member/${encodeURIComponent(mp.member_id)}/contributions" target="_blank" rel="noopener noreferrer">Debate index on parliament.uk ↗</a>.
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
          <p class="compact-notice" role="status" aria-live="polite">Loading official UK Parliament activity records...</p>
        </div>
      </section>

      <!-- SECTION ${totalSections}: COMPACT SOURCES, LICENCE & CORRECTIONS FOOTER -->
      <section id="sec-sources" class="profile-section" aria-labelledby="h-sec-5">
        <div class="section-kicker">Section ${totalSections} of ${totalSections}</div>
        <h2 id="h-sec-5" style="margin-bottom: 0.65rem;">Data Period, Official Sources &amp; Corrections</h2>
        <div id="sec-corrections" class="profile-footer-block">
          <div>
            <strong>Data period:</strong> ${escapeHtml((meta.financial_years || []).join(", "))} (${
              isSpeakerExcluded
                ? "comparison status: <strong>Excluded by parliamentary role</strong>"
                : isNonSittingExcluded
                  ? "comparison status: <strong>Excluded — non-sitting MP</strong>"
                  : isLimitedNoClaimsMp
                    ? "comparison status: <strong>Not enough full-year data yet</strong>"
                    : `primary comparison: <strong>${escapeHtml(primaryYr)}</strong>`
            }) ·
            <strong>Retrieved:</strong> <code>${escapeHtml((meta.generated_at || "N/A").slice(0, 10))}</code> ·
            <strong>Sources:</strong>
            <a href="${escapeHtml(mp.source_links.parliament_profile)}" target="_blank" rel="noopener noreferrer">UK Parliament Profile ↗</a> ·
            <a href="https://hansard.parliament.uk/search/MemberContributions?memberId=${encodeURIComponent(mp.member_id)}&amp;type=Spoken" target="_blank" rel="noopener noreferrer">Hansard Spoken Contributions ↗</a> ·
            <a href="${escapeHtml(mp.source_links.financial_interests)}" target="_blank" rel="noopener noreferrer">Register of Interests ↗</a> ·
            <a href="${escapeHtml(mp.source_links.ipsa_publications)}" target="_blank" rel="noopener noreferrer">IPSA Releases ↗</a> ·
            <a href="${escapeHtml(sal.source_url)}" target="_blank" rel="noopener noreferrer">IPSA Salary ↗</a>
          </div>
          <div class="profile-rss-row">
            <span class="profile-rss-copy">
              <strong>Follow Updates via RSS:</strong> Follow official expense, interest, and voting updates for this MP in a feed reader (e.g. Feedly, NetNewsWire):
            </span>
            <div class="profile-rss-actions">
              <button type="button" id="copyMpRssBtn" class="btn-secondary" data-rss-url="https://mpcheck.uk/mp/${encodeURIComponent(mp.member_id)}/feed.xml">Copy RSS URL</button>
              <a href="/mp/${encodeURIComponent(mp.member_id)}/feed.xml" class="profile-rss-preview-link" target="_blank" rel="noopener noreferrer">Preview Feed ↗</a>
            </div>
          </div>
          <div class="profile-footer-row">
            <span>
              ${escapeHtml(meta.licences?.parliament?.attribution || "Contains Parliamentary information licensed under the Open Parliament Licence v3.0.")}
              (<a href="${escapeHtml(mp.source_links.open_parliament_licence)}" target="_blank" rel="noopener noreferrer">Open Parliament Licence v3.0 ↗</a>).
              Spotted an error or IPSA repayment for ${escapeHtml(mp.name)} (<code>#${mp.member_id}</code>)?
            </span>
            <button type="button" id="profileCorrectionsBtn" class="btn-secondary">Report a correction / Right of Reply →</button>
          </div>
        </div>
      </section>
    `;

    // Wire claims filter toolbar inside Section 2 (when present) and lazy-load per-MP claims JSON
    const yrSel = document.getElementById("claimYearFilter");
    const catSel = document.getElementById("claimCatFilter");
    const kwIn = document.getElementById("claimKwFilter");
    if (yrSel) yrSel.value = state.claimFilters.year;
    if (catSel) catSel.value = state.claimFilters.category;
    if (kwIn) kwIn.value = state.claimFilters.keyword;

    const DEFAULT_CLAIMS_ROWS = 15;
    const DEFAULT_INTERESTS_ROWS = 5;
    let loadedClaims = Array.isArray(exp.all_claims) ? exp.all_claims : null;
    let showAllDiscClaims = false;
    let showAllStaffClaims = false;
    let showAllInterests = false;

    const sortedInterests = [...interestItems].sort((a, b) =>
      String(b.registration_date || "").localeCompare(String(a.registration_date || ""))
    );

    const renderInterestsTable = () => {
      const intMount = document.getElementById("interestsTableMount");
      if (!intMount) return;
      if (sortedInterests.length === 0) {
        intMount.innerHTML = `<div class="empty-state">No active entries in the Register of Members' Financial Interests for this Member ID. <a href="${escapeHtml(mp.source_links.financial_interests)}" target="_blank" rel="noopener noreferrer">Verify on parliament.uk ↗</a></div>`;
        return;
      }
      const shown = showAllInterests ? sortedInterests : sortedInterests.slice(0, DEFAULT_INTERESTS_ROWS);
      intMount.innerHTML = `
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
                      ${it.is_parent_container ? `<span class="role-chip">Parent record (child payments counted separately — individual payments under this agreement are listed separately below)</span>` : ""}
                      ${it.late_registration_flag ? `<span class="role-chip">Published &gt;28 days after event (${it.days_to_register} days — submission or Register cycle)</span>` : ""}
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
                  <td><a href="${escapeHtml(it.source_url)}" target="_blank" rel="noopener noreferrer">Register ↗</a></td>
                </tr>
              `
                )
                .join("")}
            </tbody>
          </table>
        </div>
        ${
          sortedInterests.length > DEFAULT_INTERESTS_ROWS
            ? `
          <div style="display: flex; align-items: center; justify-content: space-between; gap: 0.75rem; margin-top: 0.65rem; flex-wrap: wrap;">
            <span class="kpi-sub">Showing ${formatInt(shown.length)} of ${formatInt(sortedInterests.length)} registered interests (most recent first).</span>
            <button type="button" id="toggleInterestsBtn" class="btn-secondary">
              ${showAllInterests ? `Show Less (Top ${DEFAULT_INTERESTS_ROWS})` : `Show All (${formatInt(sortedInterests.length)} interests)`}
            </button>
          </div>
        `
            : ""
        }
      `;
      document.getElementById("toggleInterestsBtn")?.addEventListener("click", () => {
        showAllInterests = !showAllInterests;
        renderInterestsTable();
      });
    };

    renderInterestsTable();

    const renderStaffingTable = (claimsList) => {
      const staffMount = document.getElementById("staffingTableMount");
      if (!staffMount) return;
      const nonDisc = (claimsList || []).filter(
        (c) => c.financial_year === primaryYr && c.budget_bucket !== "discretionary"
      );
      if (nonDisc.length === 0) {
        staffMount.innerHTML = headlineNoClaimsYet
          ? ""
          : `<p class="compact-notice">No IPSA claims recorded for this period.</p>`;
        return;
      }
      const shown = showAllStaffClaims ? nonDisc : nonDisc.slice(0, DEFAULT_CLAIMS_ROWS);
      staffMount.innerHTML = `
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Date</th>
                <th>Bucket</th>
                <th>IPSA Category &amp; Cost Type</th>
                <th>Details</th>
                <th class="num-cell">Paid</th>
                <th>Source</th>
              </tr>
            </thead>
            <tbody>
              ${shown
                .map(
                  (c) => `
                <tr>
                  <td><code>${escapeHtml(c.date || "—")}</code></td>
                  <td><span class="role-chip">${escapeHtml(c.budget_bucket === "staffing" ? "Staffing" : "Demand-Led")}</span></td>
                  <td><strong>${escapeHtml(c.ipsa_category)}</strong><div class="kpi-sub">${escapeHtml(c.cost_type || "")}</div></td>
                  <td>${escapeHtml(c.details || c.short_description || "—")}</td>
                  <td class="num-cell">${formatClaimAmount(c.amount_paid, c)}</td>
                  <td><a href="${escapeHtml(c.source_url)}" target="_blank" rel="noopener noreferrer">IPSA CSV ↗</a></td>
                </tr>
              `
                )
                .join("")}
            </tbody>
          </table>
        </div>
        ${hasIpsaRedaction(shown) ? `<p class="votes-footnote" style="margin-top: 0.45rem;">Note: <code>[***]</code> indicates text redacted by IPSA under its publication policy.</p>` : ""}
        ${
          nonDisc.length > DEFAULT_CLAIMS_ROWS
            ? `
          <div style="display: flex; align-items: center; justify-content: space-between; gap: 0.75rem; margin-top: 0.65rem; flex-wrap: wrap;">
            <span class="kpi-sub">Showing ${formatInt(shown.length)} of ${formatInt(nonDisc.length)} non-discretionary claims (${escapeHtml(primaryYr)}).</span>
            <button type="button" id="toggleStaffClaimsBtn" class="btn-secondary">
              ${showAllStaffClaims ? `Show Less (Top ${DEFAULT_CLAIMS_ROWS})` : `Show All (${formatInt(nonDisc.length)} claims)`}
            </button>
          </div>
        `
            : ""
        }
      `;
      document.getElementById("toggleStaffClaimsBtn")?.addEventListener("click", () => {
        showAllStaffClaims = !showAllStaffClaims;
        renderStaffingTable(claimsList);
      });
    };

    const renderClaimsTable = () => {
      const mount = document.getElementById("claimsTableMount");
      const toolbar = document.getElementById("claimsToolbar");
      if (!mount) return;
      if (loadedClaims === null) {
        mount.innerHTML = `<p class="compact-notice" role="status" aria-live="polite">Loading individual IPSA claim lines...</p>`;
        return;
      }

      const allDiscClaims = loadedClaims.filter((row) => row.budget_bucket === "discretionary");
      if (allDiscClaims.length === 0) {
        if (toolbar) toolbar.hidden = true;
        mount.innerHTML = `<p class="compact-notice">No IPSA claims recorded for this period.</p>`;
        return;
      }
      if (toolbar) toolbar.hidden = false;

      const y = yrSel.value;
      const c = catSel.value;
      const kw = kwIn.value.trim().toLowerCase();
      state.claimFilters = { year: y, category: c, keyword: kw };

      const discClaims = allDiscClaims.filter((row) => {
        if (y !== "All" && row.financial_year !== y) return false;
        if (c !== "All" && row.ipsa_category !== c) return false;
        if (kw) {
          const hay = `${row.cost_type} ${row.short_description} ${row.details} ${row.ipsa_category}`.toLowerCase();
          if (!hay.includes(kw)) return false;
        }
        return true;
      });

      if (discClaims.length === 0) {
        mount.innerHTML = `<p class="compact-notice">No IPSA claims recorded for this period.</p>`;
        return;
      }

      const shown = showAllDiscClaims ? discClaims : discClaims.slice(0, DEFAULT_CLAIMS_ROWS);
      mount.innerHTML = `
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Date / FY</th>
                <th>IPSA Category &amp; Cost Type</th>
                <th>Description</th>
                <th class="num-cell">Claimed</th>
                <th class="num-cell">Paid</th>
                <th>Source &amp; Retrieved</th>
              </tr>
            </thead>
            <tbody>
              ${shown
                .map(
                  (r) => `
                <tr>
                  <td><code>${escapeHtml(r.date || "—")}</code><div class="kpi-sub">${escapeHtml(r.financial_year)}</div></td>
                  <td><strong>${escapeHtml(r.ipsa_category)}</strong><div class="kpi-sub">${escapeHtml(r.cost_type || "")}</div></td>
                  <td>${escapeHtml(r.details || r.short_description || "—")}</td>
                  <td class="num-cell">${formatClaimAmount(r.amount_claimed, r)}</td>
                  <td class="num-cell">${formatClaimAmount(r.amount_paid, r)}</td>
                  <td>
                    <a href="${escapeHtml(r.source_url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(r.source_name || "IPSA")} ↗</a>
                    <div class="kpi-sub">${escapeHtml((r.retrieved_at || "").slice(0, 10))}</div>
                  </td>
                </tr>
              `
                )
                .join("")}
            </tbody>
          </table>
        </div>
        ${hasIpsaRedaction(shown) ? `<p class="votes-footnote" style="margin-top: 0.45rem;">Note: <code>[***]</code> indicates text redacted by IPSA under its publication policy.</p>` : ""}
        ${
          discClaims.length > DEFAULT_CLAIMS_ROWS
            ? `
          <div style="display: flex; align-items: center; justify-content: space-between; gap: 0.75rem; margin-top: 0.65rem; flex-wrap: wrap;">
            <span class="kpi-sub">Showing ${formatInt(shown.length)} of ${formatInt(discClaims.length)} discretionary claims.</span>
            <button type="button" id="toggleDiscClaimsBtn" class="btn-secondary">
              ${showAllDiscClaims ? `Show Less (Top ${DEFAULT_CLAIMS_ROWS})` : `Show All (${formatInt(discClaims.length)} discretionary claims)`}
            </button>
          </div>
        `
            : ""
        }
      `;
      document.getElementById("toggleDiscClaimsBtn")?.addEventListener("click", () => {
        showAllDiscClaims = !showAllDiscClaims;
        renderClaimsTable();
      });
    };

    const onClaimFilterChange = () => {
      showAllDiscClaims = false;
      renderClaimsTable();
    };
    yrSel?.addEventListener("change", onClaimFilterChange);
    catSel?.addEventListener("change", onClaimFilterChange);
    kwIn?.addEventListener("input", onClaimFilterChange);

    const loadClaimsForMp = async () => {
      const mid = Number(mp.member_id);
      if (loadedClaims !== null) {
        renderClaimsTable();
        renderStaffingTable(loadedClaims);
        return;
      }
      if (state.claimsCache.has(mid)) {
        loadedClaims = state.claimsCache.get(mid);
        renderClaimsTable();
        renderStaffingTable(loadedClaims);
        return;
      }
      const rawClaimsFile = exp.claims_file || `data/claims/${mid}.json`;
      const claimsUrl = rawClaimsFile.startsWith("/") ? rawClaimsFile : `/${rawClaimsFile}`;
      try {
        const resp = await fetch(claimsUrl, { cache: "no-store" });
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        const payload = await resp.json();
        const claimsArr = Array.isArray(payload.claims) ? payload.claims : [];
        state.claimsCache.set(mid, claimsArr);
        // Guard against user switching to another MP while fetch was in flight
        if (state.selectedMp && Number(state.selectedMp.member_id) === mid) {
          loadedClaims = claimsArr;
          renderClaimsTable();
          renderStaffingTable(loadedClaims);
        }
      } catch (err) {
        if (state.selectedMp && Number(state.selectedMp.member_id) === mid) {
          const mount = document.getElementById("claimsTableMount");
          const staffMount = document.getElementById("staffingTableMount");
          const msg = `<div class="empty-state">Unable to load individual claims (${escapeHtml(err.message)}).</div>`;
          if (mount) mount.innerHTML = msg;
          if (staffMount) staffMount.innerHTML = msg;
        }
      }
    };

    loadClaimsForMp();

    // Lazy-load and render Section 5: Parliamentary Activity & Voting
    let loadedActivity = null;
    let activeActivityTab = "votes";
    const actSearchIn = document.getElementById("activitySearchInput");

    const renderActivityPanel = () => {
      const mount = document.getElementById("activityContentMount");
      if (!mount) return;
      if (!loadedActivity) {
        mount.innerHTML = `<p class="compact-notice" role="status" aria-live="polite">Loading official UK Parliament activity records...</p>`;
        return;
      }

      const kw = (actSearchIn?.value || "").trim().toLowerCase();

      if (activeActivityTab === "votes") {
        const recentVotes = (loadedActivity.divisions?.recent || []).filter((v) => {
          if (!kw) return true;
          return `${v.title} ${v.date} ${formatVoteLabel(mp, v)}`.toLowerCase().includes(kw);
        });
        if (recentVotes.length === 0) {
          mount.innerHTML = `<p class="compact-notice">No matching divisions found in the 15 most recent eligible divisions.</p>`;
          return;
        }
        const divs = loadedActivity.divisions || {};
        mount.innerHTML = `
          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr><th>Date</th><th>Division</th><th>Recorded Vote</th><th>Division Result</th><th>Source</th></tr>
              </thead>
              <tbody>
                ${recentVotes
                  .map(
                    (v) => `
                  <tr>
                    <td><code>${escapeHtml(v.date || "—")}</code></td>
                    <td>${escapeHtml(v.title)}</td>
                    <td class="vote-cell"><strong>${escapeHtml(formatVoteLabel(mp, v))}</strong></td>
                    <td class="division-result-cell">Ayes ${formatInt(v.aye_count)} / Noes ${formatInt(v.no_count)}</td>
                    <td><a href="${escapeHtml(v.source_url)}" target="_blank" rel="noopener noreferrer">Parliament Votes ↗</a></td>
                  </tr>
                `
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
          <p class="votes-footnote">
            Showing ${formatInt(recentVotes.length)} most recent eligible divisions (recorded breakdown since ${escapeHtml(formatDateShort(loadedActivity.division_window_start))}: ${formatInt(divs.aye)} Aye, ${formatInt(divs.no)} No, ${formatInt(divs.teller)} Teller).
            <a href="${escapeHtml(divs.source_url || `https://members.parliament.uk/member/${mp.member_id}/voting`)}" target="_blank" rel="noopener noreferrer">View full voting record on parliament.uk ↗</a>
          </p>
        `;
      } else if (activeActivityTab === "questions") {
        const wq = loadedActivity.written_questions || {};
        const recentQ = (wq.recent || []).filter((q) => {
          if (!kw) return true;
          return `${q.heading} ${q.answering_body} ${q.answering_member_name || ""} ${q.question_text} ${q.answer_text || ""} ${q.date_tabled}`
            .toLowerCase()
            .includes(kw);
        });
        if (recentQ.length === 0) {
          mount.innerHTML = `<p class="compact-notice">${
            (wq.recent || []).length === 0
              ? `No written questions recorded for this Member ID. <a href="${escapeHtml(wq.source_url || `https://members.parliament.uk/member/${mp.member_id}/writtenquestions`)}" target="_blank" rel="noopener noreferrer">Verify on parliament.uk ↗</a>`
              : "No written questions match your filter."
          }</p>`;
          return;
        }
        mount.innerHTML = `
          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr><th>Tabled</th><th>Department</th><th>Heading &amp; Question</th><th>Answered</th><th>Source</th></tr>
              </thead>
              <tbody>
                ${recentQ
                  .map((q, idx) => {
                    const ansId = `wq-ans-${mp.member_id}-${idx}`;
                    const hasAns = Boolean(q.answer_text && String(q.answer_text).trim());
                    const ansParas = hasAns
                      ? String(q.answer_text)
                          .split(/\n{2,}/)
                          .filter(Boolean)
                          .map((p) => `<p>${escapeHtml(p)}</p>`)
                          .join("")
                      : "";
                    const ansWho = q.answering_member_name ? ` — ${escapeHtml(q.answering_member_name)}` : "";
                    const ansWhen = q.date_answered ? ` (${escapeHtml(q.date_answered)})` : "";
                    return `
                  <tr>
                    <td><code>${escapeHtml(q.date_tabled || "—")}</code></td>
                    <td><strong>${escapeHtml(q.answering_body || "—")}</strong></td>
                    <td>
                      <div><strong>${escapeHtml(q.heading || "Written Question")}</strong></div>
                      ${q.question_text ? `<div class="kpi-sub">${escapeHtml(q.question_text)}</div>` : ""}
                      ${
                        hasAns
                          ? `
                        <button type="button" class="btn-secondary wq-answer-toggle" data-target="${ansId}" aria-expanded="false" aria-controls="${ansId}">
                          View official answer ▾
                        </button>
                        <div id="${ansId}" class="wq-answer-box" hidden>
                          <div class="wq-answer-meta">Official Ministerial Answer${ansWho}${ansWhen}</div>
                          <div class="wq-answer-body">${ansParas}</div>
                        </div>
                      `
                          : `<div style="margin-top: 0.4rem;"><span class="role-chip">Awaiting ministerial answer</span></div>`
                      }
                    </td>
                    <td><code>${escapeHtml(q.date_answered || "Pending")}</code></td>
                    <td><a href="${escapeHtml(q.source_url)}" target="_blank" rel="noopener noreferrer">Question ↗</a></td>
                  </tr>
                `;
                  })
                  .join("")}
              </tbody>
            </table>
          </div>
          <p class="votes-footnote">
            Showing ${formatInt(recentQ.length)} of ${formatInt(wq.total)} total written questions tabled.
            <a href="${escapeHtml(wq.source_url || `https://members.parliament.uk/member/${mp.member_id}/writtenquestions`)}" target="_blank" rel="noopener noreferrer">View all written questions on parliament.uk ↗</a>
          </p>
        `;
        mount.querySelectorAll(".wq-answer-toggle").forEach((btn) => {
          btn.addEventListener("click", () => {
            const box = document.getElementById(btn.dataset.target);
            if (!box) return;
            const willOpen = box.hidden;
            box.hidden = !willOpen;
            btn.setAttribute("aria-expanded", String(willOpen));
            btn.textContent = willOpen ? "Hide official answer ▴" : "View official answer ▾";
          });
        });
      } else {
        const comms = (loadedActivity.active_committees || []).filter((c) => {
          if (!kw) return true;
          return `${c.name} ${c.start_date || ""}`.toLowerCase().includes(kw);
        });
        if (comms.length === 0) {
          mount.innerHTML = `<p class="compact-notice">${
            (loadedActivity.active_committees || []).length === 0
              ? "No active House of Commons Select Committee memberships recorded."
              : "No active committees match your filter."
          }</p>`;
          return;
        }
        mount.innerHTML = `
          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr><th>Committee</th><th>Member Since</th><th>Source</th></tr>
              </thead>
              <tbody>
                ${comms
                  .map(
                    (c) => `
                  <tr>
                    <td><strong>${escapeHtml(c.name)}</strong></td>
                    <td><code>${escapeHtml(c.start_date ? String(c.start_date).slice(0, 10) : "—")}</code></td>
                    <td><a href="${escapeHtml(c.source_url)}" target="_blank" rel="noopener noreferrer">Committee ↗</a></td>
                  </tr>
                `
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        `;
      }
    };

    document.querySelectorAll(".activity-tab-btn[data-activity-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        activeActivityTab = btn.dataset.activityTab;
        document.querySelectorAll(".activity-tab-btn[data-activity-tab]").forEach((b) => {
          b.setAttribute("aria-selected", String(b === btn));
        });
        renderActivityPanel();
      });
    });
    actSearchIn?.addEventListener("input", renderActivityPanel);

    const loadActivityForMp = async () => {
      const syncActivityCounts = (act) => {
        if (!act) return;
        const wqTotal = Math.max(Number(act.written_questions?.total || 0), (act.written_questions?.recent || []).length);
        const wqValEl = document.getElementById("activityWqTotalVal");
        if (wqValEl) wqValEl.textContent = formatInt(wqTotal);
        const vBtn = document.querySelector('.activity-tab-btn[data-activity-tab="votes"]');
        if (vBtn) vBtn.textContent = `Recent Votes (${formatInt((act.divisions?.recent || []).length)})`;
        const qBtn = document.querySelector('.activity-tab-btn[data-activity-tab="questions"]');
        if (qBtn) qBtn.textContent = `Written Questions (${formatInt(wqTotal)})`;
        const cBtn = document.querySelector('.activity-tab-btn[data-activity-tab="committees"]');
        if (cBtn) cBtn.textContent = `Active Committees (${formatInt((act.active_committees || []).length)})`;
      };

      const mid = Number(mp.member_id);
      if (state.activityCache.has(mid)) {
        loadedActivity = state.activityCache.get(mid);
        syncActivityCounts(loadedActivity);
        renderActivityPanel();
        return;
      }
      const rawActFile = mp.activity_summary?.activity_file || `data/activity/${mid}.json`;
      const actUrl = rawActFile.startsWith("/") ? rawActFile : `/${rawActFile}`;
      try {
        const resp = await fetch(actUrl, { cache: "no-store" });
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        const payload = await resp.json();
        state.activityCache.set(mid, payload);
        if (state.selectedMp && Number(state.selectedMp.member_id) === mid) {
          loadedActivity = payload;
          syncActivityCounts(loadedActivity);
          renderActivityPanel();
        }
      } catch (err) {
        if (state.selectedMp && Number(state.selectedMp.member_id) === mid) {
          const mount = document.getElementById("activityContentMount");
          if (mount) {
            mount.innerHTML = `<p class="compact-notice">Unable to load parliamentary activity records (${escapeHtml(err.message)}).</p>`;
          }
        }
      }
    };
    loadActivityForMp();

    document.getElementById("copyMpRssBtn")?.addEventListener("click", async (e) => {
      const btn = e.currentTarget;
      const rssUrl = btn.getAttribute("data-rss-url") || `https://mpcheck.uk/mp/${mp.member_id}/feed.xml`;
      try {
        await navigator.clipboard.writeText(rssUrl);
        btn.textContent = "Copied";
        clearTimeout(btn._rssTimer);
        btn._rssTimer = setTimeout(() => {
          btn.textContent = "Copy RSS URL";
        }, 2000);
      } catch (_) {
        showToast(`RSS URL: ${rssUrl}`);
      }
    });

    document.getElementById("profileCorrectionsBtn").addEventListener("click", () => {
      if (els.contactTopic) els.contactTopic.value = "Data Correction / Right-of-Reply";
      if (els.contactMpRef) {
        els.contactMpRef.value = `${mp.name} (ID #${mp.member_id}) — https://mpcheck.uk/mp/${mp.member_id}`;
      }
      if (els.contactFormStatus) {
        els.contactFormStatus.hidden = true;
        els.contactFormStatus.textContent = "";
      }
      showView("contact");
      window.scrollTo({ top: 0, behavior: "smooth" });
      requestAnimationFrame(() => {
        els.contactMessage?.focus({ preventScroll: true });
      });
    });
  }

  /* Compare Two MPs View */
  function initCompareSelectors() {
    const opts = state.dataset.mps
      .map((m) => `<option value="${m.member_id}">${escapeHtml(m.name)} — ${escapeHtml(m.constituency)} (${escapeHtml(m.party)})</option>`)
      .join("");
    els.compareSelectA.innerHTML = opts;
    els.compareSelectB.innerHTML = opts;
    if (state.dataset.mps.length >= 2) {
      els.compareSelectA.value = String(state.dataset.mps[0].member_id);
      els.compareSelectB.value = String(state.dataset.mps[1].member_id);
    }
  }

  function renderCompareView() {
    if (!state.dataset) return;
    const mpA = state.dataset.mps.find((m) => String(m.member_id) === els.compareSelectA.value);
    const mpB = state.dataset.mps.find((m) => String(m.member_id) === els.compareSelectB.value);
    if (!mpA || !mpB) return;
    if (state.currentView === "compare") {
      document.title = `Compare ${mpA.name} vs ${mpB.name} | MPCheckUK`;
      setMetaDescription(
        `Side-by-side comparison of official IPSA expenses, registered interests, and peer-group spending context for ${mpA.name} and ${mpB.name} on MPCheckUK.`
      );
    }

    const card = (mp) => {
      const exp = mp.expenses;
      const sum = exp.primary_year_summary;
      const roles = getRoleBadges(mp);
      return `
        <div class="kpi-card">
          <h3 style="margin: 0 0 0.3rem; font-family: var(--font-serif);">${escapeHtml(mp.name)}</h3>
          <div class="role-badges-row" style="margin-bottom: 0.45rem; align-items: center;">
            ${renderPartyBadge(mp.party)}
            <span class="mp-sub">${escapeHtml(mp.constituency)} · ID #${mp.member_id}</span>
          </div>
          <div class="role-badges-row" style="margin-bottom: 0.75rem;">
            <span class="role-chip">Commons start: ${escapeHtml(mp.earliest_commons_start_date || "N/A")}</span>
            ${roles.map((r) => `<span class="role-chip">${escapeHtml(r)}</span>`).join("")}
          </div>

          ${renderPercentileBarHtml(mp, false)}

          <table class="data-table" style="margin-top: 0.85rem;">
            <tbody>
              <tr><th>MP Base Salary (${escapeHtml(mp.salary.salary_year)})</th><td class="num-cell">${mp.edge_cases?.is_non_sitting ? "Not drawn" : formatGBP(mp.salary.base_salary_gbp)}</td></tr>
              ${exp.multi_year
                .map((y) => `<tr><th>Discretionary ${escapeHtml(y.financial_year)}${y.is_complete_year ? "" : " (YTD)"}</th><td class="num-cell">${isYearNotInOffice(y) ? "Not in office" : formatGBP(y.discretionary_gbp)}</td></tr>`)
                .join("")}
              <tr><th>Staffing Context (Excluded)</th><td class="num-cell">${isYearNotInOffice(sum) ? "Not in office" : formatGBP(sum.staffing_gbp)}</td></tr>
              <tr><th>Demand-Led Context (Excluded)</th><td class="num-cell">${isYearNotInOffice(sum) ? "Not in office" : formatGBP(sum.demand_led_gbp)}</td></tr>
              <tr><th>Declared Interests &amp; Support</th><td class="num-cell">${formatGBP(mp.interests.total_declared_gbp)} (${formatInt(mp.interests.entry_count_counted)})</td></tr>
              <tr><th>Estimated Flight CO2e</th><td class="num-cell">${isYearNotInOffice(sum) ? "N/A" : `${(mp.emissions?.total_tonnes_co2e || 0).toFixed(2)} t`}</td></tr>
            </tbody>
          </table>

          <div style="margin-top: 0.85rem;">
            <button type="button" class="btn-secondary compare-open-profile" data-member-id="${mp.member_id}">Open Full MP Profile →</button>
          </div>
        </div>
      `;
    };

    els.compareResult.innerHTML = `<div class="two-col-grid">${card(mpA)}${card(mpB)}</div>`;
    els.compareResult.querySelectorAll(".compare-open-profile").forEach((btn) => {
      btn.addEventListener("click", () => openProfile(btn.dataset.memberId));
    });
  }

  /* Methodology & Sources View (renders public/data/methodology.json) */
  function renderMethodologyView() {
    const meth = state.methodology;
    if (!meth) {
      els.methodologyContainer.innerHTML = `<div class="empty-state">Methodology metadata (data/methodology.json) could not be loaded.</div>`;
      return;
    }

    const cfg = meth.committed_config || {};
    const peerSum = meth.peer_summary || {};
    const recon = meth.reconciliation_against_ipsa_total_spend?.by_year || {};
    const conf = meth.confounder_distributions || {};
    const std = meth.standards_commissioner_source || {};

    const reconRows = Object.values(recon)
      .map(
        (r) => `
        <tr>
          <td><strong>${escapeHtml(r.financial_year)}</strong></td>
          <td class="num-cell">${formatInt(r.total_spend_mp_count)}</td>
          <td class="num-cell">${formatGBP(r.office_spend_total_spend_gbp)}</td>
          <td class="num-cell">${formatGBP(r.office_diff_gbp)}</td>
          <td class="num-cell">${formatGBP(r.accommodation_spend_total_spend_gbp)}</td>
          <td class="num-cell">${formatGBP(r.accommodation_diff_gbp)}</td>
          <td class="num-cell">${formatGBP(r.staffing_total_spend_gbp)}</td>
          <td class="num-cell">${formatGBP(r.staffing_diff_gbp)}</td>
        </tr>
      `
      )
      .join("");

    const roleRows = Object.entries(conf.by_role || {})
      .map(
        ([role, st]) => `
        <tr>
          <td><strong>${escapeHtml(role)}</strong></td>
          <td class="num-cell">${formatInt(st.peer_count)}</td>
          <td class="num-cell">${formatGBP(st.q25_gbp)}</td>
          <td class="num-cell">${formatGBP(st.median_gbp)}</td>
          <td class="num-cell">${formatGBP(st.q75_gbp)}</td>
          <td class="num-cell">${formatGBP(st.iqr_gbp)}</td>
        </tr>
      `
      )
      .join("");

    els.methodologyContainer.innerHTML = `
      <div class="profile-section">
        <div class="section-kicker">Methodology &amp; Reproducibility</div>
        <h2>How MPCheckUK Contextualises MP Spending</h2>
        <p>
          All rules and thresholds are fixed in <code>config.json</code> before processing and applied identically across all ${formatInt(state.dataset?.mps?.length)} MPs. No traffic lights, verdict scores, or manual exceptions are used.
        </p>

        <h3>1. Peer Groups &amp; Thresholds</h3>
        <ul>
          <li><strong>Distance bands:</strong> London (&le; 16 mi), Under 100 Miles (&lt; 100 mi), 100–250 Miles (&le; 250 mi), 250+ Miles (&gt; 250 mi).</li>
          <li><strong>Minimum sample (<code>n &ge; ${escapeHtml(cfg.distance_bands?.min_peer_group_size)}</code>):</strong> Undersized bands merge with the nearest band or show <em>Not enough data to compare</em>.</li>
          <li><strong>5-state interquartile scale (discretionary costs only):</strong> <em>Below</em> (&lt; ${escapeHtml(cfg.peer_comparison_rules?.below_iqr_max_percentile ?? 25)}th), <em>Within</em> (${escapeHtml(cfg.peer_comparison_rules?.below_iqr_max_percentile ?? 25)}th–${escapeHtml(cfg.peer_comparison_rules?.within_peer_range_max_percentile)}th), <em>Above</em> (&gt; 75th–${escapeHtml(cfg.peer_comparison_rules?.above_peer_range_max_percentile)}th), <em>Well above</em> (&gt; 90th), or <em>Not enough data to compare</em>.</li>
          <li><strong>Sensitivity check:</strong> Re-tests bands at 20 / 85 / 220 miles. MPs whose category shifts are marked <strong>Unstable</strong> with band labels hidden (<strong>${formatInt(peerSum.sensitivity_unstable_count)}</strong> MPs).</li>
        </ul>

        <h3>2. Edge Cases &amp; Excluded Costs</h3>
        <ul>
          <li><strong>Part-year &amp; first-year MPs:</strong> MPs with &lt; ${escapeHtml(cfg.edge_cases?.part_year_min_days_in_primary_fy)} days in ${escapeHtml(String(cfg.financial_years?.primary_comparison_year || "2025-26").replace("-", "–"))} show <em>Not enough data to compare</em>; MPs with &le; 365 days total tenure are flagged <em>First year in post</em>.</li>
          <li><strong>Excluded roles:</strong> Speaker, Deputy Speakers, and non-sitting MPs are excluded from peer benchmarking (<strong>${formatInt(peerSum.excluded_mp_count)}</strong> MPs excluded; <strong>${formatInt(peerSum.comparable_mp_count)}</strong> compared).</li>
          <li><strong>Separated costs:</strong> Staffing payroll, staff travel, security, disability assistance, dependant travel, and winding-up costs are shown separately and excluded from peer comparisons.</li>
        </ul>

        <h3>3. Official IPSA Total Spend Reconciliation</h3>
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
            <tbody>${reconRows || `<tr><td colspan="8">No reconciliation rows loaded.</td></tr>`}</tbody>
          </table>
        </div>
        <p class="kpi-sub" style="margin-top: 0.55rem;">
          Diff columns compare summed claim lines against IPSA’s annual <code>totalSpend</code> release, reflecting negative adjustments, late reconciliations, or non-member entries.
        </p>

        <h3 style="margin-top: 1.25rem;">4. Distribution by Parliamentary Role (Role &amp; Seniority Check)</h3>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Role Group</th>
                <th class="num-cell">Count</th>
                <th class="num-cell">Q25</th>
                <th class="num-cell">Median</th>
                <th class="num-cell">Q75</th>
                <th class="num-cell">IQR</th>
              </tr>
            </thead>
            <tbody>${roleRows}</tbody>
          </table>
        </div>

        <h3 style="margin-top: 1.25rem;">5. Featured Officeholders &amp; Party Leaders</h3>
        <div class="context-box" style="margin-bottom: 1rem;">
          <p>Front-page Quick Access cards feature the Prime Minister, Leader of the Opposition, and sitting House of Commons leaders of national political parties active across Great Britain. All featured profiles are matched strictly by official Parliament Member ID and are never selected based on spending figures.</p>
        </div>

        <h3 style="margin-top: 1.25rem;">6. Known Limitations &amp; Licence</h3>
        <ul>
          <li><strong>Standards Commissioner pages:</strong> <code>www.parliament.uk</code> HTML pages block automated fetches (HTTP 403); official rectification records from <code>interests-api.parliament.uk</code> are included.</li>
          <li><strong>2026–27 YTD:</strong> Published incrementally by IPSA for trend context only; peer comparisons use the latest completed year (${escapeHtml(String(cfg.financial_years?.primary_comparison_year || "2025-26").replace("-", "–"))}).</li>
          <li><strong>Parliamentary Activity &amp; Voting (v2.1):</strong> Sourced strictly by official Parliament Member ID from the UK Parliament Commons Votes API (divisions since July 2024, filtered to each MP’s active tenure start), Written Questions API (including official ministerial answers), and Committees API. Activity metrics are never merged with financial figures.</li>
          <li><strong>Validation &amp; licence:</strong> ${formatInt(meth.pilot_sample_validation?.pilot_sample_count)}-MP stratified pilot audit passed before export; contains Parliamentary information licensed under the Open Parliament Licence v3.0.</li>
        </ul>
      </div>
    `;
  }

  /* Neutral 1200x675 PNG Share Card */
  function wrapText(ctx, text, x, y, maxW, lineH) {
    const words = text.split(/\s+/);
    let line = "";
    let cy = y;
    for (let i = 0; i < words.length; i += 1) {
      const test = line ? `${line} ${words[i]}` : words[i];
      if (ctx.measureText(test).width > maxW && line) {
        ctx.fillText(line, x, cy);
        line = words[i];
        cy += lineH;
      } else {
        line = test;
      }
    }
    if (line) {
      ctx.fillText(line, x, cy);
      cy += lineH;
    }
    return cy;
  }

  function renderShareCard(mp) {
    const canvas = els.shareCanvas;
    const ctx = canvas.getContext("2d");
    const W = canvas.width;
    const H = canvas.height;

    ctx.fillStyle = "#f6f7f9";
    ctx.fillRect(0, 0, W, H);

    // Header bar
    ctx.fillStyle = "#12263a";
    ctx.fillRect(0, 0, W, 112);
    ctx.fillStyle = "#60a5fa";
    ctx.fillRect(0, 112, W, 5);

    ctx.fillStyle = "#ffffff";
    ctx.font = "700 28px Inter, system-ui, sans-serif";
    ctx.fillText("MPCheckUK — MP Spending in Context", 52, 54);
    ctx.fillStyle = "#cbd5e1";
    ctx.font = "500 19px Inter, system-ui, sans-serif";
    ctx.fillText(
      `Financial Year ${mp.expenses.primary_year}  •  Parliament Member ID #${mp.member_id}`,
      52,
      88
    );

    // Card body
    ctx.fillStyle = "#ffffff";
    ctx.strokeStyle = "#cbd5e1";
    ctx.lineWidth = 2;
    ctx.fillRect(48, 144, W - 96, H - 216);
    ctx.strokeRect(48, 144, W - 96, H - 216);

    ctx.fillStyle = "#111827";
    ctx.font = "700 36px Georgia, serif";
    ctx.fillText(mp.name, 80, 202);

    ctx.fillStyle = "#374151";
    ctx.font = "500 22px Inter, system-ui, sans-serif";
    ctx.fillText(`${mp.party}  •  ${mp.constituency}`, 80, 238);

    // Neutral Peer Range pill
    const comp = mp.comparison;
    const pillText =
      comp.percentile_rank != null
        ? `${comp.comparison_category}  (${formatOrdinal(comp.percentile_rank)} percentile${comp.assigned_band_label ? ` · ${comp.assigned_band_label}` : " · Band withheld"})`
        : `${comp.comparison_category}`;
    ctx.font = "700 20px Inter, system-ui, sans-serif";
    const pillW = Math.min(W - 160, ctx.measureText(pillText).width + 44);
    ctx.fillStyle = "#eff6ff";
    ctx.strokeStyle = "#93c5fd";
    ctx.lineWidth = 2;
    ctx.fillRect(80, 260, pillW, 44);
    ctx.strokeRect(80, 260, pillW, 44);
    ctx.fillStyle = "#1e3a8a";
    ctx.fillText(pillText, 102, 289);

    // 3 factual templated bullets
    ctx.fillStyle = "#1f2937";
    ctx.font = "500 20px Inter, system-ui, sans-serif";
    const bullets = String(mp.templated_summary || "")
      .split("\n")
      .map((s) => s.trim())
      .filter(Boolean)
      .slice(0, 3);
    let y = 342;
    for (const b of bullets) {
      y = wrapText(ctx, b, 80, y, W - 164, 29);
      y += 12;
    }

    // Neutral footer with MPCheckUK branding & Open Parliament Licence
    ctx.fillStyle = "#4b5563";
    ctx.font = "600 16px Inter, system-ui, sans-serif";
    ctx.fillText(
      "MPCheckUK  •  Sources: IPSA & UK Parliament APIs (Open Parliament Licence v3.0)  •  Factual reference only",
      52,
      H - 28
    );

    return new Promise((resolve) => {
      canvas.toBlob((blob) => {
        resolve({ blob, dataUrl: canvas.toDataURL("image/png") });
      }, "image/png");
    });
  }

  async function openShareModal(mp) {
    if (mp?.comparison?.comparison_category === "Not enough data to compare") {
      showToast("Insufficient full-year data to generate comparison card.");
      return;
    }
    const { blob, dataUrl } = await renderShareCard(mp);
    state.lastShareBlob = blob;
    const slug = normalizeText(mp.name).replace(/\s+/g, "-") || "mp";
    state.lastShareFilename = `mpcheckuk-${slug}.png`;
    els.sharePreviewImg.src = dataUrl;
    els.shareModal.showModal();
  }

  /* Event Binding */
  function bindEvents() {
    els.brandHomeLink.addEventListener("click", (e) => {
      e.preventDefault();
      syncPageHeaderAndTitle(null);
      showView("directory");
    });

    els.footerContactLink?.addEventListener("click", (e) => {
      e.preventDefault();
      showView("contact");
      window.scrollTo({ top: 0, behavior: "smooth" });
    });

    els.copyContactEmailBtn?.addEventListener("click", async () => {
      const btn = els.copyContactEmailBtn;
      try {
        await navigator.clipboard.writeText("contact@mpcheck.uk");
        btn.textContent = "Copied!";
        clearTimeout(btn._resetTimer);
        btn._resetTimer = setTimeout(() => {
          btn.textContent = "Copy";
        }, 2000);
      } catch (_) {
        showToast("Email: contact@mpcheck.uk");
      }
    });

    document.querySelectorAll(".nav-btn[data-view]").forEach((btn) => {
      btn.addEventListener("click", () => {
        showView(btn.dataset.view);
      });
    });

    document.getElementById("navAboutFaqLink")?.addEventListener("click", (e) => {
      e.preventDefault();
      if (state.currentView !== "directory") {
        syncPageHeaderAndTitle(null);
        showView("directory");
      }
      document.getElementById("about-methodology")?.scrollIntoView({ behavior: "smooth", block: "start" });
      history.replaceState(null, "", "/#about-methodology");
    });

    els.searchInput.addEventListener("input", () => {
      const val = els.searchInput.value;
      els.clearSearchBtn.hidden = val.length === 0;
      state.filters.query = val;
      state.currentPage = 1;
      if (state.currentView !== "directory" && !UK_FULL_POSTCODE_REGEX.test(val.trim()) && !UK_OUTCODE_REGEX.test(val.trim())) {
        showView("directory");
      }
      syncFiltersToUrl();
      renderDirectory();
    });

    els.clearSearchBtn.addEventListener("click", () => {
      els.searchInput.value = "";
      els.clearSearchBtn.hidden = true;
      els.postcodeStatus.hidden = true;
      state.filters.query = "";
      state.currentPage = 1;
      syncFiltersToUrl();
      renderDirectory();
      els.searchInput.focus();
    });

    els.searchForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const q = els.searchInput.value.trim();
      if (!q) return;
      const handled = await handlePostcodeLookup(q);
      if (!handled) {
        showView("directory");
        const matches = getFilteredMps();
        if (matches.length === 1) openProfile(matches[0].member_id);
      }
    });

    document.querySelectorAll(".postcode-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        const pc = chip.dataset.postcode || "";
        els.searchInput.value = pc;
        els.clearSearchBtn.hidden = false;
        handlePostcodeLookup(pc);
      });
    });

    const onFilterChange = () => {
      state.filters.peerState = els.stateFilter.value;
      state.filters.band = els.bandFilter.value;
      state.filters.party = els.partyFilter.value;
      state.currentPage = 1;
      updateFilterControlsUi();
      syncFiltersToUrl();
      renderDirectory();
    };
    els.stateFilter.addEventListener("change", onFilterChange);
    els.bandFilter.addEventListener("change", onFilterChange);
    els.partyFilter.addEventListener("change", onFilterChange);

    const bindToggleFilter = (btn, key) => {
      btn?.addEventListener("click", () => {
        state.filters[key] = !state.filters[key];
        state.currentPage = 1;
        updateFilterControlsUi();
        syncFiltersToUrl();
        renderDirectory();
      });
    };
    bindToggleFilter(els.toggleMinisterBtn, "minister");
    bindToggleFilter(els.toggleCommitteeBtn, "committee");

    document.querySelectorAll(".adv-filter-toggle[data-adv-filter]").forEach((btn) => {
      bindToggleFilter(btn, btn.dataset.advFilter);
    });

    els.resetFiltersBtn.addEventListener("click", () => {
      state.filters = {
        query: "",
        peerState: "All",
        band: "All",
        party: "All",
        minister: false,
        committee: false,
        unstable: false,
        firstYear: false,
        partYear: false,
        highCo2: false,
      };
      state.currentPage = 1;
      els.postcodeStatus.hidden = true;
      updateFilterControlsUi();
      if (els.advancedFiltersDrawer) {
        els.advancedFiltersDrawer.open = false;
      }
      if (state.currentView === "directory") {
        history.replaceState(null, "", "/");
      }
      renderDirectory();
    });

    els.openTechNotesFromHomeBtn?.addEventListener("click", () => {
      showView("methodology");
      const techDetails = document.getElementById("technicalDeveloperNotes");
      if (techDetails) {
        techDetails.open = true;
        techDetails.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    });

    els.featuredMethodologyLink?.addEventListener("click", () => {
      showView("methodology");
      window.scrollTo({ top: 0, behavior: "smooth" });
    });

    els.featuredLeadersGrid?.addEventListener("click", (e) => {
      const cmpBtn = e.target.closest(".card-compare-btn");
      if (cmpBtn) {
        e.stopPropagation();
        addMemberToCompare(cmpBtn.dataset.memberId, false);
        return;
      }
      const link = e.target.closest(".card-profile-link");
      if (link) {
        e.preventDefault();
        openProfile(link.dataset.memberId);
        return;
      }
      const card = e.target.closest(".leader-card");
      if (card) openProfile(card.dataset.memberId);
    });

    els.mpGrid.addEventListener("click", (e) => {
      const cmpBtn = e.target.closest(".card-compare-btn");
      if (cmpBtn) {
        e.stopPropagation();
        addMemberToCompare(cmpBtn.dataset.memberId, false);
        return;
      }
      const link = e.target.closest(".card-profile-link");
      if (link) {
        e.preventDefault();
        openProfile(link.dataset.memberId);
        return;
      }
      const card = e.target.closest(".mp-card");
      if (card) openProfile(card.dataset.memberId);
    });

    els.backToDirectoryBtn.addEventListener("click", () => showView("directory"));

    els.compareThisMpBtn.addEventListener("click", () => {
      if (state.selectedMp) {
        els.compareSelectA.value = String(state.selectedMp.member_id);
      }
      showView("compare");
    });

    els.openShareCardBtn.addEventListener("click", () => {
      if (state.selectedMp) openShareModal(state.selectedMp);
    });

    els.compareSelectA.addEventListener("change", renderCompareView);
    els.compareSelectB.addEventListener("change", renderCompareView);

    els.closeShareModalBtn.addEventListener("click", () => els.shareModal.close());
    els.shareModal.addEventListener("click", (e) => {
      if (e.target === els.shareModal) els.shareModal.close();
    });

    els.downloadSharePngBtn.addEventListener("click", () => {
      if (!state.lastShareBlob) return;
      const url = URL.createObjectURL(state.lastShareBlob);
      const a = document.createElement("a");
      a.href = url;
      a.download = state.lastShareFilename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      showToast(`Downloaded ${state.lastShareFilename}`);
    });

    els.copyShareImageBtn.addEventListener("click", async () => {
      if (!state.lastShareBlob) return;
      try {
        if (navigator.clipboard && window.ClipboardItem) {
          await navigator.clipboard.write([new ClipboardItem({ "image/png": state.lastShareBlob })]);
          showToast("Summary card PNG copied to clipboard.");
          return;
        }
      } catch (_) {
        // Fallback to text
      }
      if (state.selectedMp) {
        await navigator.clipboard?.writeText(state.selectedMp.templated_summary);
        showToast("Copied factual summary text to clipboard.");
      }
    });

    els.copyShareTextBtn.addEventListener("click", async () => {
      if (!state.selectedMp) return;
      await navigator.clipboard?.writeText(state.selectedMp.templated_summary);
      showToast("Copied factual summary text to clipboard.");
    });

    // Global accessible ? info tooltip delegation (click, keyboard focus, hover, Escape)
    document.addEventListener("click", (e) => {
      const btn = e.target.closest(".info-tip-btn");
      if (btn) {
        e.preventDefault();
        e.stopPropagation();
        if (!els.infoTipPopover.hidden && els.infoTipPopover._trigger === btn) {
          hideInfoTip();
        } else {
          showInfoTip(btn);
        }
        return;
      }
      if (!e.target.closest("#infoTipPopover")) hideInfoTip();
    });
    document.addEventListener("mouseover", (e) => {
      const btn = e.target.closest(".info-tip-btn");
      if (btn) showInfoTip(btn);
    });
    document.addEventListener("mouseout", (e) => {
      const btn = e.target.closest(".info-tip-btn");
      if (btn && !btn.contains(e.relatedTarget) && e.relatedTarget !== els.infoTipPopover) {
        hideInfoTip();
      }
    });
    document.addEventListener("focusin", (e) => {
      const btn = e.target.closest(".info-tip-btn");
      if (btn) showInfoTip(btn);
    });
    document.addEventListener("focusout", (e) => {
      if (e.target.closest(".info-tip-btn")) hideInfoTip();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") hideInfoTip();
    });
    window.addEventListener("scroll", hideInfoTip, { passive: true });

    els.contactForm?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const statusEl = els.contactFormStatus;
      const submitBtn = els.contactSubmitBtn;
      const msgVal = (els.contactMessage?.value || "").trim();
      const emailVal = (els.contactEmail?.value || "").trim();

      const setStatus = (text, kind) => {
        if (!statusEl) return;
        statusEl.hidden = false;
        statusEl.className = `contact-status ${kind ? `is-${kind}` : ""}`.trim();
        statusEl.textContent = text;
      };

      if (!msgVal) {
        setStatus("Please enter a message before sending.", "error");
        els.contactMessage?.focus();
        return;
      }
      if (emailVal && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(emailVal)) {
        setStatus("Please enter a valid email address, or leave the email field blank.", "error");
        els.contactEmail?.focus();
        return;
      }

      const topic = els.contactTopic?.value || "General Feedback";
      const mpRef = (els.contactMpRef?.value || "").trim();
      const botcheck = els.contactForm.querySelector('input[name="botcheck"]')?.checked || false;

      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.textContent = "Sending...";
      }
      setStatus("Sending your message...", "");

      try {
        const resp = await fetch("https://api.web3forms.com/submit", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Accept: "application/json",
          },
          body: JSON.stringify({
            access_key: "80dfd8b9-3caa-40e5-b168-37a2d74e146f",
            subject: `MPCheckUK — ${topic}${mpRef ? ` (${mpRef.slice(0, 60)})` : ""}`,
            from_name: "MPCheckUK Website",
            topic,
            mp_reference: mpRef || "Not specified",
            email: emailVal || undefined,
            message: msgVal,
            botcheck,
          }),
        });
        const data = await resp.json().catch(() => ({}));
        if (!resp.ok || !data.success) {
          throw new Error(data.message || `HTTP ${resp.status}`);
        }
        els.contactForm.reset();
        setStatus("Thank you — your message has been sent.", "success");
      } catch (err) {
        setStatus(
          `Sorry, we could not send your message right now (${err.message}). Please email contact@mpcheck.uk directly.`,
          "error"
        );
      } finally {
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.textContent = "Send Message";
        }
      }
    });
  }

  function routeFromLocation() {
    const pathMatch = (window.location.pathname || "").match(/^\/mp\/(\d+)\/?$/);
    if (pathMatch) {
      openProfile(Number(pathMatch[1]), false);
      return;
    }
    const hash = window.location.hash || "";
    const legacyMpMatch = hash.match(/^#mp-(\d+)$/);
    if (legacyMpMatch) {
      const id = Number(legacyMpMatch[1]);
      history.replaceState(null, "", `/mp/${id}`);
      openProfile(id, false);
      return;
    }
    if (hash === "#compare") {
      showView("compare", false);
    } else if (hash === "#methodology") {
      showView("methodology", false);
    } else if (hash === "#contact" || hash === "#corrections") {
      showView("contact", false);
    } else {
      if (applyFiltersFromUrlParams(true)) {
        renderDirectory();
      }
      showView("directory", false);
      if (hash === "#about-methodology" || hash === "#faq" || hash === "#public-changelog") {
        document.getElementById(hash.slice(1))?.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    }
  }

  async function init() {
    initTheme();
    bindEvents();
    window.addEventListener("popstate", routeFromLocation);

    try {
      const [mpsResp, methResp] = await Promise.all([
        fetch("/data/mps.json", { cache: "no-store" }),
        fetch("/data/methodology.json", { cache: "no-store" }),
      ]);
      if (!mpsResp.ok) throw new Error(`mps.json HTTP ${mpsResp.status}`);
      state.dataset = await mpsResp.json();
      if (methResp.ok) {
        state.methodology = await methResp.json();
      }

      renderBanner();
      populatePartyFilter();
      initCompareSelectors();
      renderFeaturedLeaders();
      renderDirectory();

      routeFromLocation();
    } catch (err) {
      els.dataBannerText.textContent = `Unable to load official dataset (${err.message}).`;
      els.directoryEmpty.hidden = false;
      els.directoryEmpty.textContent = "Failed to load /data/mps.json. Ensure serve.py is running.";
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
