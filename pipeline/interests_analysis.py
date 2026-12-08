"""Separate Register of Members' Financial Interests analysis (never merged into expense scores)."""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import date
from typing import Any

from .sources import normalize_date_iso, parse_gbp_amount

_GBP_TEXT_RE = re.compile(r"(?:£|GBP\s*)([0-9][0-9,]*(?:\.[0-9]{1,2})?)", re.IGNORECASE)
_BAND_RE = re.compile(r"(£[0-9,]+\s*(?:-|to)\s*£[0-9,]+|band\s*[a-z0-9]+)", re.IGNORECASE)


def _parse_iso_date(val: str) -> date | None:
    if not val or len(val) < 10:
        return None
    try:
        return date.fromisoformat(val[:10])
    except ValueError:
        return None


def _extract_field_map(fields: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if not isinstance(fields, list):
        return out
    for f in fields:
        name = str(f.get("name") or "").strip()
        if name and f.get("value") not in (None, ""):
            out[name] = f.get("value")
    return out


def _determine_beneficiary(cat_name: str, summary: str, fmap: dict[str, Any]) -> str:
    cat_l = cat_name.lower()
    if fmap.get("IsPaymentDonated") is True:
        dtype = str(fmap.get("DonateeType") or "").lower()
        ddet = str(fmap.get("DonateeDetails") or "").lower()
        if "party" in dtype or "party" in ddet or "constituency" in ddet:
            return "Party"
        return "Third Party / Charity"
    if "support linked to an mp" in cat_l or "linked to an mp" in cat_l:
        if any(k in summary.lower() for k in ("constituency party", "local party", "association")):
            return "Party"
        return "Office"
    if any(k in summary.lower() for k in ("constituency office", "office support", "research support", "intern")):
        return "Office"
    return "MP"


def _extract_amount_or_band(summary: str, fmap: dict[str, Any]) -> tuple[float | None, str | None]:
    for key in ("Value", "Amount", "PaymentAmount", "RegularPaymentAmount", "Remuneration"):
        if key in fmap:
            amt = parse_gbp_amount(fmap[key])
            if amt > 0:
                return amt, None

    band_match = _BAND_RE.search(summary)
    if band_match:
        return None, band_match.group(1)

    matches = _GBP_TEXT_RE.findall(summary)
    if matches:
        vals = []
        for m in matches:
            try:
                vals.append(float(m.replace(",", "")))
            except ValueError:
                continue
        if vals:
            return round(max(vals), 2), None

    return None, None


def analyze_member_interests(
    member_ids: list[int],
    mps_meta_by_id: dict[int, dict[str, Any]],
    raw_interests: list[dict[str, Any]],
    cfg: dict[str, Any],
    retrieved_at: str,
) -> dict[int, dict[str, Any]]:
    """Process registered financial interests separately per Member ID without double-counting."""
    late_days_limit = int(cfg["interests_rules"]["late_registration_days"])
    overlap_rules = cfg["interests_rules"]["committee_sector_overlaps"]
    licence = cfg["licences"]["parliament"]["name"]

    # Group raw interests strictly by member_id
    by_member: dict[int, list[dict[str, Any]]] = defaultdict(list)
    parent_ids_with_children: set[int] = set()

    for raw in raw_interests:
        member_obj = raw.get("member") or {}
        mid = member_obj.get("id") or raw.get("memberId") or raw.get("member_id")
        if mid is None:
            continue
        mid_int = int(mid)
        pid = raw.get("parentInterestId") or raw.get("parent_interest_id")
        if pid is not None:
            parent_ids_with_children.add(int(pid))
        by_member[mid_int].append(raw)

    results: dict[int, dict[str, Any]] = {}

    for mid in member_ids:
        meta = mps_meta_by_id[mid]
        items_raw = by_member.get(mid, [])
        processed_items: list[dict[str, Any]] = []
        totals_by_category: dict[str, float] = defaultdict(float)
        counts_by_category: dict[str, int] = defaultdict(int)
        total_declared_gbp = 0.0
        late_count = 0
        rectified_count = 0

        for raw in items_raw:
            iid = raw.get("id") or raw.get("interest_id")
            parent_id = raw.get("parentInterestId") or raw.get("parent_interest_id")
            is_parent_container = iid is not None and int(iid) in parent_ids_with_children

            cat_obj = raw.get("category") or {}
            cat_name = str(
                cat_obj.get("name")
                or raw.get("category_name")
                or raw.get("categoryName")
                or "Registered Interest"
            )
            raw_summary = (raw.get("summary") or "").strip()
            fmap = _extract_field_map(raw.get("fields"))

            detail_bits = [
                str(fmap[k]).strip()
                for k in ("PayerName", "DonorName", "JobTitle", "PaymentDescription", "VisitDestination", "Purpose", "PropertyDescription")
                if k in fmap and str(fmap[k]).strip().lower() not in raw_summary.lower()
            ]
            summary = f"{raw_summary} ({' · '.join(detail_bits[:3])})" if (raw_summary and detail_bits) else (raw_summary or " · ".join(detail_bits[:3]) or cat_name)

            reg_date_str = normalize_date_iso(raw.get("registrationDate") or raw.get("registered_date"))
            pub_date_str = normalize_date_iso(raw.get("publishedDate") or raw.get("published"))
            event_date_str = normalize_date_iso(
                str(fmap.get("ReceivedDate") or fmap.get("StartDate") or fmap.get("VisitStartDate") or "")
            )

            reg_dt = _parse_iso_date(reg_date_str)
            evt_dt = _parse_iso_date(event_date_str)
            days_to_register = (reg_dt - evt_dt).days if (reg_dt and evt_dt and reg_dt >= evt_dt) else None
            is_late = days_to_register is not None and days_to_register > late_days_limit

            rectified = bool(raw.get("rectified", False))
            rectified_details = raw.get("rectifiedDetails")

            amount_gbp, amount_band = _extract_amount_or_band(summary, fmap)
            if amount_gbp is None and raw.get("value_gbp"):
                amt = float(raw["value_gbp"])
                amount_gbp = amt if amt > 0 else None

            beneficiary = _determine_beneficiary(cat_name, summary, fmap)
            source_url = (
                f"https://members.parliament.uk/member/{mid}/registeredinterests"
            )

            # Zero double-counting: skip adding parent container amount if child payment entries exist
            counted_in_total = not is_parent_container
            if counted_in_total:
                counts_by_category[cat_name] += 1
                if amount_gbp is not None:
                    totals_by_category[cat_name] = round(totals_by_category[cat_name] + amount_gbp, 2)
                    total_declared_gbp = round(total_declared_gbp + amount_gbp, 2)
            if is_late:
                late_count += 1
            if rectified:
                rectified_count += 1

            processed_items.append(
                {
                    "interest_id": iid,
                    "parent_interest_id": parent_id,
                    "is_parent_container": is_parent_container,
                    "counted_in_totals": counted_in_total,
                    "category": cat_name,
                    "summary": summary,
                    "amount_gbp": amount_gbp,
                    "amount_band": amount_band,
                    "beneficiary": beneficiary,
                    "registration_date": reg_date_str or None,
                    "published_date": pub_date_str or None,
                    "event_or_received_date": event_date_str or None,
                    "days_to_register": days_to_register,
                    "late_registration_flag": is_late,
                    "rectified": rectified,
                    "rectified_details": rectified_details,
                    "source_name": "UK Parliament Register of Members' Financial Interests",
                    "source_url": source_url,
                    "retrieved_at": retrieved_at,
                    "licence": licence,
                }
            )

        # Documented context notes ONLY when an official Select Committee role overlaps a declared interest
        committees = meta.get("committee_memberships") or []
        committee_overlaps: list[dict[str, Any]] = []
        seen_overlap_keys: set[tuple[str, Any]] = set()

        for comm in committees:
            comm_name = str(comm.get("name") or "")
            comm_l = comm_name.lower()
            for rule in overlap_rules:
                if not any(ckw in comm_l for ckw in rule["committee_keywords"]):
                    continue
                for item in processed_items:
                    if item["is_parent_container"]:
                        continue
                    item_l = f"{item['category']} {item['summary']}".lower()
                    matched_kws = [ikw for ikw in rule["interest_keywords"] if re.search(rf"\b{re.escape(ikw)}\b", item_l)]
                    if not matched_kws:
                        continue
                    key = (comm_name, item["interest_id"])
                    if key in seen_overlap_keys:
                        continue
                    seen_overlap_keys.add(key)
                    committee_overlaps.append(
                        {
                            "domain": rule["domain"],
                            "committee_name": comm_name,
                            "committee_is_current": comm.get("is_current", False),
                            "committee_source_url": comm.get("source_url") or meta["profile_url"],
                            "interest_id": item["interest_id"],
                            "interest_category": item["category"],
                            "interest_summary": item["summary"],
                            "interest_source_url": item["source_url"],
                            "context_note": (
                                f"Documented overlap in {rule['domain']}: Member record lists {comm_name} "
                                f"alongside registered interest #{item['interest_id']} ({item['category']}). "
                                "Displayed for factual context only; not a finding of conflict."
                            ),
                        }
                    )

        results[mid] = {
            "register_period": f"Active Parliament Register Snapshot ({retrieved_at[:10]})",
            "entry_count_counted": sum(counts_by_category.values()),
            "raw_entry_count": len(processed_items),
            "total_declared_gbp": round(total_declared_gbp, 2),
            "late_registration_count": late_count,
            "rectified_count": rectified_count,
            "totals_by_category_gbp": dict(sorted(totals_by_category.items())),
            "counts_by_category": dict(sorted(counts_by_category.items())),
            "committee_overlap_notes": committee_overlaps,
            "items": processed_items,
        }

    return results
