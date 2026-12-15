"""Main pipeline orchestrator for MP Spending in Context (MPCheckUK).

Loads committed thresholds from config.json, fetches official UK Parliament,
Financial Interests, IPSA multi-year, Commons Votes, and coordinate datasets,
archives raw timestamped snapshots, joins strictly on Parliament Member ID,
performs robust peer-band + sensitivity analysis, validates reconciliation and
pilot samples, and writes mp_tracker.db, public/data/mps.json, and
public/data/methodology.json.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from pipeline.config import (
    CONFIG_PATH,
    DEFAULT_DB_PATH,
    DEFAULT_JSON_PATH,
    DEFAULT_METHODOLOGY_PATH,
    DEFAULT_SNAPSHOTS_DIR,
    load_config,
)
from pipeline.api_export import write_v1_api_and_slugs
from pipeline.emissions import estimate_mp_emissions
from pipeline.expenses import aggregate_mp_expenses
from pipeline.interests_analysis import analyze_member_interests
from pipeline.og_cards import check_static_file_budget, generate_og_pngs
from pipeline.peer_analysis import run_peer_comparison
from pipeline.prerender import get_directory_urls, prerender_static_pages
from pipeline.rss import write_all_mp_rss_feeds, write_global_and_party_rss_feeds
from pipeline.seo import write_seo_files, write_seo_index
from pipeline.sources import (
    SnapshotRecorder,
    check_standards_source,
    fetch_commons_votes,
    fetch_constituency_context,
    fetch_constituency_coordinates,
    fetch_financial_interests,
    fetch_ipsa_multi_year,
    fetch_parliament_members,
    parse_member_contacts,
)
from pipeline.storage import save_methodology_json, save_mps_json, save_sqlite
from pipeline.validation import (
    compute_confounder_distributions,
    validate_live_ingestion_baseline,
    validate_pilot_sample,
)

logger = logging.getLogger("mp_spending_in_context")


def run_pipeline(
    offline: bool = False,
    limit: int | None = None,
    save_snapshots: bool = True,
    config_path: Path = CONFIG_PATH,
    db_path: Path = DEFAULT_DB_PATH,
    json_path: Path = DEFAULT_JSON_PATH,
    methodology_path: Path = DEFAULT_METHODOLOGY_PATH,
    snapshots_dir: Path = DEFAULT_SNAPSHOTS_DIR,
) -> dict[str, Any]:
    """Execute the full neutral, Member-ID-joined pipeline."""
    cfg = load_config(config_path)
    retrieved_at = datetime.now(timezone.utc).isoformat()
    ref_date = date.fromisoformat(retrieved_at[:10])
    snapshot = SnapshotRecorder(
        snapshots_dir=snapshots_dir,
        enabled=save_snapshots and not offline,
        run_timestamp=retrieved_at,
    )

    members, members_fallback = fetch_parliament_members(cfg, snapshot, limit=limit, offline=offline)
    member_ids = [int(m["member_id"]) for m in members]
    mps_meta_by_id = {int(m["member_id"]): m for m in members}

    coords_map, coords_fallback = fetch_constituency_coordinates(members, cfg, snapshot, offline=offline)
    const_ctx_by_id, _const_ctx_fallback = fetch_constituency_context(members, cfg, snapshot, offline=offline)
    ipsa_data = fetch_ipsa_multi_year(cfg, snapshot, offline=offline)
    raw_interests, interests_fallback = fetch_financial_interests(
        cfg, snapshot, member_ids=member_ids if limit else None, offline=offline
    )
    votes_by_member, division_summaries = fetch_commons_votes(cfg, snapshot, offline=offline)
    standards_status = check_standards_source(cfg, offline=offline)

    # Aggregate multi-year IPSA expenses strictly on member_id & reconcile against totalSpend
    expenses_by_id, reconciliation = aggregate_mp_expenses(
        member_ids=member_ids,
        mps_meta_by_id=mps_meta_by_id,
        ipsa_data=ipsa_data,
        cfg=cfg,
        retrieved_at=retrieved_at,
    )

    # Analyze Financial Interests separately strictly on member_id
    interests_by_id = analyze_member_interests(
        member_ids=member_ids,
        mps_meta_by_id=mps_meta_by_id,
        raw_interests=raw_interests,
        cfg=cfg,
        retrieved_at=retrieved_at,
    )

    default_salary = float(cfg["salary"]["standard_mp_base_salary_gbp"])
    salaries_by_member = ipsa_data.get("salaries_by_member") or {}
    salary_meta = ipsa_data.get("salary_source_meta") or {}

    mp_records: list[dict[str, Any]] = []
    for m in members:
        mid = int(m["member_id"])
        coord = coords_map.get(m["constituency"])
        const_ctx = const_ctx_by_id.get(mid) or {}
        sal_row = salaries_by_member.get(mid)
        if sal_row:
            salary_obj = {
                "base_salary_gbp": sal_row["base_salary_gbp"],
                "additional_salary_gbp": sal_row["additional_salary_gbp"],
                "additional_salary_reason": sal_row["additional_salary_reason"],
                "total_parliamentary_salary_gbp": round(
                    sal_row["base_salary_gbp"] + sal_row["additional_salary_gbp"], 2
                ),
                "salary_year": sal_row["salary_year"],
                "is_standard_default": False,
                "source_name": "IPSA Individual Financial Data",
                "source_url": sal_row["source_url"],
                "retrieved_at": retrieved_at,
                "licence": cfg["licences"]["ipsa"]["name"],
            }
        else:
            salary_obj = {
                "base_salary_gbp": default_salary,
                "additional_salary_gbp": 0.0,
                "additional_salary_reason": None,
                "total_parliamentary_salary_gbp": default_salary,
                "salary_year": "2026-27 (Standard Rate)",
                "is_standard_default": True,
                "source_name": "IPSA Standard MP Pay Rate",
                "source_url": cfg["sources"]["ipsa_pay_and_pensions"],
                "retrieved_at": retrieved_at,
                "licence": cfg["licences"]["ipsa"]["name"],
            }

        mp_exp = expenses_by_id[mid]
        mp_int = interests_by_id[mid]
        mp_votes = votes_by_member.get(mid, [])

        record: dict[str, Any] = {
            "member_id": mid,
            "name": m["name"],
            "party": m["party"],
            "party_abbreviation": m.get("party_abbreviation", ""),
            "constituency": m["constituency"],
            "constituency_id": m.get("constituency_id"),
            "gssCode": const_ctx.get("gssCode"),
            "electorate": const_ctx.get("electorate"),
            "areaKm2": const_ctx.get("areaKm2"),
            "electorDensityKm2": const_ctx.get("electorDensityKm2"),
            "postcode": (coord or {}).get("postcode"),
            "coordinates": (
                {"latitude": coord["latitude"], "longitude": coord["longitude"]}
                if coord and coord.get("latitude") is not None
                else None
            ),
            "thumbnail_url": m.get("thumbnail_url"),
            "membership_start_date": m.get("membership_start_date"),
            "earliest_commons_start_date": m.get("earliest_commons_start_date"),
            "is_minister": bool(m.get("is_minister")),
            "government_posts": m.get("government_posts") or [],
            "opposition_posts": m.get("opposition_posts") or [],
            "is_chair_or_deputy": bool(m.get("is_chair_or_deputy")),
            "committee_memberships": m.get("committee_memberships") or [],
            "representations": m.get("representations") or [],
            "constituency_changed_2024": bool(m.get("constituency_changed_2024")),
            "contact": m.get("contact") or parse_member_contacts(None),
            "salary": salary_obj,
            "expenses": mp_exp,
            "interests": mp_int,
            "votes": mp_votes,
            "source_links": {
                "parliament_profile": m["profile_url"],
                "financial_interests": f"https://members.parliament.uk/member/{mid}/registeredinterests",
                "ipsa_publications": cfg["sources"]["ipsa_publications"],
                "open_parliament_licence": cfg["licences"]["parliament"]["url"],
            },
        }
        record["emissions"] = estimate_mp_emissions(
            mp=record,
            primary_claims=mp_exp["primary_year_claims"],
            interests=mp_int["items"],
        )
        mp_records.append(record)

    # Run peer-group comparisons, sensitivity test, and templated summaries
    mp_records, peer_summary = run_peer_comparison(mp_records, cfg, ref_date=ref_date)

    # Sort neutrally by MP name (alphabetical)
    mp_records.sort(key=lambda m: (m["name"], m["member_id"]))

    # Confounder checks & pilot sample validation BEFORE exporting public JSON
    confounders = compute_confounder_distributions(mp_records)
    pilot_validation = validate_pilot_sample(mp_records, cfg)

    if not offline and limit is None:
        prev_meta = None
        if Path(json_path).exists():
            try:
                prev_meta = json.loads(Path(json_path).read_text(encoding="utf-8")).get("metadata")
            except (OSError, ValueError):
                prev_meta = None
        validate_live_ingestion_baseline(
            mp_records=mp_records,
            fallback_flags={
                "parliament_members": members_fallback,
                "financial_interests": interests_fallback,
                "ipsa_expenses": bool(ipsa_data.get("used_fallback")),
                "constituency_coordinates": coords_fallback,
            },
            previous_metadata=prev_meta,
        )

    manifest_path = snapshot.write_manifest()

    mode = "offline" if offline else (
        "mixed" if (members_fallback or ipsa_data["used_fallback"] or interests_fallback or coords_fallback) else "live"
    )
    data_sources = {
        "parliament_members": {
            "source_name": "UK Parliament Members API",
            "url": cfg["sources"]["members_api_search"],
            "licence": cfg["licences"]["parliament"]["name"],
            "retrieved_at": retrieved_at,
            "used_fallback": members_fallback,
        },
        "financial_interests": {
            "source_name": "UK Parliament Register of Members' Financial Interests API",
            "url": cfg["sources"]["interests_api"],
            "licence": cfg["licences"]["parliament"]["name"],
            "retrieved_at": retrieved_at,
            "used_fallback": interests_fallback,
        },
        "ipsa_expenses": {
            "source_name": "IPSA Annual & Bulk Releases",
            "url": cfg["sources"]["ipsa_publications"],
            "licence": cfg["licences"]["ipsa"]["name"],
            "retrieved_at": retrieved_at,
            "years": ipsa_data.get("year_sources") or [],
            "used_fallback": ipsa_data["used_fallback"],
        },
        "ipsa_salaries": salary_meta,
        "commons_votes": {
            "source_name": "UK Parliament Commons Votes API",
            "url": cfg["sources"]["commons_votes_api"],
            "licence": cfg["licences"]["parliament"]["name"],
            "retrieved_at": retrieved_at,
            "divisions_loaded": len(division_summaries),
            "divisions": division_summaries,
        },
        "standards_records": standards_status,
    }

    saved_db = save_sqlite(mp_records, peer_summary, mode=mode, retrieved_at=retrieved_at, db_path=db_path)
    saved_json = save_mps_json(mp_records, peer_summary, cfg=cfg, data_sources=data_sources, retrieved_at=retrieved_at, json_path=json_path)
    saved_meth = save_methodology_json(
        cfg=cfg,
        peer_summary=peer_summary,
        reconciliation=reconciliation,
        confounders=confounders,
        pilot_validation=pilot_validation,
        standards_status=standards_status,
        snapshot_manifest_path=str(manifest_path) if manifest_path else None,
        retrieved_at=retrieved_at,
        methodology_path=methodology_path,
    )
    # SEO files are only written for the real public/ build (not temp test outputs)
    if Path(json_path) == Path(DEFAULT_JSON_PATH):
        pub_dir = Path(DEFAULT_JSON_PATH).parent.parent
        mps_doc_for_export = json.loads(Path(saved_json).read_text(encoding="utf-8"))
        write_v1_api_and_slugs(
            mps_doc_for_export,
            public_dir=pub_dir,
            slug_map_out_path=Path(__file__).resolve().parent / "src" / "slug_map.json",
        )
        write_seo_files(
            [m["member_id"] for m in mp_records],
            pub_dir,
            lastmod=retrieved_at,
            extra_urls=get_directory_urls(mps_doc_for_export),
        )
        write_seo_index(mp_records, pub_dir)
        write_all_mp_rss_feeds(mp_records, pub_dir, generated_at=retrieved_at)
        write_global_and_party_rss_feeds(mps_doc_for_export, pub_dir)
        generate_og_pngs(mps_doc_for_export, public_dir=pub_dir)
        prerender_static_pages(public_dir=pub_dir, mps_json_path=saved_json, methodology_json_path=saved_meth)
        check_static_file_budget(pub_dir)

    return {
        "mode": mode,
        "mp_count": len(mp_records),
        "comparable_mps": peer_summary["comparable_mp_count"],
        "excluded_mps": peer_summary["excluded_mp_count"],
        "sensitivity_unstable": peer_summary["sensitivity_unstable_count"],
        "comparison_states": confounders["comparison_state_counts"],
        "reconciliation_years": list((reconciliation.get("by_year") or {}).keys()),
        "pilot_validated": pilot_validation["pilot_sample_count"],
        "db_path": str(saved_db),
        "json_path": str(saved_json),
        "methodology_path": str(saved_meth),
        "snapshot_manifest": str(manifest_path) if manifest_path else None,
    }


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    parser = argparse.ArgumentParser(description="Run MP Spending in Context (MPCheckUK) pipeline.")
    parser.add_argument("--offline", action="store_true", help="Run using offline fallback sample data.")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of MPs (pilot/dev).")
    parser.add_argument("--no-snapshots", action="store_true", help="Skip writing raw snapshot files.")
    args = parser.parse_args(argv)

    summary = run_pipeline(offline=args.offline, limit=args.limit, save_snapshots=not args.no_snapshots)
    print("Pipeline completed & validated:")
    for k, v in summary.items():
        print(f"  {k}: {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
