"""Persistence writers for mp_tracker.db, public/data/mps.json, and public/data/methodology.json."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from .config import DEFAULT_DB_PATH, DEFAULT_JSON_PATH, DEFAULT_METHODOLOGY_PATH

_SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS expenses;
DROP TABLE IF EXISTS interests;
DROP TABLE IF EXISTS votes;
DROP TABLE IF EXISTS peer_band_stats;
DROP TABLE IF EXISTS mps;
DROP TABLE IF EXISTS pipeline_runs;

CREATE TABLE mps (
    member_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    party TEXT NOT NULL,
    party_abbreviation TEXT,
    constituency TEXT NOT NULL,
    constituency_id INTEGER,
    postcode TEXT,
    latitude REAL,
    longitude REAL,
    distance_from_westminster_miles REAL,
    is_minister INTEGER NOT NULL DEFAULT 0,
    is_first_year INTEGER NOT NULL DEFAULT 0,
    is_part_year INTEGER NOT NULL DEFAULT 0,
    constituency_changed_2024 INTEGER NOT NULL DEFAULT 0,
    base_salary_gbp REAL NOT NULL,
    additional_salary_gbp REAL NOT NULL,
    additional_salary_reason TEXT,
    salary_year TEXT,
    primary_year TEXT NOT NULL,
    discretionary_gbp REAL NOT NULL,
    non_office_discretionary_gbp REAL NOT NULL,
    staffing_gbp REAL NOT NULL,
    demand_led_gbp REAL NOT NULL,
    comparison_category TEXT NOT NULL,
    assigned_band_label TEXT,
    comparison_stability TEXT NOT NULL,
    percentile_rank REAL,
    outside_interests_gbp REAL NOT NULL,
    outside_interests_count INTEGER NOT NULL,
    estimated_kg_co2e REAL NOT NULL,
    templated_summary TEXT NOT NULL,
    data_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE expenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id INTEGER NOT NULL,
    financial_year TEXT NOT NULL,
    date TEXT,
    ipsa_category TEXT NOT NULL,
    cost_type TEXT,
    budget_bucket TEXT NOT NULL,
    short_description TEXT,
    details TEXT,
    amount_claimed REAL NOT NULL,
    amount_paid REAL NOT NULL,
    source_name TEXT NOT NULL,
    source_url TEXT NOT NULL,
    retrieved_at TEXT NOT NULL,
    FOREIGN KEY (member_id) REFERENCES mps(member_id) ON DELETE CASCADE
);

CREATE TABLE interests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id INTEGER NOT NULL,
    interest_id INTEGER,
    parent_interest_id INTEGER,
    counted_in_totals INTEGER NOT NULL,
    category TEXT NOT NULL,
    summary TEXT NOT NULL,
    amount_gbp REAL,
    amount_band TEXT,
    beneficiary TEXT NOT NULL,
    registration_date TEXT,
    late_registration_flag INTEGER NOT NULL,
    rectified INTEGER NOT NULL,
    source_url TEXT NOT NULL,
    retrieved_at TEXT NOT NULL,
    FOREIGN KEY (member_id) REFERENCES mps(member_id) ON DELETE CASCADE
);

CREATE TABLE votes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id INTEGER NOT NULL,
    division_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    date TEXT,
    vote TEXT NOT NULL,
    source_url TEXT NOT NULL,
    FOREIGN KEY (member_id) REFERENCES mps(member_id) ON DELETE CASCADE
);

CREATE TABLE peer_band_stats (
    band_label TEXT PRIMARY KEY,
    peer_count INTEGER NOT NULL,
    min_gbp REAL NOT NULL,
    q25_gbp REAL NOT NULL,
    median_gbp REAL NOT NULL,
    q75_gbp REAL NOT NULL,
    iqr_gbp REAL NOT NULL,
    p90_gbp REAL NOT NULL,
    max_gbp REAL NOT NULL
);

CREATE TABLE pipeline_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_at TEXT NOT NULL,
    mode TEXT NOT NULL,
    mp_count INTEGER NOT NULL,
    expense_count INTEGER NOT NULL,
    interest_count INTEGER NOT NULL
);

CREATE INDEX idx_mps_comp_cat ON mps(comparison_category);
CREATE INDEX idx_mps_band ON mps(assigned_band_label);
CREATE INDEX idx_expenses_member_year ON expenses(member_id, financial_year);
CREATE INDEX idx_interests_member ON interests(member_id);
"""


