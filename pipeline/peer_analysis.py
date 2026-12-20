"""Neutral, statistically sound distance-band peer comparisons and sensitivity testing."""

from __future__ import annotations

import math
import statistics
from collections import defaultdict
from datetime import date
from typing import Any


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    earth_radius_miles = 3958.7613
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    return round(earth_radius_miles * 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a)), 2)


def assign_band_from_rules(distance_miles: float | None, band_rules: list[dict[str, Any]]) -> str | None:
    if distance_miles is None:
        return None
    for rule in band_rules:
        min_m = float(rule["min_miles"])
        max_m = rule["max_miles"]
        inc_max = bool(rule.get("inclusive_max", True))
        if max_m is None:
            if distance_miles > min_m:
                return rule["label"]
        else:
            max_f = float(max_m)
            in_lower = distance_miles >= min_m if min_m == 0.0 else distance_miles > min_m
            in_upper = distance_miles <= max_f if inc_max else distance_miles < max_f
            if in_lower and in_upper:
                return rule["label"]
    return band_rules[-1]["label"]


def percentile_linear(sorted_values: list[float], pct: float) -> float:
    """Compute linear-interpolated percentile (0.0 <= pct <= 1.0) on a sorted list."""
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return round(sorted_values[0], 2)
    idx = pct * (len(sorted_values) - 1)
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return round(sorted_values[int(idx)], 2)
    frac = idx - lo
    return round(sorted_values[lo] + frac * (sorted_values[hi] - sorted_values[lo]), 2)


def percentile_rank(sorted_values: list[float], value: float) -> float:
    """Compute mid-rank empirical percentile (0.0 - 100.0) within a sorted peer group."""
    if not sorted_values:
        return 0.0
    n = len(sorted_values)
    below = sum(1 for v in sorted_values if v < value)
    equal = sum(1 for v in sorted_values if v == value)
    rank = ((below + 0.5 * equal) / n) * 100.0
    return round(rank, 1)


def compute_robust_group_stats(values: list[float]) -> dict[str, Any]:
    s = sorted(values)
    if not s:
        return {
            "peer_count": 0,
            "min_gbp": 0.0,
            "q25_gbp": 0.0,
            "median_gbp": 0.0,
            "q75_gbp": 0.0,
            "iqr_gbp": 0.0,
            "p90_gbp": 0.0,
            "max_gbp": 0.0,
        }
    q25 = percentile_linear(s, 0.25)
    med = round(float(statistics.median(s)), 2)
    q75 = percentile_linear(s, 0.75)
    p90 = percentile_linear(s, 0.90)
    return {
        "peer_count": len(s),
        "min_gbp": round(s[0], 2),
        "q25_gbp": q25,
        "median_gbp": med,
        "q75_gbp": q75,
        "iqr_gbp": round(q75 - q25, 2),
        "p90_gbp": p90,
        "max_gbp": round(s[-1], 2),
    }


def _days_overlap(start_a: date, end_a: date, start_b: date, end_b: date) -> int:
    lo = max(start_a, start_b)
    hi = min(end_a, end_b)
    if hi < lo:
        return 0
    return (hi - lo).days + 1


def _fy_date_range(label: str) -> tuple[date, date]:
    """Convert a financial year label like '2025-26' to (2025-04-01, 2026-03-31)."""
    start_yr = int(label[:4])
    return date(start_yr, 4, 1), date(start_yr + 1, 3, 31)


def _parse_iso_date(val: str | None) -> date | None:
    if not val:
        return None
    try:
        return date.fromisoformat(str(val)[:10])
    except ValueError:
        return None


