"""IPSA budget-line classification, multi-year aggregation, and totalSpend reconciliation."""

from __future__ import annotations

from collections import defaultdict
from typing import Any


def classify_ipsa_budget_bucket(
    ipsa_category: str,
    cost_type: str,
    cfg: dict[str, Any],
) -> str:
    """Classify an IPSA claim into 'discretionary', 'staffing', or 'demand_led'.

    Staffing and demand-led costs (security, disability assistance, staff absence,
    dependant travel, winding-up) are kept visible for context but NEVER included
    in peer comparisons.
    """
    cat_l = (ipsa_category or "").strip().lower()
    ct_l = (cost_type or "").strip().lower()
    lines = cfg["ipsa_budget_lines"]

    staffing_cats = {c.lower() for c in lines["staffing_categories"]}
    staffing_cts = {c.lower() for c in lines["staffing_cost_types"]}
    demand_cats = {c.lower() for c in lines["demand_led_categories"]}
    demand_kws = tuple(k.lower() for k in lines["demand_led_cost_type_keywords"])
    discretionary_cats = {c.lower() for c in lines["discretionary_categories"]}

    if cat_l in staffing_cats or any(sct in ct_l for sct in staffing_cts):
        return "staffing"

    if cat_l in demand_cats or any(kw in ct_l for kw in demand_kws):
        return "demand_led"

    if cat_l in discretionary_cats:
        return "discretionary"

    return "demand_led"


