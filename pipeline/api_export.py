"""Deterministic Static Public JSON API (/api/v1/) & Slug Lookup Map builder (v2.6)."""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

SITE_URL = "https://mpcheck.uk"
MAJOR_PARTY_MIN_MPS = 4


def slugify(value: Any) -> str:
    """Normalise a name, constituency, or party into a URL-safe slug.

    Rules (matching public/templates.js):
      - lowercase
      - strip diacritics
      - remove apostrophes
      - collapse any other non-alphanumeric run to a single hyphen
      - trim leading/trailing hyphens
    """
    raw = unicodedata.normalize("NFKD", str(value or ""))
    no_diacritics = "".join(ch for ch in raw if not unicodedata.combining(ch)).lower()
    no_apostrophes = re.sub(r"['\u2018\u2019`]", "", no_diacritics)
    collapsed = re.sub(r"[^a-z0-9]+", "-", no_apostrophes)
    return collapsed.strip("-")


def validate_snapshot_metadata(meta: Any) -> tuple[str, str]:
    """Validate snapshot metadata and return (last_sync_iso, ipsa_period). Raises ValueError on missing/invalid."""
    if not isinstance(meta, dict):
        raise ValueError("Snapshot metadata object is missing.")
    raw_sync = meta.get("generated_at")
    if not isinstance(raw_sync, str) or not raw_sync.strip():
        raise ValueError("Snapshot metadata generated_at is missing.")
    sync_text = raw_sync.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", sync_text):
        try:
            datetime.strptime(sync_text, "%Y-%m-%d")
        except ValueError as exc:
            raise ValueError(f"Invalid snapshot generated_at date: {sync_text}") from exc
    elif re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})", sync_text, re.I):
        try:
            datetime.fromisoformat(sync_text.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError(f"Invalid snapshot generated_at timestamp: {sync_text}") from exc
    else:
        raise ValueError(f"Unparseable snapshot generated_at timestamp: {sync_text}")

    fy = meta.get("financial_years")
    if not isinstance(fy, list) or not fy:
        raise ValueError("Snapshot metadata financial_years is missing or empty.")
    first = str(fy[0] or "").strip()
    last = str(fy[-1] or "").strip()
    if not first or not last:
        raise ValueError("Snapshot metadata financial_years contains empty values.")
    if first == last:
        ipsa_period = first
    else:
        start_yr = first.split("-")[0]
        end_yr = last.split("-")[1] if "-" in last else last
        ipsa_period = f"{start_yr}–{end_yr}"

    return sync_text, ipsa_period


def get_major_parties(mp_records: list[dict[str, Any]], min_mps: int = MAJOR_PARTY_MIN_MPS) -> list[dict[str, Any]]:
    """Derive major parties deterministically from data (excluding Independents and Speaker)."""
    counts = Counter(
        str(m.get("party") or "").strip()
        for m in mp_records
        if str(m.get("party") or "").strip() not in ("", "Independent", "Speaker")
    )
    majors = [
        {"party": party, "slug": slugify(party), "mp_count": count}
        for party, count in counts.items()
        if count >= min_mps and slugify(party)
    ]
    majors.sort(key=lambda item: (-item["mp_count"], item["slug"]))
    return majors


def build_slug_lookup(mp_records: list[dict[str, Any]]) -> dict[str, Any]:
    """Build deterministic MP & constituency slug lookup maps with strict collision checks.

    - Non-sitting MPs (is_non_sitting) and vacant seats are excluded from redirect maps.
    - If 2+ sitting MPs share a name slug, EVERY colliding MP gets '{name_slug}-{constituency_slug}'
      and the bare '{name_slug}' is omitted (returns 404).
    - Constituency slugs must be unique; collisions or numeric-looking slugs fail the build.
    """
    active_mps = [
        m for m in sorted(mp_records, key=lambda x: int(x["member_id"]))
        if m.get("member_id") is not None and not (m.get("edge_cases") or {}).get("is_non_sitting")
    ]

    const_slugs: dict[str, int] = {}
    name_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for mp in active_mps:
        mid = int(mp["member_id"])
        c_slug = slugify(mp.get("constituency"))
        n_slug = slugify(mp.get("name"))
        if not c_slug or c_slug.isdigit():
            raise ValueError(f"Invalid or numeric constituency slug '{c_slug}' for Member ID {mid}")
        if not n_slug or n_slug.isdigit():
            raise ValueError(f"Invalid or numeric MP name slug '{n_slug}' for Member ID {mid}")
        if c_slug in const_slugs:
            raise ValueError(
                f"Constituency slug collision on '{c_slug}' between Member ID {const_slugs[c_slug]} and {mid}"
            )
        const_slugs[c_slug] = mid
        name_groups[n_slug].append(mp)

    mp_slugs: dict[str, int] = {}
    mp_canonical_slug_by_id: dict[int, str] = {}

    for base_name_slug, group in sorted(name_groups.items()):
        if len(group) == 1:
            mp = group[0]
            mid = int(mp["member_id"])
            if base_name_slug in mp_slugs:
                raise ValueError(f"MP slug collision on '{base_name_slug}' for Member ID {mid}")
            mp_slugs[base_name_slug] = mid
            mp_canonical_slug_by_id[mid] = base_name_slug
        else:
            for mp in group:
                mid = int(mp["member_id"])
                c_slug = slugify(mp.get("constituency"))
                disambiguated = f"{base_name_slug}-{c_slug}"
                if disambiguated.isdigit():
                    raise ValueError(f"Numeric disambiguated slug '{disambiguated}' for Member ID {mid}")
                if disambiguated in mp_slugs:
                    raise ValueError(
                        f"Disambiguated MP slug collision on '{disambiguated}' between Member ID {mp_slugs[disambiguated]} and {mid}"
                    )
                mp_slugs[disambiguated] = mid
                mp_canonical_slug_by_id[mid] = disambiguated

    # Non-sitting MPs still need deterministic slugs for the API payload
    for mp in mp_records:
        mid = int(mp["member_id"])
        if mid not in mp_canonical_slug_by_id:
            mp_canonical_slug_by_id[mid] = f"{slugify(mp.get('name'))}-{slugify(mp.get('constituency'))}"

    majors = get_major_parties(mp_records)
    party_slugs = {item["slug"]: item["party"] for item in majors}

    return {
        "mp_slugs": dict(sorted(mp_slugs.items())),
        "constituency_slugs": dict(sorted(const_slugs.items())),
        "party_slugs": dict(sorted(party_slugs.items())),
        "mp_canonical_slug_by_id": mp_canonical_slug_by_id,
    }


def _envelope(last_sync: str, ipsa_period: str, data: Any) -> dict[str, Any]:
    return {
        "meta": {
            "source": "MPCheckUK (mpcheck.uk)",
            "license": "Open Parliament Licence v3.0",
            "api_version": "v1",
            "last_sync": last_sync,
            "ipsa_period": ipsa_period,
        },
        "data": data,
    }


def _build_mp_detail(mp: dict[str, Any], mp_slug: str, site_url: str) -> dict[str, Any]:
    mid = int(mp["member_id"])
    exp = mp.get("expenses") or {}
    psum = exp.get("primary_year_summary") or {}
    comp = mp.get("comparison") or {}
    ints = mp.get("interests") or {}
    sal = mp.get("salary") or {}
    act = mp.get("activity_summary") or {}
    con = mp.get("contact") or {}
    edge = mp.get("edge_cases") or {}

    return {
        "member_id": mid,
        "name": mp.get("name"),
        "slug": mp_slug,
        "party": mp.get("party"),
        "party_slug": slugify(mp.get("party")),
        "constituency": mp.get("constituency"),
        "constituency_slug": slugify(mp.get("constituency")),
        "gss_code": mp.get("gssCode"),
        "electorate": mp.get("electorate"),
        "area_km2": mp.get("areaKm2"),
        "elector_density_km2": mp.get("electorDensityKm2"),
        "distance_from_westminster_miles": mp.get("distance_from_westminster_miles"),
        "membership_start_date": mp.get("membership_start_date"),
        "earliest_commons_start_date": mp.get("earliest_commons_start_date"),
        "is_minister": bool(mp.get("is_minister")),
        "is_chair_or_deputy": bool(mp.get("is_chair_or_deputy")),
        "edge_cases": {
            "is_non_sitting": bool(edge.get("is_non_sitting")),
            "is_speaker_or_deputy": bool(edge.get("is_speaker_or_deputy")),
            "is_part_year": bool(edge.get("is_part_year")),
            "is_first_year": bool(edge.get("is_first_year")),
            "is_2024_intake": bool(edge.get("is_2024_intake")),
            "in_office_primary_fy": edge.get("in_office_primary_fy", True),
            "days_in_primary_fy": edge.get("days_in_primary_fy"),
            "exclusion_reason": edge.get("exclusion_reason"),
        },
        "salary": {
            "base_salary_gbp": sal.get("base_salary_gbp"),
            "additional_salary_gbp": sal.get("additional_salary_gbp"),
            "additional_salary_reason": sal.get("additional_salary_reason"),
            "total_parliamentary_salary_gbp": sal.get("total_parliamentary_salary_gbp"),
            "salary_year": sal.get("salary_year"),
        },
        "expenses": {
            "primary_year": exp.get("primary_year"),
            "primary_year_summary": {
                "financial_year": psum.get("financial_year"),
                "in_office": psum.get("in_office", True),
                "discretionary_gbp": psum.get("discretionary_gbp"),
                "staffing_gbp": psum.get("staffing_gbp"),
                "demand_led_gbp": psum.get("demand_led_gbp"),
                "setup_spend_gbp": psum.get("setup_spend_gbp"),
                "claim_count": psum.get("claim_count"),
            },
            "multi_year": [
                {
                    "financial_year": y.get("financial_year"),
                    "in_office": y.get("in_office", True),
                    "is_complete_year": y.get("is_complete_year", True),
                    "discretionary_gbp": y.get("discretionary_gbp"),
                    "staffing_gbp": y.get("staffing_gbp"),
                    "demand_led_gbp": y.get("demand_led_gbp"),
                    "setup_spend_gbp": y.get("setup_spend_gbp"),
                    "claim_count": y.get("claim_count"),
                }
                for y in (exp.get("multi_year") or [])
            ],
        },
        "comparison": {
            "comparison_category": comp.get("comparison_category"),
            "percentile_rank": comp.get("percentile_rank"),
            "assigned_band_label": comp.get("assigned_band_label"),
            "comparison_stability": comp.get("comparison_stability"),
            "peer_group_stats": comp.get("peer_group_stats"),
        },
        "interests": {
            "total_declared_gbp": ints.get("total_declared_gbp"),
            "entry_count_counted": ints.get("entry_count_counted"),
            "items": [
                {
                    "interest_id": it.get("interest_id"),
                    "category": it.get("category"),
                    "summary": it.get("summary"),
                    "amount_gbp": it.get("amount_gbp"),
                    "registration_date": it.get("registration_date"),
                    "beneficiary": it.get("beneficiary"),
                }
                for it in (ints.get("items") or [])
                if isinstance(it, dict) and not it.get("is_parent_container")
            ],
        },
        "activity_summary": {
            "division_window_start": act.get("division_window_start"),
            "divisions_participated": act.get("divisions_participated"),
            "eligible_divisions": act.get("eligible_divisions"),
            "written_questions_total": act.get("written_questions_total"),
            "active_committee_count": act.get("active_committee_count"),
        },
        "contact": {
            "parliamentary_email": con.get("parliamentary_email"),
            "constituency_phone": con.get("constituency_phone"),
            "constituency_address": con.get("constituency_address"),
            "website": con.get("website"),
            "social_links": con.get("social_links") or [],
        },
        "profile_url": f"{site_url}/mp/{mid}",
        "rss_feed_url": f"{site_url}/mp/{mid}/feed.xml",
        "og_image_url": f"{site_url}/mp/{mid}/og.png",
    }


def write_v1_api_and_slugs(
    mps_doc: dict[str, Any],
    public_dir: Path,
    slug_map_out_path: Path | None = None,
    site_url: str = SITE_URL,
) -> dict[str, Any]:
    """Export public/api/v1/mps.json, 650 public/api/v1/mp/{id}.json files, and src/slug_map.json."""
    meta = mps_doc.get("metadata")
    last_sync, ipsa_period = validate_snapshot_metadata(meta)

    mps = sorted(mps_doc.get("mps") or [], key=lambda m: int(m["member_id"]))
    if not mps:
        raise ValueError("Cannot export v1 API from empty mps list.")

    slug_info = build_slug_lookup(mps)
    canonical_by_id = slug_info["mp_canonical_slug_by_id"]

    api_root = public_dir / "api" / "v1"
    mp_api_dir = api_root / "mp"
    mp_api_dir.mkdir(parents=True, exist_ok=True)

    index_items: list[dict[str, Any]] = []
    for mp in mps:
        mid = int(mp["member_id"])
        mp_slug = canonical_by_id[mid]
        exp = mp.get("expenses") or {}
        psum = exp.get("primary_year_summary") or {}
        comp = mp.get("comparison") or {}
        ints = mp.get("interests") or {}
        act = mp.get("activity_summary") or {}
        edge = mp.get("edge_cases") or {}
        in_office = psum.get("in_office", True)
        band_val = (
            "Unstable (withheld)"
            if comp.get("comparison_stability") == "Unstable"
            else (comp.get("assigned_band_label") or comp.get("primary_band_candidate"))
        )

        index_items.append(
            {
                "member_id": mid,
                "name": mp.get("name"),
                "slug": mp_slug,
                "party": mp.get("party"),
                "party_slug": slugify(mp.get("party")),
                "constituency": mp.get("constituency"),
                "constituency_slug": slugify(mp.get("constituency")),
                "gss_code": mp.get("gssCode"),
                "electorate": mp.get("electorate"),
                "area_km2": mp.get("areaKm2"),
                "elector_density_km2": mp.get("electorDensityKm2"),
                "distance_from_westminster_miles": mp.get("distance_from_westminster_miles"),
                "distance_band": band_val,
                "comparison_category": comp.get("comparison_category"),
                "comparison_stability": comp.get("comparison_stability"),
                "percentile_rank": comp.get("percentile_rank"),
                "discretionary_gbp": psum.get("discretionary_gbp") if in_office else None,
                "staffing_gbp": psum.get("staffing_gbp") if in_office else None,
                "demand_led_gbp": psum.get("demand_led_gbp") if in_office else None,
                "declared_interests_gbp": ints.get("total_declared_gbp"),
                "counted_interests": ints.get("entry_count_counted"),
                "divisions_participated": act.get("divisions_participated"),
                "eligible_divisions": act.get("eligible_divisions"),
                "written_questions_total": act.get("written_questions_total"),
                "active_committee_count": act.get("active_committee_count"),
                "is_non_sitting": bool(edge.get("is_non_sitting")),
                "profile_url": f"{site_url}/mp/{mid}",
            }
        )

        detail_payload = _envelope(last_sync, ipsa_period, _build_mp_detail(mp, mp_slug, site_url))
        (mp_api_dir / f"{mid}.json").write_text(
            json.dumps(detail_payload, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )

    index_payload = _envelope(last_sync, ipsa_period, {"count": len(index_items), "mps": index_items})
    (api_root / "mps.json").write_text(
        json.dumps(index_payload, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    if slug_map_out_path is not None:
        slug_map_out_path.parent.mkdir(parents=True, exist_ok=True)
        worker_slug_doc = {
            "mp_slugs": slug_info["mp_slugs"],
            "constituency_slugs": slug_info["constituency_slugs"],
            "party_slugs": slug_info["party_slugs"],
        }
        slug_map_out_path.write_text(
            json.dumps(worker_slug_doc, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )

    return {
        "api_files_written": len(mps) + 1,
        "mp_slugs": len(slug_info["mp_slugs"]),
        "constituency_slugs": len(slug_info["constituency_slugs"]),
        "party_slugs": len(slug_info["party_slugs"]),
        "last_sync": last_sync,
        "ipsa_period": ipsa_period,
    }