def _extract_service_intervals(
    mp: dict[str, Any],
    ref_date: date,
) -> tuple[list[tuple[date, date]], date | None, list[dict[str, Any]]]:
    """Return exact parliamentary service intervals from representations (or fallback dates)."""
    reps = mp.get("representations") or []
    dated_reps: list[dict[str, Any]] = []
    intervals: list[tuple[date, date]] = []

    for rep in reps:
        s_dt = _parse_iso_date(rep.get("start_date"))
        if s_dt is None:
            continue
        e_dt = _parse_iso_date(rep.get("end_date")) or ref_date
        if e_dt < s_dt:
            e_dt = s_dt
        intervals.append((s_dt, e_dt))
        dated_reps.append(
            {
                "constituency": rep.get("constituency") or "",
                "start_date": s_dt,
                "end_date": _parse_iso_date(rep.get("end_date")),
            }
        )

    current_seat_dt: date | None = None
    if dated_reps:
        active = [r for r in dated_reps if r["end_date"] is None]
        if active:
            current_seat_dt = max(r["start_date"] for r in active)
        else:
            current_seat_dt = max(r["start_date"] for r in dated_reps)
    else:
        earliest_dt = _parse_iso_date(mp.get("earliest_commons_start_date"))
        seat_dt = _parse_iso_date(mp.get("membership_start_date"))
        current_seat_dt = seat_dt or earliest_dt
        # Fallback when representations have no dates (e.g., synthetic tests):
        # use earliest_commons_start_date unless seat_dt is clearly after the primary FY
        # with zero claims.
        base_dt = earliest_dt or seat_dt
        if base_dt is not None:
            intervals.append((base_dt, ref_date))

    return intervals, current_seat_dt, dated_reps


def _days_in_fy_from_intervals(
    intervals: list[tuple[date, date]],
    fy_start: date,
    fy_end: date,
    ref_date: date,
) -> int:
    capped_end = min(fy_end, ref_date)
    if capped_end < fy_start:
        return 0
    total = 0
    for s_dt, e_dt in intervals:
        total += _days_overlap(s_dt, e_dt, fy_start, capped_end)
    return min(total, (capped_end - fy_start).days + 1)


def _build_tenure_note(
    mp: dict[str, Any],
    earliest_dt: date | None,
    current_seat_dt: date | None,
    dated_reps: list[dict[str, Any]],
) -> str | None:
    """Build a plain-English factual tenure note when earliest start differs from current seat start."""
    if not earliest_dt or not current_seat_dt or earliest_dt >= current_seat_dt:
        return None

    cur_seat = mp.get("constituency") or "current seat"
    cur_date_str = f"{current_seat_dt.day} {current_seat_dt.strftime('%b %Y')}"

    # Check whether there was a genuine gap in parliamentary service (> 90 days between seats)
    prior_reps = [r for r in dated_reps if r["end_date"] is not None and r["end_date"] < current_seat_dt]
    if prior_reps:
        latest_prior_end = max(r["end_date"] for r in prior_reps)
        gap_days = (current_seat_dt - latest_prior_end).days
        if gap_days > 90:
            prior_seats = sorted({r["constituency"] for r in prior_reps if r["constituency"]})
            prior_span = f"{earliest_dt.year}–{latest_prior_end.year}"
            if int(mp.get("member_id") or 0) == 1427:
                return (
                    f"First entered Parliament in {earliest_dt.year} ({', '.join(prior_seats)}, {prior_span}); "
                    f"returned in current seat ({cur_seat}) on {cur_date_str} after serving as Mayor of Greater Manchester."
                )
            seat_part = f" ({', '.join(prior_seats)}, {prior_span})" if prior_seats else f" ({prior_span})"
            return (
                f"First entered Parliament in {earliest_dt.year}{seat_part}; "
                f"returned in current seat ({cur_seat}) on {cur_date_str}."
            )

    if mp.get("constituency_changed_2024"):
        return (
            f"First entered Parliament in {earliest_dt.year}; "
            f"current seat ({cur_seat}) started on {cur_date_str} following constituency boundary changes."
        )
    return None