def save_sqlite(
    mp_records: list[dict[str, Any]],
    peer_summary: dict[str, Any],
    mode: str,
    retrieved_at: str,
    db_path: Path = DEFAULT_DB_PATH,
) -> Path:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    try:
        conn.executescript(_SCHEMA_SQL)
        with conn:
            for band, stats in (peer_summary.get("primary_band_stats") or {}).items():
                if not stats:
                    continue
                conn.execute(
                    """
                    INSERT INTO peer_band_stats (
                        band_label, peer_count, min_gbp, q25_gbp, median_gbp, q75_gbp, iqr_gbp, p90_gbp, max_gbp
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        band,
                        stats["peer_count"],
                        stats["min_gbp"],
                        stats["q25_gbp"],
                        stats["median_gbp"],
                        stats["q75_gbp"],
                        stats["iqr_gbp"],
                        stats["p90_gbp"],
                        stats["max_gbp"],
                    ),
                )

            expense_total = 0
            interest_total = 0
            for mp in mp_records:
                coords = mp.get("coordinates") or {}
                edge = mp["edge_cases"]
                sal = mp["salary"]
                exp_yr = mp["expenses"]["primary_year_summary"]
                comp = mp["comparison"]
                ints = mp["interests"]
                emis = mp["emissions"]

                conn.execute(
                    """
                    INSERT INTO mps (
                        member_id, name, party, party_abbreviation, constituency, constituency_id,
                        postcode, latitude, longitude, distance_from_westminster_miles,
                        is_minister, is_first_year, is_part_year, constituency_changed_2024,
                        base_salary_gbp, additional_salary_gbp, additional_salary_reason, salary_year,
                        primary_year, discretionary_gbp, non_office_discretionary_gbp, staffing_gbp, demand_led_gbp,
                        comparison_category, assigned_band_label, comparison_stability, percentile_rank,
                        outside_interests_gbp, outside_interests_count, estimated_kg_co2e,
                        templated_summary, data_json, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        mp["member_id"],
                        mp["name"],
                        mp["party"],
                        mp.get("party_abbreviation", ""),
                        mp["constituency"],
                        mp.get("constituency_id"),
                        mp.get("postcode"),
                        coords.get("latitude"),
                        coords.get("longitude"),
                        mp.get("distance_from_westminster_miles"),
                        1 if mp.get("is_minister") else 0,
                        1 if edge["is_first_year"] else 0,
                        1 if edge["is_part_year"] else 0,
                        1 if mp.get("constituency_changed_2024") else 0,
                        sal["base_salary_gbp"],
                        sal["additional_salary_gbp"],
                        sal.get("additional_salary_reason"),
                        sal.get("salary_year"),
                        mp["expenses"]["primary_year"],
                        exp_yr["discretionary_gbp"],
                        exp_yr["non_office_discretionary_gbp"],
                        exp_yr["staffing_gbp"],
                        exp_yr["demand_led_gbp"],
                        comp["comparison_category"],
                        comp["assigned_band_label"],
                        comp["comparison_stability"],
                        comp["percentile_rank"],
                        ints["total_declared_gbp"],
                        ints["entry_count_counted"],
                        emis["total_kg_co2e"],
                        mp["templated_summary"],
                        json.dumps(mp, ensure_ascii=False),
                        retrieved_at,
                    ),
                )

                for c in mp["expenses"]["all_claims"]:
                    expense_total += 1
                    conn.execute(
                        """
                        INSERT INTO expenses (
                            member_id, financial_year, date, ipsa_category, cost_type, budget_bucket,
                            short_description, details, amount_claimed, amount_paid,
                            source_name, source_url, retrieved_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            mp["member_id"],
                            c["financial_year"],
                            c.get("date"),
                            c.get("ipsa_category", ""),
                            c.get("cost_type", ""),
                            c.get("budget_bucket", ""),
                            c.get("short_description", ""),
                            c.get("details", ""),
                            c.get("amount_claimed", 0.0),
                            c.get("amount_paid", 0.0),
                            c.get("source_name", "IPSA"),
                            c.get("source_url", ""),
                            c.get("retrieved_at", retrieved_at),
                        ),
                    )

                for it in ints["items"]:
                    interest_total += 1
                    conn.execute(
                        """
                        INSERT INTO interests (
                            member_id, interest_id, parent_interest_id, counted_in_totals,
                            category, summary, amount_gbp, amount_band, beneficiary,
                            registration_date, late_registration_flag, rectified, source_url, retrieved_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            mp["member_id"],
                            it.get("interest_id"),
                            it.get("parent_interest_id"),
                            1 if it.get("counted_in_totals") else 0,
                            it["category"],
                            it["summary"],
                            it.get("amount_gbp"),
                            it.get("amount_band"),
                            it["beneficiary"],
                            it.get("registration_date"),
                            1 if it.get("late_registration_flag") else 0,
                            1 if it.get("rectified") else 0,
                            it["source_url"],
                            it["retrieved_at"],
                        ),
                    )

                for v in mp.get("votes", []):
                    conn.execute(
                        """
                        INSERT INTO votes (member_id, division_id, title, date, vote, source_url)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            mp["member_id"],
                            v["division_id"],
                            v["title"],
                            v.get("date"),
                            v["vote"],
                            v["source_url"],
                        ),
                    )

            conn.execute(
                """
                INSERT INTO pipeline_runs (run_at, mode, mp_count, expense_count, interest_count)
                VALUES (?, ?, ?, ?, ?)
                """,
                (retrieved_at, mode, len(mp_records), expense_total, interest_total),
            )
    finally:
        conn.close()
    return db_path


def save_mps_json(
    mp_records: list[dict[str, Any]],
    peer_summary: dict[str, Any],
    cfg: dict[str, Any],
    data_sources: dict[str, Any],
    retrieved_at: str,
    json_path: Path = DEFAULT_JSON_PATH,
) -> Path:
    """Write lightweight mps.json index and lazy-loaded per-MP claims/{member_id}.json files."""
    json_path.parent.mkdir(parents=True, exist_ok=True)
    claims_dir = json_path.parent / "claims"
    claims_dir.mkdir(parents=True, exist_ok=True)

    # Remove stale claim files from previous runs if any
    expected_claim_files = {f"{mp['member_id']}.json" for mp in mp_records}
    for existing in claims_dir.glob("*.json"):
        if existing.name not in expected_claim_files:
            try:
                existing.unlink()
            except OSError:
                pass

    total_claims = sum(len(m["expenses"]["all_claims"]) for m in mp_records)
    total_interests = sum(m["interests"]["entry_count_counted"] for m in mp_records)

    lightweight_mps: list[dict[str, Any]] = []
    for mp in mp_records:
        mid = mp["member_id"]
        exp = mp["expenses"]
        all_claims = exp.get("all_claims") or []

        # Write per-MP lazy-loaded claims file
        claim_file_path = claims_dir / f"{mid}.json"
        claim_payload = {
            "member_id": mid,
            "name": mp["name"],
            "primary_year": exp["primary_year"],
            "claim_count": len(all_claims),
            "claims": all_claims,
        }
        with claim_file_path.open("w", encoding="utf-8") as cfh:
            json.dump(claim_payload, cfh, separators=(",", ":"), ensure_ascii=False)

        # Build lightweight MP index entry (omitting raw line-by-line claims)
        slim_exp = {
            "primary_year": exp["primary_year"],
            "primary_year_summary": exp["primary_year_summary"],
            "multi_year": exp["multi_year"],
            "yoy_trend_2024_25_to_2025_26": exp["yoy_trend_2024_25_to_2025_26"],
            "one_off_drivers": exp["one_off_drivers"],
            "total_claim_count": len(all_claims),
            "claims_file": f"data/claims/{mid}.json",
        }
        slim_mp = dict(mp)
        slim_mp["expenses"] = slim_exp
        lightweight_mps.append(slim_mp)

    payload = {
        "metadata": {
            "project_name": cfg["project_name"],
            "brand_slug": cfg["brand_slug"],
            "schema_version": cfg["schema_version"],
            "generated_at": retrieved_at,
            "primary_comparison_year": cfg["financial_years"]["primary_comparison_year"],
            "financial_years": [y["label"] for y in cfg["financial_years"]["multi_year_codes"]],
            "comparison_states": cfg["peer_comparison_rules"]["states"],
            "distance_bands": [r["label"] for r in cfg["distance_bands"]["primary"]],
            "ipsa_budget_lines": cfg["ipsa_budget_lines"],
            "licences": cfg["licences"],
            "mp_count": len(lightweight_mps),
            "claim_count": total_claims,
            "interest_count": total_interests,
            "claims_lazy_loaded": True,
            "data_sources": data_sources,
        },
        "peer_benchmarks": peer_summary,
        "mps": lightweight_mps,
    }

    with json_path.open("w", encoding="utf-8") as fh:
        if len(lightweight_mps) > 50:
            json.dump(payload, fh, separators=(",", ":"), ensure_ascii=False)
        else:
            json.dump(payload, fh, indent=2, ensure_ascii=False)
    return json_path


def save_methodology_json(
    cfg: dict[str, Any],
    peer_summary: dict[str, Any],
    reconciliation: dict[str, Any],
    confounders: dict[str, Any],
    pilot_validation: dict[str, Any],
    standards_status: dict[str, Any],
    snapshot_manifest_path: str | None,
    retrieved_at: str,
    methodology_path: Path = DEFAULT_METHODOLOGY_PATH,
) -> Path:
    methodology_path.parent.mkdir(parents=True, exist_ok=True)
    doc = {
        "project_name": cfg["project_name"],
        "brand_slug": cfg["brand_slug"],
        "schema_version": cfg["schema_version"],
        "generated_at": retrieved_at,
        "licences": cfg["licences"],
        "featured_officeholders_policy": (cfg.get("featured_officeholders") or {}).get("selection_policy"),
        "featured_officeholders": (cfg.get("featured_officeholders") or {}).get("members", []),
        "committed_config": cfg,
        "peer_summary": peer_summary,
        "reconciliation_against_ipsa_total_spend": reconciliation,
        "confounder_distributions": confounders,
        "pilot_sample_validation": pilot_validation,
        "standards_commissioner_source": standards_status,
        "snapshot_manifest": snapshot_manifest_path,
    }
    methodology_path.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    return methodology_path