def aggregate_mp_expenses(
    member_ids: list[int],
    mps_meta_by_id: dict[int, dict[str, Any]],
    ipsa_data: dict[str, Any],
    cfg: dict[str, Any],
    retrieved_at: str,
) -> tuple[dict[int, dict[str, Any]], dict[str, Any]]:
    """Aggregate multi-year expenses per Member ID and reconcile against IPSA totalSpend."""
    claims_by_year: dict[str, list[dict[str, Any]]] = ipsa_data.get("claims_by_year") or {}
    total_spend_by_year: dict[str, dict[int, dict[str, Any]]] = ipsa_data.get("total_spend_by_year") or {}
    years_cfg = cfg["financial_years"]["multi_year_codes"]
    primary_year = cfg["financial_years"]["primary_comparison_year"]
    licence_name = cfg["licences"]["ipsa"]["name"]

    # Index claims strictly by member_id -> financial_year
    member_claims: dict[int, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    unmatched_claims_count = 0
    current_set = set(member_ids)

    for ylabel, rows in claims_by_year.items():
        for row in rows:
            mid = row["member_id"]
            if mid not in current_set:
                unmatched_claims_count += 1
                continue
            bucket = classify_ipsa_budget_bucket(row.get("ipsa_category", ""), row.get("cost_type", ""), cfg)
            enriched = dict(row)
            enriched["budget_bucket"] = bucket
            enriched["source_name"] = "IPSA Individual Business Costs"
            enriched["retrieved_at"] = retrieved_at
            enriched["licence"] = licence_name
            member_claims[mid][ylabel].append(enriched)

    per_mp_expenses: dict[int, dict[str, Any]] = {}
    reconciliation_reports: dict[str, Any] = {}

    for y_info in years_cfg:
        ylabel = y_info["label"]
        ts_map = total_spend_by_year.get(ylabel, {})
        all_rows = claims_by_year.get(ylabel, [])

        # Global reconciliation across ALL MPs present in totalSpend (not just current 650)
        csv_sums_by_mid: dict[int, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        for r in all_rows:
            mid = r["member_id"]
            amt = float(r.get("amount_paid") or 0.0)
            cat = r.get("ipsa_category", "")
            if cat == "Office Costs":
                csv_sums_by_mid[mid]["office"] += amt
            elif cat == "Accommodation":
                csv_sums_by_mid[mid]["accommodation"] += amt
            elif cat in ("MP Travel", "Staff Travel", "Dependant Travel"):
                csv_sums_by_mid[mid]["travel"] += amt
            elif cat == "Staffing":
                csv_sums_by_mid[mid]["staffing"] += amt
            else:
                csv_sums_by_mid[mid]["other"] += amt

        if ts_map:
            ts_office_total = round(sum(v["office_spend_gbp"] for v in ts_map.values()), 2)
            ts_accom_total = round(sum(v["accommodation_spend_gbp"] for v in ts_map.values()), 2)
            ts_travel_total = round(sum(v["travel_subsistence_spend_gbp"] for v in ts_map.values()), 2)
            ts_staff_total = round(sum(v["staffing_spend_gbp"] for v in ts_map.values()), 2)
            ts_other_total = round(
                sum(v["winding_up_spend_gbp"] + v["other_costs_uncapped_gbp"] for v in ts_map.values()), 2
            )
            csv_office_total = round(sum(csv_sums_by_mid[m]["office"] for m in ts_map), 2)
            csv_accom_total = round(sum(csv_sums_by_mid[m]["accommodation"] for m in ts_map), 2)
            csv_travel_total = round(sum(csv_sums_by_mid[m]["travel"] for m in ts_map), 2)
            csv_staff_total = round(sum(csv_sums_by_mid[m]["staffing"] for m in ts_map), 2)

            reconciliation_reports[ylabel] = {
                "financial_year": ylabel,
                "total_spend_mp_count": len(ts_map),
                "individual_claims_row_count": len(all_rows),
                "office_spend_total_spend_gbp": ts_office_total,
                "office_spend_csv_sum_gbp": csv_office_total,
                "office_diff_gbp": round(csv_office_total - ts_office_total, 2),
                "accommodation_spend_total_spend_gbp": ts_accom_total,
                "accommodation_spend_csv_sum_gbp": csv_accom_total,
                "accommodation_diff_gbp": round(csv_accom_total - ts_accom_total, 2),
                "travel_total_spend_gbp": ts_travel_total,
                "travel_csv_sum_gbp": csv_travel_total,
                "travel_diff_gbp": round(csv_travel_total - ts_travel_total, 2),
                "staffing_total_spend_gbp": ts_staff_total,
                "staffing_csv_sum_gbp": csv_staff_total,
                "staffing_diff_gbp": round(csv_staff_total - ts_staff_total, 2),
                "demand_led_winding_up_and_other_gbp": ts_other_total,
            }

    yoy_pct_thresh = float(cfg["edge_cases"]["one_off_yoy_change_pct_threshold"])
    yoy_gbp_thresh = float(cfg["edge_cases"]["one_off_yoy_change_gbp_threshold"])

    for mid in member_ids:
        meta = mps_meta_by_id[mid]
        yearly_breakdown: dict[str, dict[str, Any]] = {}

        for y_info in years_cfg:
            ylabel = y_info["label"]
            yrows = member_claims[mid].get(ylabel, [])
            ts_row = total_spend_by_year.get(ylabel, {}).get(mid)

            budget_lines: dict[str, float] = defaultdict(float)
            discretionary_gbp = 0.0
            non_office_discretionary_gbp = 0.0
            staffing_gbp = 0.0
            demand_led_gbp = 0.0
            setup_spend_gbp = 0.0
            claimed_gt_paid_count = 0

            for r in yrows:
                paid = float(r.get("amount_paid") or 0.0)
                claimed = float(r.get("amount_claimed") or 0.0)
                if claimed > paid + 0.01:
                    claimed_gt_paid_count += 1
                if any(k in (r.get("cost_type") or "").lower() for k in ("equipment - purchase", "maintenance, redecorations")):
                    setup_spend_gbp += paid
                cat = r.get("ipsa_category") or "Other"
                budget_lines[cat] = round(budget_lines[cat] + paid, 2)
                b = r["budget_bucket"]
                if b == "discretionary":
                    discretionary_gbp += paid
                    if cat != "Office Costs":
                        non_office_discretionary_gbp += paid
                elif b == "staffing":
                    staffing_gbp += paid
                else:
                    demand_led_gbp += paid

            # Add IPSA totalSpend demand-led lines (Winding-up + Other costs uncapped) if reported
            if ts_row:
                wu = float(ts_row.get("winding_up_spend_gbp") or 0.0)
                oc = float(ts_row.get("other_costs_uncapped_gbp") or 0.0)
                if wu > 0:
                    budget_lines["Winding-up (Demand-Led)"] = round(wu, 2)
                    demand_led_gbp += wu
                if oc > 0:
                    budget_lines["Other Costs Uncapped (Demand-Led)"] = round(oc, 2)
                    demand_led_gbp += oc

            yearly_breakdown[ylabel] = {
                "financial_year": ylabel,
                "is_complete_year": y_info["is_complete"],
                "claim_count": len(yrows),
                "discretionary_gbp": round(discretionary_gbp, 2),
                "non_office_discretionary_gbp": round(non_office_discretionary_gbp, 2),
                "staffing_gbp": round(staffing_gbp, 2),
                "demand_led_gbp": round(demand_led_gbp, 2),
                "setup_spend_gbp": round(setup_spend_gbp, 2),
                "total_recorded_gbp": round(discretionary_gbp + staffing_gbp + demand_led_gbp, 2),
                "claimed_exceeded_paid_count": claimed_gt_paid_count,
                "budget_lines_gbp": dict(sorted(budget_lines.items())),
                "total_spend_official": ts_row,
            }

        # Year-over-year trend between last two complete years (2024-25 -> 2025-26)
        prev_yr = yearly_breakdown.get("2024-25", {})
        curr_yr = yearly_breakdown.get(primary_year, {})
        prev_disc = float(prev_yr.get("discretionary_gbp") or 0.0)
        curr_disc = float(curr_yr.get("discretionary_gbp") or 0.0)
        earliest_start_str = str(meta.get("earliest_commons_start_date") or meta.get("membership_start_date") or "")[:10]
        is_2024_or_later_intake = bool(earliest_start_str and earliest_start_str >= "2024-07-04")
        is_full_year_baseline = bool(prev_yr.get("claim_count", 0) > 0 and not is_2024_or_later_intake)
        yoy_change_gbp = round(curr_disc - prev_disc, 2) if prev_yr.get("claim_count", 0) > 0 else None
        yoy_change_pct = (
            round(((curr_disc - prev_disc) / prev_disc) * 100.0, 1)
            if (yoy_change_gbp is not None and prev_disc > 0)
            else None
        )

        # Deterministic one-off driver flags (strictly templated from data fields)
        one_off_drivers: list[str] = []
        if meta.get("constituency_changed_2024"):
            one_off_drivers.append("2024 constituency boundary or seat change recorded in Parliament Biography")
        if curr_yr.get("budget_lines_gbp", {}).get("Winding-up (Demand-Led)", 0.0) > 0:
            one_off_drivers.append("Winding-up expenditure recorded in IPSA release")
        if (
            is_full_year_baseline
            and yoy_change_gbp is not None
            and yoy_change_pct is not None
            and abs(yoy_change_pct) >= yoy_pct_thresh
            and abs(yoy_change_gbp) >= yoy_gbp_thresh
        ):
            one_off_drivers.append(
                f"Year-over-year discretionary shift of £{yoy_change_gbp:+,.2f} ({yoy_change_pct:+.1f}%) between 2024-25 and {primary_year}"
            )
        # Check equipment/setup spike in primary year
        setup_spend = float(curr_yr.get("setup_spend_gbp") or 0.0)
        if setup_spend >= 3000.0:
            one_off_drivers.append(f"Office equipment purchase / refurbishment claims totalling £{setup_spend:,.2f} in {primary_year}")

        primary_claims = member_claims[mid].get(primary_year, [])
        all_member_claims = [
            c for ylabel in ("2026-27", "2025-26", "2024-25", "2023-24") for c in member_claims[mid].get(ylabel, [])
        ]

        per_mp_expenses[mid] = {
            "primary_year": primary_year,
            "primary_year_summary": curr_yr,
            "multi_year": [yearly_breakdown[y["label"]] for y in years_cfg],
            "yoy_trend_2024_25_to_2025_26": {
                "change_gbp": yoy_change_gbp,
                "change_pct": yoy_change_pct,
                "is_full_year_baseline": is_full_year_baseline,
            },
            "one_off_drivers": one_off_drivers,
            "primary_year_claims": primary_claims,
            "all_claims": all_member_claims,
        }

    reconciliation_summary = {
        "unmatched_former_mp_claims_count": unmatched_claims_count,
        "by_year": reconciliation_reports,
    }
    return per_mp_expenses, reconciliation_summary