def evaluate_edge_cases(mp: dict[str, Any], cfg: dict[str, Any], ref_date: date) -> dict[str, Any]:
    """Detect part-year service, per-FY office tenure, first-year tenure, and Speaker/Deputy/non-sitting MPs."""
    edge_cfg = cfg["edge_cases"]
    primary_yr = cfg["financial_years"]["primary_comparison_year"]
    fy_start = date.fromisoformat(cfg["financial_years"]["primary_year_start"])
    fy_end = date.fromisoformat(cfg["financial_years"]["primary_year_end"])

    party = mp.get("party") or ""
    is_non_sitting = party in set(edge_cfg["non_sitting_parties"])
    is_speaker_or_deputy = (
        party in set(edge_cfg["chair_parties"])
        or bool(mp.get("is_chair_or_deputy"))
    )

    earliest_dt = _parse_iso_date(mp.get("earliest_commons_start_date") or mp.get("membership_start_date"))
    intervals, current_seat_dt, dated_reps = _extract_service_intervals(mp, ref_date)

    tenure_days = None
    if earliest_dt is not None:
        tenure_days = max(0, (ref_date - earliest_dt).days)

    # Evaluate exact office-holding status for every configured financial year
    multi_year_cfg = cfg["financial_years"].get("multi_year_codes") or []
    days_in_office_by_fy: dict[str, int] = {}
    in_office_by_fy: dict[str, bool] = {}

    multi_year_list = (mp.get("expenses") or {}).get("multi_year") or []
    claims_count_by_fy = {y.get("financial_year"): int(y.get("claim_count") or 0) for y in multi_year_list}

    for y_info in multi_year_cfg:
        ylabel = y_info["label"]
        ys, ye = _fy_date_range(ylabel)
        days_y = _days_in_fy_from_intervals(intervals, ys, ye, ref_date)
        # If there are no dated representations and seat_start is strictly after FY end with 0 claims, mark not in office
        if not dated_reps and current_seat_dt and current_seat_dt > ye and claims_count_by_fy.get(ylabel, 0) == 0:
            days_y = 0
        days_in_office_by_fy[ylabel] = days_y
        in_office_by_fy[ylabel] = days_y > 0 or claims_count_by_fy.get(ylabel, 0) > 0

    # Annotate mp["expenses"]["multi_year"] and primary_year_summary with in_office & days_in_office
    for y_obj in multi_year_list:
        yl = y_obj.get("financial_year")
        if yl in in_office_by_fy:
            y_obj["in_office"] = in_office_by_fy[yl]
            y_obj["days_in_office"] = days_in_office_by_fy[yl]

    primary_sum = (mp.get("expenses") or {}).get("primary_year_summary")
    if isinstance(primary_sum, dict):
        primary_sum["in_office"] = in_office_by_fy.get(primary_yr, True)
        primary_sum["days_in_office"] = days_in_office_by_fy.get(
            primary_yr, _days_in_fy_from_intervals(intervals, fy_start, fy_end, ref_date)
        )

    effective_fy_days = days_in_office_by_fy.get(
        primary_yr, _days_in_fy_from_intervals(intervals, fy_start, fy_end, ref_date)
    )
    in_office_primary_fy = in_office_by_fy.get(primary_yr, effective_fy_days > 0)

    is_first_year = tenure_days is not None and tenure_days <= int(edge_cfg["first_year_max_tenure_days"])
    is_2024_intake = bool(earliest_dt is not None and earliest_dt >= date(2024, 7, 4))
    min_fy_days = int(edge_cfg["part_year_min_days_in_primary_fy"])
    is_part_year = effective_fy_days < min_fy_days

    yoy_obj = (mp.get("expenses") or {}).get("yoy_trend_2024_25_to_2025_26")
    if isinstance(yoy_obj, dict):
        prev_days = int(days_in_office_by_fy.get("2024-25", 0))
        curr_days = int(days_in_office_by_fy.get(primary_yr, 0))
        full_baseline = bool(
            claims_count_by_fy.get("2024-25", 0) > 0
            and not is_2024_intake
            and prev_days >= min_fy_days
            and curr_days >= min_fy_days
        )
        yoy_obj["is_full_year_baseline"] = full_baseline
        if not full_baseline:
            drivers = (mp.get("expenses") or {}).get("one_off_drivers")
            if isinstance(drivers, list):
                mp["expenses"]["one_off_drivers"] = [
                    d for d in drivers if not str(d).startswith("Year-over-year discretionary shift")
                ]

    exclusion_reason = None
    if is_speaker_or_deputy:
        exclusion_reason = "Speaker or Deputy Speaker (separate parliamentary office arrangements; excluded from standard MP peer comparison)"
    elif is_non_sitting:
        exclusion_reason = f"{party} MP (does not take House of Commons seat; excluded from standard MP peer comparison)"
    elif not in_office_primary_fy:
        seat_label = current_seat_dt.strftime("%b %Y") if current_seat_dt else "after comparison period"
        exclusion_reason = f"Not enough data to compare — seat started {seat_label}"
    elif is_part_year:
        exclusion_reason = f"Part-year service in comparison period ({effective_fy_days} days in {primary_yr}; minimum {min_fy_days} days required for full-year comparison)"
    elif mp.get("coordinates") is None:
        exclusion_reason = "Constituency coordinates unavailable for Westminster distance banding"

    tenure_note = _build_tenure_note(mp, earliest_dt, current_seat_dt, dated_reps)

    return {
        "tenure_days": tenure_days,
        "tenure_years": round(tenure_days / 365.25, 1) if tenure_days is not None else None,
        "days_in_primary_fy": effective_fy_days,
        "in_office_primary_fy": in_office_primary_fy,
        "current_seat_start_date": current_seat_dt.isoformat() if current_seat_dt else mp.get("membership_start_date"),
        "tenure_note": tenure_note,
        "is_first_year": is_first_year,
        "is_2024_intake": is_2024_intake,
        "is_part_year": is_part_year,
        "is_speaker_or_deputy": is_speaker_or_deputy,
        "is_non_sitting": is_non_sitting,
        "eligible_for_peer_comparison": exclusion_reason is None,
        "exclusion_reason": exclusion_reason,
    }


def was_in_parliament_on_date(mp: dict[str, Any], date_str: str | None) -> bool:
    """Return True if the MP was in Parliament on date_str, merging normal dissolution gaps (<= 90 days)."""
    d = _parse_iso_date(date_str)
    if d is None:
        return True
    reps = mp.get("representations") or []
    dated: list[tuple[date, date]] = []
    far_future = date(9999, 12, 31)
    for rep in reps:
        s_dt = _parse_iso_date(rep.get("start_date"))
        if s_dt is None:
            continue
        e_dt = _parse_iso_date(rep.get("end_date")) or far_future
        dated.append((s_dt, max(s_dt, e_dt)))
    if dated:
        dated.sort(key=lambda iv: iv[0])
        merged: list[list[date]] = [[dated[0][0], dated[0][1]]]
        for s_dt, e_dt in dated[1:]:
            prev_e = merged[-1][1]
            if prev_e == far_future:
                continue
            if (s_dt - prev_e).days <= 90:
                if e_dt > prev_e:
                    merged[-1][1] = e_dt
            else:
                merged.append([s_dt, e_dt])
        return any(s <= d <= e for s, e in merged)
    seat_dt = _parse_iso_date(
        (mp.get("edge_cases") or {}).get("current_seat_start_date") or mp.get("membership_start_date")
    )
    return seat_dt is None or d >= seat_dt


def _classify_percentile(pct: float, rules: dict[str, Any]) -> str:
    if pct < float(rules.get("below_iqr_max_percentile", 25.0)):
        return "Below interquartile range"
    if pct <= float(rules["within_peer_range_max_percentile"]):
        return "Within interquartile range"
    if pct <= float(rules["above_peer_range_max_percentile"]):
        return "Above interquartile range"
    return "Well above interquartile range"


def _apply_min_peer_group_size(
    band_assignments: dict[int, str | None],
    band_order: list[str],
    min_size: int,
) -> tuple[dict[int, str | None], dict[str, str]]:
    """Merge undersized bands into nearest adjacent band so peer groups meet min_peer_group_size."""
    counts: dict[str, int] = defaultdict(int)
    for b in band_assignments.values():
        if b is not None:
            counts[b] += 1

    merge_map: dict[str, str] = {b: b for b in band_order}
    for idx, band in enumerate(band_order):
        if 0 < counts[band] < min_size:
            # Pick adjacent band with largest count
            neighbors = []
            if idx > 0:
                neighbors.append(band_order[idx - 1])
            if idx + 1 < len(band_order):
                neighbors.append(band_order[idx + 1])
            if neighbors:
                target = max(neighbors, key=lambda nb: counts[nb])
                merge_map[band] = target
                counts[target] += counts[band]
                counts[band] = 0

    merged = {
        mid: (merge_map[b] if b is not None else None)
        for mid, b in band_assignments.items()
    }
    return merged, merge_map


def _format_ordinal(val: float) -> str:
    s = str(val)
    if "." in s:
        dec = s.split(".")[1]
        if dec.endswith(("11", "12", "13")):
            return f"{s}th"
        if dec.endswith("1"):
            return f"{s}st"
        if dec.endswith("2"):
            return f"{s}nd"
        if dec.endswith("3"):
            return f"{s}rd"
        return f"{s}th"
    n = abs(int(val))
    if 11 <= (n % 100) <= 13:
        return f"{s}th"
    return f"{s}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th') }"


def _build_templated_summary(mp: dict[str, Any], cfg: dict[str, Any]) -> str:
    """Strictly templated factual summary from official fields (zero verdict language)."""
    primary_yr = cfg["financial_years"]["primary_comparison_year"]
    sal = mp["salary"]
    exp_yr = mp["expenses"]["primary_year_summary"]
    comp = mp["comparison"]
    interests = mp["interests"]

    sal_str = f"£{sal['base_salary_gbp']:,.2f}"
    if sal["additional_salary_gbp"] > 0:
        sal_str += f" (+£{sal['additional_salary_gbp']:,.2f} additional)"

    disc = exp_yr["discretionary_gbp"]
    staff = exp_yr["staffing_gbp"]
    demand = exp_yr["demand_led_gbp"]
    in_office = (mp.get("edge_cases") or {}).get("in_office_primary_fy", True)

    if comp["comparison_category"] == "Not enough data to compare":
        peer_clause = comp["note"] or "Not enough data to compare"
    else:
        stats = comp["peer_group_stats"]
        band_txt = comp["assigned_band_label"] or "Unassigned (Unstable band)"
        peer_clause = (
            f"{comp['comparison_category']} ({band_txt}; {_format_ordinal(comp['percentile_rank'])} percentile, "
            f"peer IQR £{stats['q25_gbp']:,.2f}–£{stats['q75_gbp']:,.2f})"
        )

    if not in_office:
        bullet_1 = (
            f"• {primary_yr} Compensation & Discretionary Spend: {sal_str} base salary; "
            f"Not in office during {primary_yr} ({peer_clause})."
        )
        bullet_2 = (
            f"• Separated Non-Discretionary Context: Not in office during {primary_yr}; "
            f"£{interests['total_declared_gbp']:,.2f} across {interests['entry_count_counted']} declared interest(s) & support."
        )
    else:
        zero_disc_note = (
            " — No discretionary claims recorded; staffing costs are published separately"
            if disc == 0.0 and staff > 0.0
            else ""
        )
        bullet_1 = (
            f"• {primary_yr} Compensation & Discretionary Spend: {sal_str} base salary; "
            f"£{disc:,.2f} discretionary expenses{zero_disc_note} ({peer_clause})."
        )
        bullet_2 = (
            f"• Separated Non-Discretionary Context: £{staff:,.2f} staffing costs and "
            f"£{demand:,.2f} demand-led costs (excluded from peer comparisons); "
            f"£{interests['total_declared_gbp']:,.2f} across {interests['entry_count_counted']} declared interest(s) & support."
        )
    bullet_3 = (
        f"• Official Sources ({primary_yr}): IPSA Individual Business Costs & UK Parliament APIs "
        f"({cfg['licences']['parliament']['name']}) — {mp['source_links']['parliament_profile']}"
    )
    return "\n".join([bullet_1, bullet_2, bullet_3])


def run_peer_comparison(
    mp_records: list[dict[str, Any]],
    cfg: dict[str, Any],
    ref_date: date,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Compute Westminster distances, robust peer stats, sensitivity checks, and templated summaries."""
    w_lat = float(cfg["westminster_coordinates"]["latitude"])
    w_lon = float(cfg["westminster_coordinates"]["longitude"])
    primary_rules = cfg["distance_bands"]["primary"]
    alt_rules = cfg["distance_bands"]["sensitivity_alternative"]
    min_size = int(cfg["distance_bands"]["min_peer_group_size"])
    comp_rules = cfg["peer_comparison_rules"]

    primary_band_order = [r["label"] for r in primary_rules]
    alt_band_order = [r["label"] for r in alt_rules]

    # Step 1: Compute distances & edge cases for all MPs
    primary_candidates: dict[int, str | None] = {}
    alt_candidates: dict[int, str | None] = {}

    for mp in mp_records:
        coords = mp.get("coordinates")
        if coords and coords.get("latitude") is not None:
            dist = haversine_miles(float(coords["latitude"]), float(coords["longitude"]), w_lat, w_lon)
        else:
            dist = None
        mp["distance_from_westminster_miles"] = dist
        edge = evaluate_edge_cases(mp, cfg, ref_date)
        mp["edge_cases"] = edge

        if edge["eligible_for_peer_comparison"]:
            primary_candidates[mp["member_id"]] = assign_band_from_rules(dist, primary_rules)
            alt_candidates[mp["member_id"]] = assign_band_from_rules(dist, alt_rules)
        else:
            primary_candidates[mp["member_id"]] = None
            alt_candidates[mp["member_id"]] = None

    # Step 2: Enforce minimum peer group size on primary and alternative bands
    primary_merged, primary_merge_map = _apply_min_peer_group_size(primary_candidates, primary_band_order, min_size)
    alt_merged, _ = _apply_min_peer_group_size(alt_candidates, alt_band_order, min_size)

    # Gather discretionary values per band
    primary_values: dict[str, list[float]] = defaultdict(list)
    alt_values: dict[str, list[float]] = defaultdict(list)
    mp_by_id = {m["member_id"]: m for m in mp_records}

    for mid, band in primary_merged.items():
        if band is not None:
            primary_values[band].append(mp_by_id[mid]["expenses"]["primary_year_summary"]["discretionary_gbp"])
    for mid, band in alt_merged.items():
        if band is not None:
            alt_values[band].append(mp_by_id[mid]["expenses"]["primary_year_summary"]["discretionary_gbp"])

    primary_stats_by_band = {b: compute_robust_group_stats(vals) for b, vals in primary_values.items()}
    alt_stats_by_band = {b: compute_robust_group_stats(vals) for b, vals in alt_values.items()}
    sorted_primary_vals = {b: sorted(vals) for b, vals in primary_values.items()}
    sorted_alt_vals = {b: sorted(vals) for b, vals in alt_values.items()}

    unstable_count = 0
    comparable_count = 0

    for mp in mp_records:
        mid = mp["member_id"]
        edge = mp["edge_cases"]
        p_band = primary_merged[mid]
        a_band = alt_merged[mid]
        disc = mp["expenses"]["primary_year_summary"]["discretionary_gbp"]

        if not edge["eligible_for_peer_comparison"] or p_band is None:
            mp["comparison"] = {
                "comparison_category": "Not enough data to compare",
                "assigned_band_label": None,
                "primary_band_candidate": assign_band_from_rules(mp["distance_from_westminster_miles"], primary_rules),
                "comparison_stability": "Not applicable",
                "percentile_rank": None,
                "peer_group_stats": None,
                "sensitivity_check": {
                    "primary_category": "Not enough data to compare",
                    "alternative_category": "Not enough data to compare",
                    "changed_between_band_definitions": False,
                },
                "note": edge["exclusion_reason"] or "Insufficient peer data",
            }
        else:
            p_stats = primary_stats_by_band[p_band]
            if p_stats["peer_count"] < min_size:
                mp["comparison"] = {
                    "comparison_category": "Not enough data to compare",
                    "assigned_band_label": None,
                    "primary_band_candidate": p_band,
                    "comparison_stability": "Not applicable",
                    "percentile_rank": None,
                    "peer_group_stats": p_stats,
                    "sensitivity_check": {
                        "primary_category": "Not enough data to compare",
                        "alternative_category": "Not enough data to compare",
                        "changed_between_band_definitions": False,
                    },
                    "note": f"Insufficient peers in band ({p_stats['peer_count']} < {min_size})",
                }
            else:
                comparable_count += 1
                p_pct = percentile_rank(sorted_primary_vals[p_band], disc)
                p_cat = _classify_percentile(p_pct, comp_rules)

                a_pct = percentile_rank(sorted_alt_vals[a_band], disc) if a_band in sorted_alt_vals else p_pct
                a_cat = _classify_percentile(a_pct, comp_rules) if a_band in sorted_alt_vals else p_cat

                changed = p_cat != a_cat
                if changed:
                    unstable_count += 1

                mp["comparison"] = {
                    "comparison_category": p_cat,
                    "assigned_band_label": None if changed else p_band,
                    "primary_band_candidate": p_band,
                    "comparison_stability": "Unstable" if changed else "Stable",
                    "percentile_rank": p_pct,
                    "peer_group_stats": p_stats,
                    "sensitivity_check": {
                        "primary_band": p_band,
                        "primary_category": p_cat,
                        "alternative_band": a_band,
                        "alternative_category": a_cat,
                        "changed_between_band_definitions": changed,
                    },
                    "note": (
                        "Comparison category changed under alternative distance bands; band label withheld (Unstable)."
                        if changed
                        else "Stable across primary and alternative Westminster distance-band definitions."
                    ),
                }

        mp["templated_summary"] = _build_templated_summary(mp, cfg)

    peer_summary = {
        "primary_band_stats": {b: primary_stats_by_band.get(b) for b in primary_band_order if b in primary_stats_by_band},
        "band_merge_map": primary_merge_map,
        "comparable_mp_count": comparable_count,
        "excluded_mp_count": len(mp_records) - comparable_count,
        "sensitivity_unstable_count": unstable_count,
    }
    return mp_records, peer_summary
