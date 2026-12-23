"""Unit and validation tests for MP Spending in Context (MPCheckUK)."""

from __future__ import annotations

import difflib
import json
import re
import shutil
import sqlite3
import struct
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

from fetch_data import run_pipeline
from pipeline.api_export import build_slug_lookup, slugify, write_v1_api_and_slugs
from pipeline.config import load_config
from pipeline.emissions import estimate_mp_emissions
from pipeline.expenses import aggregate_mp_expenses, classify_ipsa_budget_bucket
from pipeline.interests_analysis import analyze_member_interests
from pipeline.og_cards import MAX_STATIC_FILES_CEILING, check_static_file_budget
from pipeline.peer_analysis import (
    compute_robust_group_stats,
    evaluate_edge_cases,
    percentile_rank,
    run_peer_comparison,
    was_in_parliament_on_date,
)
from pipeline.prerender import get_directory_urls, prerender_static_pages
from pipeline.rss import build_global_rss_xml, build_mp_rss_xml, escape_rss_text
from pipeline.sources import (
    normalize_constituency_name,
    normalize_contact_platform,
    normalize_contact_url,
    parse_member_contacts,
    resolve_mp_constituency_context,
)
from pipeline.validation import validate_pilot_sample


class MemberIdJoinAndBudgetLineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = load_config()

    def test_budget_line_separation_excludes_staffing_and_demand_led(self) -> None:
        self.assertEqual(classify_ipsa_budget_bucket("Office Costs", "Stationery & printing", self.cfg), "discretionary")
        self.assertEqual(classify_ipsa_budget_bucket("Accommodation", "Rent", self.cfg), "discretionary")
        self.assertEqual(classify_ipsa_budget_bucket("MP Travel", "Rail", self.cfg), "discretionary")

        self.assertEqual(classify_ipsa_budget_bucket("Staffing", "Payroll", self.cfg), "staffing")
        self.assertEqual(classify_ipsa_budget_bucket("Staff Travel", "Rail", self.cfg), "staffing")
        self.assertEqual(classify_ipsa_budget_bucket("Office Costs", "Pooled staffing services", self.cfg), "staffing")

        self.assertEqual(classify_ipsa_budget_bucket("Office Costs", "Security equipment", self.cfg), "demand_led")
        self.assertEqual(classify_ipsa_budget_bucket("Office Costs", "Disability assistance", self.cfg), "demand_led")
        self.assertEqual(classify_ipsa_budget_bucket("Dependant Travel", "Rail", self.cfg), "demand_led")

    def test_strict_member_id_join_ignores_name_only_matches(self) -> None:
        mps_meta = {
            101: {"member_id": 101, "name": "Alex Smith", "constituency_changed_2024": False},
        }
        ipsa_data = {
            "claims_by_year": {
                "2025-26": [
                    {
                        "member_id": 101,
                        "financial_year": "2025-26",
                        "ipsa_category": "Office Costs",
                        "cost_type": "Rent",
                        "amount_claimed": 1000.0,
                        "amount_paid": 1000.0,
                    },
                    {
                        # Same name, different Member ID -> MUST NOT join to 101
                        "member_id": 99999,
                        "financial_year": "2025-26",
                        "ipsa_category": "Office Costs",
                        "cost_type": "Rent",
                        "amount_claimed": 50000.0,
                        "amount_paid": 50000.0,
                    },
                ]
            },
            "total_spend_by_year": {},
        }
        expenses_by_id, recon = aggregate_mp_expenses(
            [101], mps_meta, ipsa_data, self.cfg, "2026-12-08T00:00:00+00:00"
        )
        self.assertEqual(expenses_by_id[101]["primary_year_summary"]["discretionary_gbp"], 1000.0)
        self.assertEqual(recon["unmatched_former_mp_claims_count"], 1)


class PeerBandingSensitivityAndEdgeCaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = load_config()
        self.ref_date = date(2026, 12, 8)

    def _make_mp(
        self,
        mid: int,
        lat: float,
        lon: float,
        disc_gbp: float,
        party: str = "Labour",
        start_date: str = "2019-12-12",
        seat_start: str = "2024-07-04",
        is_chair: bool = False,
    ) -> dict:
        return {
            "member_id": mid,
            "name": f"MP {mid}",
            "party": party,
            "constituency": f"Seat {mid}",
            "coordinates": {"latitude": lat, "longitude": lon},
            "membership_start_date": seat_start,
            "earliest_commons_start_date": start_date,
            "representations": [{"constituency": f"Seat {mid}", "constituency_id": mid}],
            "is_chair_or_deputy": is_chair,
            "salary": {
                "base_salary_gbp": 93903.96,
                "additional_salary_gbp": 0.0,
                "additional_salary_reason": None,
                "total_parliamentary_salary_gbp": 93903.96,
                "salary_year": "2025-26",
                "is_standard_default": False,
            },
            "expenses": {
                "primary_year": "2025-26",
                "primary_year_summary": {
                    "discretionary_gbp": disc_gbp,
                    "non_office_discretionary_gbp": disc_gbp * 0.5,
                    "staffing_gbp": 150000.0,
                    "demand_led_gbp": 2500.0,
                },
            },
            "interests": {
                "entry_count_counted": 0,
                "total_declared_gbp": 0.0,
            },
            "source_links": {
                "parliament_profile": f"https://members.parliament.uk/member/{mid}/contact"
            },
        }

    def test_robust_percentile_and_iqr(self) -> None:
        stats = compute_robust_group_stats([10.0, 20.0, 30.0, 40.0, 50.0])
        self.assertEqual(stats["min_gbp"], 10.0)
        self.assertEqual(stats["q25_gbp"], 20.0)
        self.assertEqual(stats["median_gbp"], 30.0)
        self.assertEqual(stats["q75_gbp"], 40.0)
        self.assertEqual(stats["iqr_gbp"], 20.0)
        self.assertEqual(stats["max_gbp"], 50.0)
        self.assertEqual(percentile_rank([10.0, 20.0, 30.0, 40.0, 50.0], 30.0), 50.0)

    def test_edge_cases_speaker_sinn_fein_part_year_first_year(self) -> None:
        # Speaker -> Not enough data to compare
        sp = self._make_mp(1, 53.65, -2.63, 25000.0, party="Speaker", is_chair=True)
        e_sp = evaluate_edge_cases(sp, self.cfg, self.ref_date)
        self.assertFalse(e_sp["eligible_for_peer_comparison"])

        # Sinn Fein -> Not enough data to compare
        sf = self._make_mp(2, 54.59, -5.93, 20000.0, party="Sinn Féin")
        e_sf = evaluate_edge_cases(sf, self.cfg, self.ref_date)
        self.assertFalse(e_sf["eligible_for_peer_comparison"])

        # Part-year by-election MP -> Not enough data to compare + First year in post
        py = self._make_mp(3, 51.50, -0.12, 4000.0, start_date="2026-05-01", seat_start="2026-05-01")
        e_py = evaluate_edge_cases(py, self.cfg, self.ref_date)
        self.assertFalse(e_py["eligible_for_peer_comparison"])
        self.assertTrue(e_py["is_part_year"])
        self.assertTrue(e_py["is_first_year"])

        # Full-year MP whose latestHouseMembership.membershipStartDate was refreshed mid-year -> NOT part-year
        full_yr = self._make_mp(4, 51.79, 1.15, 22000.0, start_date="2024-07-04", seat_start="2025-10-01")
        e_full = evaluate_edge_cases(full_yr, self.cfg, self.ref_date)
        self.assertFalse(e_full["is_part_year"])
        self.assertTrue(e_full["eligible_for_peer_comparison"])

        # Non-sitting MP with £0 salary passes pilot validation
        sf["salary"]["base_salary_gbp"] = 0.0
        scored_sf, _ = run_peer_comparison([sf], self.cfg, self.ref_date)
        res = validate_pilot_sample(scored_sf, self.cfg)
        self.assertTrue(res["all_invariants_passed"])

    def test_returning_mp_with_gap_excluded_from_prior_fy(self) -> None:
        # Returning MP (e.g. served 2001-2017, returned via June 2026 by-election)
        ret_mp = self._make_mp(1427, 53.54, -2.63, 0.0, start_date="2001-06-07", seat_start="2026-06-18")
        ret_mp["constituency"] = "Makerfield"
        ret_mp["representations"] = [
            {"constituency": "Makerfield", "constituency_id": 4165, "start_date": "2026-06-18", "end_date": None},
            {"constituency": "Leigh", "constituency_id": 3573, "start_date": "2010-05-06", "end_date": "2017-05-03"},
            {"constituency": "Leigh", "constituency_id": 1738, "start_date": "2001-06-07", "end_date": "2010-05-06"},
        ]
        ret_mp["expenses"]["multi_year"] = [
            {"financial_year": "2023-24", "claim_count": 0, "discretionary_gbp": 0.0},
            {"financial_year": "2024-25", "claim_count": 0, "discretionary_gbp": 0.0},
            {"financial_year": "2025-26", "claim_count": 0, "discretionary_gbp": 0.0},
            {"financial_year": "2026-27", "claim_count": 0, "discretionary_gbp": 0.0},
        ]
        edge = evaluate_edge_cases(ret_mp, self.cfg, self.ref_date)
        self.assertFalse(edge["eligible_for_peer_comparison"])
        self.assertFalse(edge["in_office_primary_fy"])
        self.assertEqual(edge["days_in_primary_fy"], 0)
        self.assertIn("seat started Jun 2026", edge["exclusion_reason"])
        self.assertIn("Mayor of Greater Manchester", edge["tenure_note"])
        by_yr = {y["financial_year"]: y for y in ret_mp["expenses"]["multi_year"]}
        self.assertFalse(by_yr["2023-24"]["in_office"])
        self.assertFalse(by_yr["2024-25"]["in_office"])
        self.assertFalse(by_yr["2025-26"]["in_office"])
        self.assertTrue(by_yr["2026-27"]["in_office"])

    def test_burnham_pre_seat_division_not_merged_across_multiyear_gap(self) -> None:
        # Andy Burnham served 2001-2017, then returned 2026-06-18 (9-year gap > 90 days)
        burnham = self._make_mp(1427, 53.54, -2.63, 0.0, start_date="2001-06-07", seat_start="2026-06-18")
        burnham["representations"] = [
            {"constituency": "Makerfield", "constituency_id": 4165, "start_date": "2026-06-18", "end_date": None},
            {"constituency": "Leigh", "constituency_id": 3573, "start_date": "2010-05-06", "end_date": "2017-05-03"},
            {"constituency": "Leigh", "constituency_id": 1738, "start_date": "2001-06-07", "end_date": "2010-05-06"},
        ]
        # Divisions during gap before 2026-06-18 MUST be "Not in Parliament on this date" (False)
        self.assertFalse(was_in_parliament_on_date(burnham, "2025-03-19"))
        self.assertFalse(was_in_parliament_on_date(burnham, "2026-06-01"))
        # Division after returning on 2026-06-18 MUST be in Parliament (True)
        self.assertTrue(was_in_parliament_on_date(burnham, "2026-11-04"))

        # Continuous MP across 35-day 2024 dissolution (e.g., Caroline Nokes since 2010) stays True
        nokes = self._make_mp(4048, 50.99, -1.50, 25000.0, start_date="2010-05-06", seat_start="2024-07-04")
        nokes["representations"] = [
            {"constituency": "Romsey and Southampton North", "constituency_id": 4264, "start_date": "2024-07-04", "end_date": None},
            {"constituency": "Romsey and Southampton North", "constituency_id": 3704, "start_date": "2010-05-06", "end_date": "2024-05-30"},
        ]
        self.assertTrue(was_in_parliament_on_date(nokes, "2024-03-01"))
        self.assertTrue(was_in_parliament_on_date(nokes, "2024-06-15"))
        self.assertTrue(was_in_parliament_on_date(nokes, "2025-03-19"))

    def test_min_peer_size_merge_and_sensitivity_unstable(self) -> None:
        # Create 18 London MPs (<= 16 miles) with spend 1000..18000
        # Create 18 Under-100 MPs (~45 miles) with spend 20000..37000
        # Place 1 boundary MP at ~18 miles (Under 100 in primary, London in alternative!) with spend 15500:
        #   In primary (Under 100: 20k..37k), 15500 is lowest -> "Within peer range"
        #   In alternative (London: 1k..18k), 15500 is top -> "Above peer range" / "Well above peer range" -> UNSTABLE!
        mps = []
        for i in range(18):
            mps.append(self._make_mp(100 + i, 51.507, -0.127, 1000.0 * (i + 1)))
        for i in range(18):
            mps.append(self._make_mp(200 + i, 50.822, -0.137, 20000.0 + 1000.0 * i))
        # Boundary MP ~18 miles away from Westminster (latitude ~51.76, lon -0.12)
        mps.append(self._make_mp(999, 51.76, -0.12, 15500.0))

        # Add 2 MPs in 250+ Miles (< min_peer_group_size=15 -> should merge with Under 100 Miles!)
        mps.append(self._make_mp(301, 55.92, -3.17, 25000.0))
        mps.append(self._make_mp(302, 57.12, -2.12, 26000.0))

        scored, peer_summary = run_peer_comparison(mps, self.cfg, self.ref_date)
        by_id = {m["member_id"]: m for m in scored}

        # Verify boundary MP 999 changed comparison category -> marked Unstable & assigned_band_label is None
        self.assertEqual(by_id[999]["comparison"]["comparison_stability"], "Unstable")
        self.assertIsNone(by_id[999]["comparison"]["assigned_band_label"])

        # Verify small 250+ Miles band (<15 peers) merged cleanly into adjacent band
        self.assertNotEqual(peer_summary["band_merge_map"]["250+ Miles"], "250+ Miles")


class InterestsAndEmissionsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = load_config()

    def test_zero_double_counting_late_flag_and_committee_overlap(self) -> None:
        mps_meta = {
            501: {
                "member_id": 501,
                "name": "Committee MP",
                "profile_url": "https://members.parliament.uk/member/501/contact",
                "committee_memberships": [
                    {
                        "committee_id": 99,
                        "name": "Energy Security and Net Zero Committee",
                        "is_current": True,
                        "source_url": "https://committees.parliament.uk/committee/99/",
                    }
                ],
            }
        }
        raw_interests = [
            {
                "id": 10,
                "parentInterestId": None,
                "member": {"id": 501},
                "category": {"name": "Employment and earnings"},
                "summary": "Adviser to Green Power Energy Ltd (£10,000 annual retainer)",
                "registrationDate": "2026-03-01",
                "publishedDate": "2026-03-05",
                "rectified": False,
                "fields": [{"name": "StartDate", "value": "2026-01-01"}],  # 59 days -> late!
            },
            {
                # Child payment linked to parent 10: parent 10 must NOT also be summed
                "id": 11,
                "parentInterestId": 10,
                "member": {"id": 501},
                "category": {"name": "Employment and earnings - Ad hoc payments"},
                "summary": "Payment received for Green Power Energy Ltd advisory session",
                "registrationDate": "2026-04-15",
                "publishedDate": "2026-04-18",
                "rectified": True,
                "rectifiedDetails": "Late declaration rectified",
                "fields": [
                    {"name": "Value", "value": "2500.00"},
                    {"name": "ReceivedDate", "value": "2026-02-01"},  # 73 days -> late!
                ],
            },
        ]
        res = analyze_member_interests([501], mps_meta, raw_interests, self.cfg, "2026-12-08T00:00:00Z")
        info = res[501]
        # Only child payment 2500.00 counted (parent 10 container excluded from totals)
        self.assertEqual(info["total_declared_gbp"], 2500.0)
        self.assertEqual(info["entry_count_counted"], 1)
        self.assertEqual(info["late_registration_count"], 2)
        self.assertEqual(info["rectified_count"], 1)
        # Documented overlap emitted citing committee & interest
        self.assertEqual(len(info["committee_overlap_notes"]), 1)
        self.assertEqual(info["committee_overlap_notes"][0]["domain"], "Energy & Net Zero")

    def test_emissions_estimator(self) -> None:
        mp = {"coordinates": {"latitude": 57.15, "longitude": -2.09}}
        claims = [
            {
                "ipsa_category": "MP Travel",
                "cost_type": "Air travel",
                "financial_year": "2025-26",
                "date": "2025-09-10",
                "short_description": "Aberdeen to London return",
                "details": "Economy flight",
                "source_url": "https://www.theipsa.org.uk",
            }
        ]
        emis = estimate_mp_emissions(mp, claims, [])
        self.assertEqual(emis["methodology_label"], "Estimated CO2e (UK Gov DESNZ factors)")
        self.assertGreater(emis["total_kg_co2e"], 200.0)


class OfflinePipelineIntegrationTests(unittest.TestCase):
    def test_offline_pipeline_exports_and_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            result = run_pipeline(
                offline=True,
                save_snapshots=False,
                db_path=tmp_dir / "mp_tracker.db",
                json_path=tmp_dir / "mps.json",
                methodology_path=tmp_dir / "methodology.json",
            )
            self.assertEqual(result["mp_count"], 16)
            mps_doc = json.loads((tmp_dir / "mps.json").read_text(encoding="utf-8"))
            meth_doc = json.loads((tmp_dir / "methodology.json").read_text(encoding="utf-8"))

            self.assertEqual(mps_doc["metadata"]["brand_slug"], "MPCheckUK")
            self.assertTrue(mps_doc["metadata"]["claims_lazy_loaded"])
            self.assertTrue(meth_doc["pilot_sample_validation"]["all_invariants_passed"])
            for mp in mps_doc["mps"]:
                self.assertNotIn("traffic_light", mp)
                self.assertNotIn("all_claims", mp["expenses"])
                self.assertIn("claims_file", mp["expenses"])
                claim_file = tmp_dir / "claims" / f"{mp['member_id']}.json"
                self.assertTrue(claim_file.exists())
                claim_data = json.loads(claim_file.read_text(encoding="utf-8"))
                self.assertEqual(claim_data["member_id"], mp["member_id"])
                self.assertIn(mp["comparison"]["comparison_category"], mps_doc["metadata"]["comparison_states"])

            conn = sqlite3.connect(str(tmp_dir / "mp_tracker.db"))
            try:
                cnt = conn.execute("SELECT COUNT(*) FROM mps").fetchone()[0]
                self.assertEqual(cnt, 16)
            finally:
                conn.close()


class MemberContactHygieneTests(unittest.TestCase):
    def test_url_protocol_normalisation_and_twitter_mapping(self) -> None:
        self.assertEqual(normalize_contact_url("www.examplemp.org.uk"), "https://www.examplemp.org.uk")
        self.assertEqual(normalize_contact_url("http://www.edwarddavey.co.uk"), "http://www.edwarddavey.co.uk")
        self.assertEqual(normalize_contact_url("https://elliechowns.org.uk/"), "https://elliechowns.org.uk/")
        self.assertEqual(normalize_contact_url("@ExampleMP", platform="Twitter"), "https://x.com/ExampleMP")
        self.assertIsNone(normalize_contact_url(None))
        self.assertIsNone(normalize_contact_url("   "))
        self.assertIsNone(normalize_contact_url("javascript:alert(1)"))

        self.assertEqual(normalize_contact_platform("Twitter"), "X (Twitter)")
        self.assertEqual(normalize_contact_platform("X (formerly Twitter)"), "X (Twitter)")
        self.assertEqual(normalize_contact_platform("Bluesky"), "Bluesky")

    def test_parse_member_contacts_handles_missing_and_mixed_entries(self) -> None:
        self.assertEqual(
            parse_member_contacts(None),
            {
                "parliamentary_email": None,
                "constituency_phone": None,
                "constituency_address": None,
                "website": None,
                "social_links": [],
            },
        )
        raw = [
            None,
            {
                "type": "Parliamentary office",
                "typeId": 1,
                "isWebAddress": False,
                "line1": "House of Commons",
                "postcode": "SW1A 0AA",
                "phone": "020 7219 3000",
                "email": "jane.doe.mp@parliament.uk",
            },
            {
                "type": "Constituency office",
                "typeId": 4,
                "isWebAddress": False,
                "line1": "10 High Street",
                "line2": "Exampleton",
                "line3": None,
                "postcode": "EX1 2AB",
                "phone": "01234 567890",
            },
            {
                "type": "Website",
                "typeId": 6,
                "isWebAddress": True,
                "line1": "janedoemp.uk",
            },
            {
                "type": "Twitter",
                "typeId": 7,
                "isWebAddress": True,
                "line1": "twitter.com/janedoemp",
            },
        ]
        parsed = parse_member_contacts(raw)
        self.assertEqual(parsed["parliamentary_email"], "jane.doe.mp@parliament.uk")
        self.assertEqual(parsed["constituency_phone"], "01234 567890")
        self.assertEqual(parsed["constituency_address"], "10 High Street, Exampleton, EX1 2AB")
        self.assertEqual(parsed["website"], "https://janedoemp.uk")
        self.assertEqual(parsed["social_links"], [{"platform": "X (Twitter)", "url": "https://twitter.com/janedoemp"}])


class ConstituencyContextAndRssFeedTests(unittest.TestCase):
    def test_all_650_constituencies_resolve_gss_electorate_area_and_density(self) -> None:
        root_dir = Path(__file__).resolve().parent.parent
        mps_doc = json.loads((root_dir / "public" / "data" / "mps.json").read_text(encoding="utf-8"))
        cache_doc = json.loads((root_dir / "data" / "constituency_context_cache.json").read_text(encoding="utf-8"))
        mps = mps_doc["mps"]
        self.assertEqual(len(mps), 650)

        gss_codes = set()
        for mp in mps:
            gss = mp.get("gssCode")
            self.assertIsInstance(gss, str)
            self.assertRegex(gss, r"^[EWSN]\d{8}$")
            gss_codes.add(gss)
            self.assertIsInstance(mp.get("electorate"), int)
            self.assertGreater(mp["electorate"], 15000)
            self.assertIsInstance(mp.get("areaKm2"), (int, float))
            self.assertGreater(mp["areaKm2"], 1.0)
            self.assertIsInstance(mp.get("electorDensityKm2"), (int, float))
            self.assertGreater(mp["electorDensityKm2"], 0.5)

        self.assertEqual(len(gss_codes), 650)

        # Verify normalised constituency fallback handles punctuation, accents, and ampersands
        self.assertEqual(normalize_constituency_name("Montgomeryshire & Glyndŵr"), "montgomeryshire and glyndwr")
        self.assertEqual(normalize_constituency_name("Weston-super-Mare"), "weston super mare")
        self.assertEqual(normalize_constituency_name("Queen's Park & Maida Vale"), "queens park and maida vale")
        resolved = resolve_mp_constituency_context({"constituency": "Montgomeryshire & Glyndŵr"}, cache_doc)
        self.assertIsNotNone(resolved)
        self.assertEqual(resolved["gssCode"], "W07000102")
        alias_resolved = resolve_mp_constituency_context({"constituency": "Western Isles"}, cache_doc)
        self.assertIsNotNone(alias_resolved)
        self.assertEqual(alias_resolved["gssCode"], "S14000027")

    def test_rss_xml_escaping_and_valid_rss20_structure(self) -> None:
        escaped = escape_rss_text("R&D <Budget> \"2025\" 'Test'\x00\x07")
        self.assertEqual(escaped, "R&amp;D &lt;Budget&gt; &quot;2025&quot; &apos;Test&apos;")

        sample_mp = {
            "member_id": 9001,
            "name": "Jane O'Connor & Co",
            "party": "Labour & Co-operative",
            "constituency": "Cities of <London> & Westminster",
            "expenses": {
                "primary_year": "2025-26",
                "primary_year_summary": {
                    "in_office": True,
                    "discretionary_gbp": 24500.5,
                    "staffing_gbp": 198000.0,
                    "demand_led_gbp": 1200.0,
                    "claim_count": 48,
                    "latest_claim_date": "2026-03-15",
                },
            },
            "comparison": {
                "comparison_category": "Within interquartile range",
                "assigned_band_label": "London",
            },
            "edge_cases": {"is_non_sitting": False},
            "interests": {
                "items": [
                    {
                        "interest_id": 7712,
                        "is_parent_container": False,
                        "category": "Gifts & Hospitality",
                        "summary": "Lecture fee <£500> & travel \"quoted\"",
                        "amount_gbp": 500.0,
                        "registration_date": "2026-06-10",
                        "source_url": "https://members.parliament.uk/member/9001/registeredinterests",
                    }
                ]
            },
            "votes": [],
        }
        sample_act = {
            "divisions": {
                "recent": [
                    {
                        "division_id": 2501,
                        "date": "2026-11-20",
                        "title": "Finance & Budget <No. 2> Bill",
                        "vote": "Aye",
                        "aye_count": 320,
                        "no_count": 180,
                        "source_url": "https://votes.parliament.uk/votes/commons/division/2501",
                    }
                ]
            },
            "written_questions": {
                "recent": [
                    {
                        "id": 884422,
                        "uin": "90123",
                        "date_tabled": "2026-11-25",
                        "answering_body": "Department for Science, Innovation & Technology",
                        "heading": "AI & Open Data <Standards>",
                        "question_text": "To ask the Secretary of State what assessment has been made of R&D.",
                        "answer_text": "We publish open datasets under OGL & OPL v3.0.",
                        "source_url": "https://questions-statements.parliament.uk/written-questions/detail/2026-11-25/90123",
                    }
                ]
            },
        }

        xml_a = build_mp_rss_xml(sample_mp, activity_doc=sample_act, generated_at="2026-12-09T12:00:00Z")
        xml_b = build_mp_rss_xml(sample_mp, activity_doc=sample_act, generated_at="2026-12-09T12:00:00Z")
        self.assertEqual(xml_a, xml_b)
        self.assertNotIn("xml-stylesheet", xml_a)
        self.assertFalse((Path(__file__).resolve().parent.parent / "public" / "rss.xsl").exists())

        root = ET.fromstring(xml_a)
        self.assertEqual(root.tag, "rss")
        self.assertEqual(root.attrib.get("version"), "2.0")
        channel = root.find("channel")
        self.assertIsNotNone(channel)

        items = channel.findall("item")
        self.assertEqual(len(items), 4)
        guids = [it.findtext("guid") for it in items]
        self.assertEqual(
            set(guids),
            {
                "mpcheck-9001-ipsa-2025-26",
                "mpcheck-9001-interest-7712",
                "mpcheck-9001-vote-2501",
                "mpcheck-9001-wq-884422",
            },
        )
        for it in items:
            guid_el = it.find("guid")
            self.assertIsNotNone(guid_el)
            self.assertEqual(guid_el.attrib.get("isPermaLink"), "false")
            self.assertTrue((it.findtext("pubDate") or "").strip())

        # Spot-check real generated static feeds on disk
        feed_file = Path(__file__).resolve().parent.parent / "public" / "mp" / "1427" / "feed.xml"
        self.assertTrue(feed_file.exists())
        live_root = ET.fromstring(feed_file.read_text(encoding="utf-8"))
        self.assertEqual(live_root.tag, "rss")


class PrerenderMethodologyAndSitemapV25Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.root_dir = Path(__file__).resolve().parent.parent
        self.public_dir = self.root_dir / "public"
        self.index_html = (self.public_dir / "index.html").read_text(encoding="utf-8")
        self.methodology_html = (self.public_dir / "methodology.html").read_text(encoding="utf-8")
        self.sitemap_xml = (self.public_dir / "sitemap.xml").read_text(encoding="utf-8")

    def test_banner_and_cards_prerendered_without_loading(self) -> None:
        banner_m = re.search(r'<div id="dataBannerText"[^>]*>(.*?)</div>', self.index_html, re.S)
        self.assertIsNotNone(banner_m)
        banner_text = banner_m.group(1)
        from datetime import datetime, timezone

        mps_meta = json.loads((self.public_dir / "data" / "mps.json").read_text(encoding="utf-8"))["metadata"]
        sync_dts = [
            datetime.fromisoformat(str(mps_meta[k]).replace("Z", "+00:00")).astimezone(timezone.utc)
            for k in ("generated_at", "activity_retrieved_at", "contacts_retrieved_at")
            if mps_meta.get(k)
        ]
        gen_dt = max(sync_dts)
        expected_date = f"{gen_dt.day} {gen_dt.strftime('%b %Y')}"
        self.assertNotIn("Loading", banner_text)
        self.assertIn(f"Data Updated: {expected_date}", banner_text)
        self.assertIn("Checked Daily (04:00 UTC)", banner_text)
        self.assertIn("IPSA Period: 2023–27", banner_text)

        leaders_m = re.search(r'<div id="featuredLeadersGrid"[^>]*>(.*?)</div>\s*</section>', self.index_html, re.S)
        self.assertIsNotNone(leaders_m)
        self.assertEqual(len(re.findall(r'class="leader-card"', leaders_m.group(1))), 8)
        self.assertEqual(len(re.findall(r'<a href="/mp/\d+" class="card-profile-link"', leaders_m.group(1))), 8)
        self.assertIn('href="/mp/467"', leaders_m.group(1))
        self.assertIn("Sir Lindsay Hoyle", leaders_m.group(1))

        mp_grid_m = re.search(r'<div id="mpGrid"[^>]*>(.*?)</div>\s*<nav id="paginationBar"', self.index_html, re.S)
        self.assertIsNotNone(mp_grid_m)
        self.assertEqual(len(re.findall(r'class="mp-card"', mp_grid_m.group(1))), 9)
        self.assertEqual(len(re.findall(r'<a href="/mp/\d+" class="card-profile-link"', mp_grid_m.group(1))), 9)
        self.assertNotIn("pct-helper-note", mp_grid_m.group(1))

        mps_list = json.loads((self.public_dir / "data" / "mps.json").read_text(encoding="utf-8"))["mps"]
        expected_total = len(mps_list)
        expected_comparable = sum(
            1
            for m in mps_list
            if (m.get("comparison") or {}).get("comparison_category") != "Not enough data to compare"
        )
        dir_count_m = re.search(r'<div id="directoryCount"[^>]*>(.*?)</div>', self.index_html, re.S)
        self.assertIsNotNone(dir_count_m)
        self.assertIn(
            f"{expected_total:,} sitting MPs · {expected_comparable:,} included in peer comparisons",
            dir_count_m.group(1),
        )
        self.assertIn('class="info-tip-btn"', dir_count_m.group(1))
        self.assertIn('aria-label="Explain Peer comparison eligibility"', dir_count_m.group(1))

        from pipeline.prerender import _render_via_node

        syn_rendered = _render_via_node(
            {
                "metadata": {"generated_at": "2026-12-08T10:20:24Z", "financial_years": ["2025-26"], "mp_count": 2},
                "mps": [
                    {
                        "member_id": 1001,
                        "name": "Comparable MP",
                        "party": "Labour",
                        "constituency": "Seat A",
                        "expenses": {"primary_year": "2025-26", "primary_year_summary": {"in_office": True, "discretionary_gbp": 1000.0, "staffing_gbp": 2000.0}},
                        "interests": {"total_declared_gbp": 0.0},
                        "comparison": {"comparison_category": "Within interquartile range", "percentile_rank": 50.0, "assigned_band_label": "London"},
                        "edge_cases": {},
                    },
                    {
                        "member_id": 1002,
                        "name": "Excluded MP",
                        "party": "Speaker",
                        "constituency": "Seat B",
                        "expenses": {"primary_year": "2025-26", "primary_year_summary": {"in_office": True, "discretionary_gbp": 1000.0, "staffing_gbp": 2000.0}},
                        "interests": {"total_declared_gbp": 0.0},
                        "comparison": {"comparison_category": "Not enough data to compare"},
                        "edge_cases": {"is_speaker_or_deputy": True},
                    },
                ],
            },
            None,
            templates_js_path=self.public_dir / "templates.js",
        )
        self.assertIn("2 sitting MPs · 1 included in peer comparisons", syn_rendered["dirCountHtml"])
        self.assertNotIn("650", syn_rendered["dirCountHtml"])
        self.assertNotIn("633", syn_rendered["dirCountHtml"])

    def test_missing_or_unparseable_metadata_fails_build(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_pub = Path(tmp) / "public"
            (tmp_pub / "data").mkdir(parents=True)
            shutil.copy2(self.public_dir / "index.html", tmp_pub / "index.html")
            shutil.copy2(self.public_dir / "templates.js", tmp_pub / "templates.js")
            shutil.copy2(self.public_dir / "data" / "methodology.json", tmp_pub / "data" / "methodology.json")

            bad_mps = {"metadata": {"mp_count": 1, "financial_years": ["2025-26"]}, "mps": []}
            (tmp_pub / "data" / "mps.json").write_text(json.dumps(bad_mps), encoding="utf-8")
            with self.assertRaises(ValueError):
                prerender_static_pages(public_dir=tmp_pub)

            unparseable_mps = {
                "metadata": {"generated_at": "not-a-date", "mp_count": 1, "financial_years": ["2025-26"]},
                "mps": [],
            }
            (tmp_pub / "data" / "mps.json").write_text(json.dumps(unparseable_mps), encoding="utf-8")
            with self.assertRaises(ValueError):
                prerender_static_pages(public_dir=tmp_pub)

    def test_rebuild_without_data_change_is_identical(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_pub = Path(tmp) / "public"
            (tmp_pub / "data").mkdir(parents=True)
            shutil.copy2(self.public_dir / "index.html", tmp_pub / "index.html")
            shutil.copy2(self.public_dir / "templates.js", tmp_pub / "templates.js")
            shutil.copy2(self.public_dir / "data" / "mps.json", tmp_pub / "data" / "mps.json")
            shutil.copy2(self.public_dir / "data" / "methodology.json", tmp_pub / "data" / "methodology.json")

            res1 = prerender_static_pages(public_dir=tmp_pub)
            res2 = prerender_static_pages(public_dir=tmp_pub)
            self.assertEqual(res1["banner_text"], res2["banner_text"])
            self.assertEqual(res1["last_sync"], res2["last_sync"])
            self.assertEqual(res1["next_sync"], res2["next_sync"])

    def test_attribute_context_escaping_roundtrip(self) -> None:
        from pipeline.prerender import _render_via_node

        tricky_name = 'O"Brien <x> & \'Co\''
        tricky_mp = {
            "member_id": 9999,
            "name": tricky_name,
            "party": 'Labour & "Co-op" <Test>',
            "constituency": "St. Mary's & <North>",
            "expenses": {
                "primary_year": "2025-26",
                "primary_year_summary": {"in_office": True, "discretionary_gbp": 1000.0, "staffing_gbp": 2000.0},
            },
            "interests": {"total_declared_gbp": 0.0},
            "comparison": {
                "comparison_category": "Within interquartile range",
                "percentile_rank": 50.0,
                "assigned_band_label": "London",
            },
            "edge_cases": {},
        }
        rendered = _render_via_node(
            {"metadata": {"generated_at": "2026-12-08T10:20:24Z", "financial_years": ["2025-26"], "mp_count": 1}, "mps": [tricky_mp]},
            None,
            templates_js_path=self.public_dir / "templates.js",
        )
        card_html = rendered["mpGridHtml"]

        class AttrCollector(HTMLParser):
            def __init__(self) -> None:
                super().__init__()
                self.links: list[dict[str, str | None]] = []
                self.buttons: list[dict[str, str | None]] = []
                self.tags: list[str] = []

            def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
                self.tags.append(tag)
                attr_map = dict(attrs)
                if tag == "a":
                    self.links.append(attr_map)
                elif tag == "button":
                    self.buttons.append(attr_map)

        parser = AttrCollector()
        parser.feed(card_html)
        self.assertEqual(len(parser.links), 1)
        self.assertEqual(parser.links[0]["href"], "/mp/9999")
        self.assertEqual(parser.links[0]["aria-label"], f"View MP Profile for {tricky_name}, St. Mary's & <North>")
        self.assertEqual(set(parser.links[0].keys()), {"href", "class", "data-member-id", "aria-label", "style"})
        self.assertNotIn("x", parser.tags)

    def test_governance_methodology_and_secret_scrub(self) -> None:
        self.assertIn('id="governanceFunding"', self.index_html)
        self.assertIn("solo-maintained by an independent UK developer", self.index_html)
        self.assertIn('href="/methodology.html"', self.index_html)

        for required in (
            "Westminster Distance Bands",
            "Percentile &amp; Interquartile Range (IQR) Comparisons",
            "Discretionary Spending vs. Demand-Led Staffing Budgets",
            "Exclusion Rules",
            "Official Data Sources, Reconciliation &amp; Update Schedule",
            "Checked daily at 04:00 UTC",
        ):
            self.assertIn(required, self.methodology_html)

        for forbidden in ("github.com", ".github", "workflows"):
            self.assertNotIn(forbidden, self.methodology_html.lower())
            self.assertNotIn(forbidden, self.index_html.lower())

    def test_v29_net_repayment_note_and_interest_category_reconciliation(self) -> None:
        mps = json.loads((self.public_dir / "data" / "mps.json").read_text(encoding="utf-8"))["mps"]
        for m in mps:
            ints = m.get("interests") or {}
            total = float(ints.get("total_declared_gbp") or 0.0)
            cats = ints.get("totals_by_category_gbp") or {}
            grouped = {"donations": 0.0, "paid": 0.0, "gifts": 0.0, "other": 0.0}
            for cat, raw_val in cats.items():
                val = float(raw_val or 0.0)
                low = cat.lower()
                if low.startswith("donations and other support"):
                    grouped["donations"] += val
                elif low.startswith("employment and earnings"):
                    grouped["paid"] += val
                elif low.startswith("gifts") or low.startswith("visits outside the uk"):
                    grouped["gifts"] += val
                else:
                    grouped["other"] += val
            self.assertAlmostEqual(
                round(sum(grouped.values()), 2),
                round(total, 2),
                places=2,
                msg=f"Interest category breakdown mismatch for MP #{m['member_id']}",
            )

        mp_4597_html = (self.public_dir / "mp" / "4597" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Net paid after recorded repayments &amp; amendments in IPSA CSVs", mp_4597_html)
        self.assertIn("pct-helper-note", mp_4597_html)
        self.assertIn(
            "Compares discretionary office, accommodation, and travel claims against MPs at a similar distance from Westminster",
            mp_4597_html,
        )
        for excluded_id in ("1427", "467"):
            ex_html = (self.public_dir / "mp" / excluded_id / "index.html").read_text(encoding="utf-8")
            self.assertNotIn("pct-helper-note", ex_html)

    def test_v210_yoy_baseline_and_setup_spend_context(self) -> None:
        mps = json.loads((self.public_dir / "data" / "mps.json").read_text(encoding="utf-8"))["mps"]
        by_id = {int(m["member_id"]): m for m in mps}

        # 2024 intake MP (#5142) vs returning incumbent (#4597)
        m5142 = by_id[5142]
        self.assertTrue(m5142["edge_cases"]["is_2024_intake"])
        self.assertFalse(m5142["expenses"]["yoy_trend_2024_25_to_2025_26"]["is_full_year_baseline"])

        m4597 = by_id[4597]
        self.assertFalse(m4597["edge_cases"]["is_2024_intake"])
        self.assertTrue(m4597["expenses"]["yoy_trend_2024_25_to_2025_26"]["is_full_year_baseline"])

        for m in mps:
            my = {y["financial_year"]: y for y in m["expenses"]["multi_year"]}
            for y in m["expenses"]["multi_year"]:
                self.assertIn("setup_spend_gbp", y)
            if m["expenses"]["yoy_trend_2024_25_to_2025_26"].get("is_full_year_baseline"):
                self.assertGreaterEqual(
                    int(my["2024-25"].get("days_in_office") or 0),
                    330,
                    f"MP #{m['member_id']} ({m['name']}) has full_year_baseline with <330 days in 2024-25",
                )
                self.assertGreaterEqual(
                    int(my["2025-26"].get("days_in_office") or 0),
                    330,
                    f"MP #{m['member_id']} ({m['name']}) has full_year_baseline with <330 days in 2025-26",
                )

        # Returning-after-gap (#3909, 271 days in 2024-25) & May 2024 by-election (#5025, 300 days in 2024-25)
        for partial_id in (3909, 5025):
            mp_p = by_id[partial_id]
            self.assertFalse(mp_p["expenses"]["yoy_trend_2024_25_to_2025_26"]["is_full_year_baseline"])
            self.assertFalse(
                any(str(d).startswith("Year-over-year discretionary shift") for d in mp_p["expenses"]["one_off_drivers"])
            )

        mp_3909_html = (self.public_dir / "mp" / "3909" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Partial baseline year (271 days in 2024-25)", mp_3909_html)
        self.assertNotIn("2024-25 → 2025-26:", mp_3909_html)

        mp_5142_html = (self.public_dir / "mp" / "5142" / "index.html").read_text(encoding="utf-8")
        self.assertIn("trend-svg", mp_5142_html)
        self.assertIn("Partial baseline year (elected Jul 2024)", mp_5142_html)
        self.assertIn("2024 Intake Setup vs. Ongoing Operational Spend", mp_5142_html)
        self.assertIn("2024 intake (first term)", mp_5142_html)
        self.assertNotIn("2024-25 → 2025-26:", mp_5142_html)

        mp_4597_html = (self.public_dir / "mp" / "4597" / "index.html").read_text(encoding="utf-8")
        self.assertIn("trend-svg", mp_4597_html)
        self.assertIn("2024-25 → 2025-26:", mp_4597_html)

        self.assertIn("Multi-year trends &amp; 2024 intake setup context", self.methodology_html)
        self.assertIn('data-adv-filter="intake2024"', self.index_html)

        wf_text = (self.root_dir / ".github" / "workflows" / "daily-data-check.yml").read_text(encoding="utf-8")
        self.assertIn("actions/checkout@v7", wf_text)
        self.assertIn("actions/setup-python@v7", wf_text)
        self.assertIn("actions/setup-node@v7", wf_text)
        self.assertNotIn("actions/checkout@v4", wf_text)
        self.assertNotIn("actions/setup-python@v5", wf_text)
        self.assertNotIn("actions/setup-node@v4", wf_text)

    def test_methodology_reconciliation_matches_json(self) -> None:
        meth_doc = json.loads((self.public_dir / "data" / "methodology.json").read_text(encoding="utf-8"))
        by_year = (meth_doc.get("reconciliation_against_ipsa_total_spend") or {}).get("by_year") or {}
        self.assertGreater(len(by_year), 0)

        tbl_m = re.search(
            r"Official IPSA Total Spend Reconciliation.*?<tbody>(.*?)</tbody>",
            self.methodology_html,
            re.S,
        )
        self.assertIsNotNone(tbl_m)
        self.assertNotIn("within &pound;0.01 against official annual totals", self.methodology_html)
        self.assertNotIn("against annual <code>totalSpend</code> CSV releases", self.index_html)
        self.assertIn("individualBusinessCosts", self.methodology_html)
        self.assertIn("category-mapping differences", self.methodology_html)
        self.assertIn("individualBusinessCosts", self.index_html)
        self.assertIn("totalSpend", self.index_html)
        tbody = tbl_m.group(1)
        self.assertNotIn("&pound;-", tbody)

        def fmt_gbp(val: float) -> str:
            num = float(val or 0)
            return f"-&pound;{abs(num):,.2f}" if num < 0 else f"&pound;{num:,.2f}"

        rows = re.findall(r"<tr>(.*?)</tr>", tbody, re.S)
        self.assertEqual(len(rows), len(by_year))
        for fy, r in sorted(by_year.items()):
            mp_count = int(r["total_spend_mp_count"])
            self.assertGreater(mp_count, 0)
            expected_row = (
                f"<td><strong>{fy}</strong></td>"
                f'<td class="num-cell">{mp_count:,}</td>'
                f'<td class="num-cell">{fmt_gbp(r["office_spend_total_spend_gbp"])}</td>'
                f'<td class="num-cell">{fmt_gbp(r["office_diff_gbp"])}</td>'
                f'<td class="num-cell">{fmt_gbp(r["accommodation_spend_total_spend_gbp"])}</td>'
                f'<td class="num-cell">{fmt_gbp(r["accommodation_diff_gbp"])}</td>'
                f'<td class="num-cell">{fmt_gbp(r["staffing_total_spend_gbp"])}</td>'
                f'<td class="num-cell">{fmt_gbp(r["staffing_diff_gbp"])}</td>'
            )
            self.assertIn(expected_row, tbody)

    def test_sitemap_matches_derived_url_count_and_includes_directory(self) -> None:
        mps_doc = json.loads((self.public_dir / "data" / "mps.json").read_text(encoding="utf-8"))
        dir_urls = get_directory_urls(mps_doc)
        expected_count = len(mps_doc["mps"]) + 3 + len(dir_urls)
        root = ET.fromstring(self.sitemap_xml)
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = [el.text.strip() for el in root.findall(".//s:loc", ns)]
        self.assertEqual(len(locs), expected_count)
        self.assertIn("https://mpcheck.uk/", locs)
        self.assertIn("https://mpcheck.uk/methodology.html", locs)
        self.assertIn("https://mpcheck.uk/feed.xml", locs)
        for d_url in dir_urls:
            self.assertIn(d_url, locs)


class ApiSlugsFeedsAndOgCardsV26Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.root_dir = Path(__file__).resolve().parent.parent
        self.public_dir = self.root_dir / "public"
        self.mps_doc = json.loads((self.public_dir / "data" / "mps.json").read_text(encoding="utf-8"))

    def test_v1_api_schema_determinism_and_headers(self) -> None:
        api_dir = self.public_dir / "api" / "v1"
        idx_path = api_dir / "mps.json"
        self.assertTrue(idx_path.exists())
        idx_doc = json.loads(idx_path.read_text(encoding="utf-8"))

        meta = idx_doc["meta"]
        self.assertEqual(meta["source"], "MPCheckUK (mpcheck.uk)")
        self.assertEqual(meta["license"], "Open Parliament Licence v3.0")
        self.assertEqual(meta["api_version"], "v1")
        self.assertEqual(meta["last_sync"], self.mps_doc["metadata"]["generated_at"])
        self.assertEqual(meta["ipsa_period"], "2023–27")

        api_mps = idx_doc["data"]["mps"]
        self.assertEqual(idx_doc["data"]["count"], 650)
        self.assertEqual(len(api_mps), 650)

        # Verify sorted by member_id and matching 650 individual files
        ids = [m["member_id"] for m in api_mps]
        self.assertEqual(ids, sorted(ids))
        for item in api_mps:
            mid = item["member_id"]
            mp_file = api_dir / "mp" / f"{mid}.json"
            self.assertTrue(mp_file.exists())
            detail = json.loads(mp_file.read_text(encoding="utf-8"))
            self.assertEqual(detail["meta"], meta)
            d = detail["data"]
            self.assertEqual(d["member_id"], mid)
            self.assertEqual(d["name"], item["name"])
            self.assertIn("edge_cases", d)
            for csv_key in (
                "gss_code",
                "electorate",
                "area_km2",
                "elector_density_km2",
                "distance_from_westminster_miles",
                "percentile_rank",
                "demand_led_gbp",
                "counted_interests",
                "divisions_participated",
                "eligible_divisions",
                "written_questions_total",
                "active_committee_count",
                "is_non_sitting",
            ):
                self.assertIn(csv_key, item)
            for ui_only in ("templated_summary", "thumbnail_url", "source_links"):
                self.assertNotIn(ui_only, d)
            self.assertNotIn("claims_file", d["expenses"])
            self.assertNotIn("activity_file", d["activity_summary"])

        # Determinism & metadata validation failure
        with tempfile.TemporaryDirectory() as tmp:
            tmp_pub = Path(tmp) / "pub"
            write_v1_api_and_slugs(self.mps_doc, tmp_pub)
            first_idx = (tmp_pub / "api" / "v1" / "mps.json").read_bytes()
            first_mp = (tmp_pub / "api" / "v1" / "mp" / "1427.json").read_bytes()
            write_v1_api_and_slugs(self.mps_doc, tmp_pub)
            self.assertEqual(first_idx, (tmp_pub / "api" / "v1" / "mps.json").read_bytes())
            self.assertEqual(first_mp, (tmp_pub / "api" / "v1" / "mp" / "1427.json").read_bytes())

            with self.assertRaises(ValueError):
                write_v1_api_and_slugs({"metadata": {}, "mps": self.mps_doc["mps"]}, tmp_pub)

        headers_txt = (self.public_dir / "_headers").read_text(encoding="utf-8")
        self.assertIn("/api/v1/*", headers_txt)
        self.assertIn("Access-Control-Allow-Origin: *", headers_txt)
        self.assertIn("Content-Type: application/json; charset=utf-8", headers_txt)
        self.assertIn("/mp/*/og.png", headers_txt)

    def test_slug_lookup_collision_and_duplicate_name_rules(self) -> None:
        self.assertEqual(slugify("Montgomeryshire & Glyndŵr"), "montgomeryshire-glyndwr")
        self.assertEqual(slugify("St. Mary's 'Test'"), "st-marys-test")

        # Real dataset builds cleanly with zero collisions
        real_lookup = build_slug_lookup(self.mps_doc["mps"])
        self.assertGreater(len(real_lookup["mp_slugs"]), 630)
        self.assertGreater(len(real_lookup["constituency_slugs"]), 630)

        # Duplicate name fixture -> both disambiguated, bare slug omitted
        dup_mps = [
            {"member_id": 101, "name": "John Smith", "constituency": "Seat Alpha", "party": "Labour", "edge_cases": {}},
            {"member_id": 102, "name": "John Smith", "constituency": "Seat Beta", "party": "Conservative", "edge_cases": {}},
            {"member_id": 103, "name": "Jane Doe", "constituency": "Seat Gamma", "party": "Sinn Féin", "edge_cases": {"is_non_sitting": True}},
        ]
        dup_lookup = build_slug_lookup(dup_mps)
        self.assertNotIn("john-smith", dup_lookup["mp_slugs"])
        self.assertEqual(dup_lookup["mp_slugs"]["john-smith-seat-alpha"], 101)
        self.assertEqual(dup_lookup["mp_slugs"]["john-smith-seat-beta"], 102)
        self.assertNotIn("jane-doe", dup_lookup["mp_slugs"])
        self.assertNotIn("seat-gamma", dup_lookup["constituency_slugs"])

        # Constituency collision must fail build
        with self.assertRaises(ValueError):
            build_slug_lookup([
                {"member_id": 1, "name": "A", "constituency": "Same Seat", "edge_cases": {}},
                {"member_id": 2, "name": "B", "constituency": "Same Seat", "edge_cases": {}},
            ])

        # Numeric-looking slug must fail build
        with self.assertRaises(ValueError):
            build_slug_lookup([
                {"member_id": 1, "name": "12345", "constituency": "Valid Seat", "edge_cases": {}},
            ])

    def test_global_and_party_rss_feeds_and_autodiscovery(self) -> None:
        global_xml = (self.public_dir / "feed.xml").read_text(encoding="utf-8")
        g_root = ET.fromstring(global_xml)
        self.assertEqual(g_root.tag, "rss")
        self.assertEqual(g_root.attrib.get("version"), "2.0")
        self.assertGreater(len(g_root.findall("./channel/item")), 10)
        self.assertEqual(global_xml, build_global_rss_xml(self.mps_doc))

        labour_feed = self.public_dir / "party" / "labour" / "feed.xml"
        self.assertTrue(labour_feed.exists())
        l_root = ET.fromstring(labour_feed.read_text(encoding="utf-8"))
        self.assertEqual(l_root.tag, "rss")
        self.assertGreater(len(l_root.findall("./channel/item")), 5)

        index_html = (self.public_dir / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="https://mpcheck.uk/feed.xml"', index_html)

    def test_all_650_og_pngs_and_static_budget(self) -> None:
        for mp in self.mps_doc["mps"]:
            mid = int(mp["member_id"])
            png_path = self.public_dir / "mp" / str(mid) / "og.png"
            self.assertTrue(png_path.exists(), f"Missing OG PNG for {mid}")
            header = png_path.read_bytes()[:24]
            self.assertEqual(header[:8], b"\x89PNG\r\n\x1a\n")
            w, h = struct.unpack(">II", header[16:24])
            self.assertEqual((w, h), (1200, 630))

        budget = check_static_file_budget(self.public_dir, max_files=MAX_STATIC_FILES_CEILING)
        self.assertLessEqual(budget["total_files"], MAX_STATIC_FILES_CEILING)

    def test_docs_open_data_section_and_zero_disclosure(self) -> None:
        meth_html = (self.public_dir / "methodology.html").read_text(encoding="utf-8")
        llms_txt = (self.public_dir / "llms.txt").read_text(encoding="utf-8")
        ard_raw = (self.public_dir / ".well-known" / "ard.json").read_text(encoding="utf-8")
        ard_doc = json.loads(ard_raw)
        self.assertIn("entries", ard_doc)
        index_html = (self.public_dir / "index.html").read_text(encoding="utf-8")

        for doc_text in (meth_html, llms_txt, ard_raw):
            self.assertIn("Open Data API &amp; Feeds" if "<" in doc_text else "Open Data API & Feeds", doc_text)
            self.assertIn("/api/v1/mps.json", doc_text)
            self.assertIn("?format=xml", doc_text)

        for doc_text in (meth_html, llms_txt, ard_raw, index_html):
            low = doc_text.lower()
            for forbidden in ("github.com", ".github", "workflows"):
                self.assertNotIn(forbidden, low)


class PrerenderedMpProfilesAndDirectoryV27Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.root_dir = Path(__file__).resolve().parent.parent
        self.public_dir = self.root_dir / "public"
        self.mps_doc = json.loads((self.public_dir / "data" / "mps.json").read_text(encoding="utf-8"))
        self.mps = self.mps_doc["mps"]

    def test_prerendered_mp_profile_html_structure_escaping_and_weight(self) -> None:
        longest_mp = max(self.mps, key=lambda m: len(str(m.get("name") or "")))
        special_mp = next(
            (m for m in self.mps if "'" in str(m.get("name") or "") or "&" in str(m.get("constituency") or "")),
            self.mps[0],
        )
        sample_ids = sorted({1427, 4597, int(longest_mp["member_id"]), int(special_mp["member_id"])})

        for mid in sample_ids:
            p = self.public_dir / "mp" / str(mid) / "index.html"
            self.assertTrue(p.exists(), f"Missing pre-rendered profile {p}")
            raw_bytes = p.read_bytes()
            self.assertLess(len(raw_bytes), 250 * 1024, f"Profile {mid} exceeds 250 KB")
            html = raw_bytes.decode("utf-8")

            self.assertEqual(len(re.findall(r"<h1\b", html)), 1, f"Expected exactly 1 <h1> on /mp/{mid}")
            self.assertIn(f'<link rel="canonical" href="https://mpcheck.uk/mp/{mid}" />', html)
            for sec_id in ("sec-overview", "sec-expenses", "sec-interests", "sec-activity", "sec-sources", "sec-peer-links", "profileComparisonSummary"):
                self.assertIn(f'id="{sec_id}"', html)
            for home_only in ("featuredLeadersGrid", 'id="mpGrid"', 'id="faqHeading"', 'id="homeJsonLd"'):
                self.assertNotIn(home_only, html)
            self.assertNotIn("&amp;amp;", html)
            self.assertNotIn("&amp;#39;", html)

    def test_mp_profile_bodies_differ_across_mps(self) -> None:
        sample_ids = [1427, 4597, 188, 5091, 4736]
        bodies: list[str] = []
        for mid in sample_ids:
            html = (self.public_dir / "mp" / str(mid) / "index.html").read_text(encoding="utf-8")
            m = re.search(r'<div id="profileContainer"[^>]*>(.*?)</div>\s*</section>', html, re.DOTALL)
            self.assertIsNotNone(m)
            text = re.sub(r"<[^>]+>", " ", m.group(1))
            text = re.sub(r"\s+", " ", text).strip()
            bodies.append(text)

        for i in range(len(bodies)):
            for j in range(i + 1, len(bodies)):
                sim = difflib.SequenceMatcher(None, bodies[i], bodies[j]).ratio()
                self.assertLess(sim, 0.85, f"Profile bodies {sample_ids[i]} and {sample_ids[j]} too similar ({sim:.2f})")

    def test_directory_pages_and_three_hop_reachability(self) -> None:
        index_html = (self.public_dir / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="/directory/"', index_html)

        hub_html = (self.public_dir / "directory" / "index.html").read_text(encoding="utf-8")
        found_ids = [int(x) for x in re.findall(r'href="/mp/(\d+)"', hub_html)]
        expected_ids = sorted(int(m["member_id"]) for m in self.mps)
        self.assertEqual(sorted(found_ids), expected_ids, "Directory hub must link to every MP exactly once")

        for d_url in get_directory_urls(self.mps_doc):
            rel = d_url.replace("https://mpcheck.uk/", "")
            target = self.public_dir / (f"{rel}index.html" if rel.endswith("/") else rel)
            self.assertTrue(target.exists(), f"Missing directory file {target}")

        from pipeline.seo import verify_sitemap_and_static_outputs
        self.assertEqual(verify_sitemap_and_static_outputs(self.public_dir), len(self.mps) + 3 + len(get_directory_urls(self.mps_doc)))

    def test_no_hardcoded_650_in_templates_and_synthetic_649_651_counts(self) -> None:
        index_raw = (self.public_dir / "index.html").read_text(encoding="utf-8")
        stripped_index = re.sub(r"<!-- PRERENDER:\w+ -->.*?<!-- /PRERENDER:\w+ -->", "", index_raw, flags=re.DOTALL)
        self.assertNotIn("650", stripped_index)
        for src_path in (
            self.root_dir / "pipeline" / "prerender.py",
            self.root_dir / "pipeline" / "seo.py",
            self.public_dir / "templates.js",
        ):
            self.assertNotIn("650", src_path.read_text(encoding="utf-8"), f"Hardcoded 650 found in {src_path}")

        from pipeline.seo import generate_from_existing_dataset

        for target_n in (649, 651):
            with tempfile.TemporaryDirectory() as tmp:
                tmp_pub = Path(tmp) / "public"
                (tmp_pub / "data").mkdir(parents=True)
                shutil.copy2(self.public_dir / "index.html", tmp_pub / "index.html")
                shutil.copy2(self.public_dir / "templates.js", tmp_pub / "templates.js")
                shutil.copy2(self.public_dir / "data" / "methodology.json", tmp_pub / "data" / "methodology.json")

                if target_n == 649:
                    syn_mps = list(self.mps[:649])
                else:
                    extra = json.loads(json.dumps(self.mps[0]))
                    extra["member_id"] = 999001
                    extra["name"] = "Synthetic Test MP"
                    extra["constituency"] = "Synthetic Test Seat"
                    syn_mps = list(self.mps) + [extra]

                syn_doc = dict(self.mps_doc)
                syn_doc["metadata"] = dict(self.mps_doc["metadata"])
                syn_doc["metadata"]["mp_count"] = target_n
                syn_doc["mps"] = syn_mps
                syn_path = tmp_pub / "data" / "mps.json"
                syn_path.write_text(json.dumps(syn_doc), encoding="utf-8")

                seo_res = generate_from_existing_dataset(syn_path, tmp_pub)
                pre_res = prerender_static_pages(public_dir=tmp_pub, mps_json_path=syn_path)
                self.assertEqual(pre_res["mp_pages_written"], target_n)
                self.assertEqual(seo_res["urls"], target_n + 3 + len(get_directory_urls(syn_doc)))
                self.assertIn(f"all {target_n} sitting", (tmp_pub / "llms.txt").read_text(encoding="utf-8"))
                self.assertIn(f"All {target_n} UK MPs", (tmp_pub / ".well-known" / "ard.json").read_text(encoding="utf-8"))
                self.assertIn(f">{target_n}<", (tmp_pub / "index.html").read_text(encoding="utf-8"))

    def test_privacy_wording_and_no_analytics_beacon(self) -> None:
        self.assertTrue((self.public_dir / "og-default.png").exists())
        for fname in ("index.html", "methodology.html", "directory/index.html"):
            html = (self.public_dir / fname).read_text(encoding="utf-8")
            self.assertIn("https://mpcheck.uk/og-default.png", html)
        for fname in ("index.html", "methodology.html"):
            html = (self.public_dir / fname).read_text(encoding="utf-8")
            self.assertIn("members-api.parliament.uk", html)
            self.assertIn("fonts.googleapis.com", html)
            low = html.lower()
            for tracker in ("cloudflareinsights", "gtag(", "plausible", "matomo"):
                self.assertNotIn(tracker, low)

    def test_live_ingestion_baseline_guards(self) -> None:
        from pipeline.validation import validate_live_ingestion_baseline

        fake_mps = [
            {"expenses": {"multi_year": [{"claim_count": 300}]}, "interests": {"entry_count_counted": 6}}
            for _ in range(650)
        ]
        # Passes when no fallbacks and counts are healthy
        validate_live_ingestion_baseline(
            fake_mps,
            {"parliament_members": False, "financial_interests": False, "ipsa_expenses": False},
            previous_metadata={"mp_count": 650, "claim_count": 195000, "interest_count": 3900},
        )
        # Fails on any fallback
        with self.assertRaises(RuntimeError):
            validate_live_ingestion_baseline(fake_mps, {"ipsa_expenses": True})
        # Fails on MP count below 640
        with self.assertRaises(RuntimeError):
            validate_live_ingestion_baseline(fake_mps[:630], {"ipsa_expenses": False})
        # Fails on >5% claim drop
        with self.assertRaises(RuntimeError):
            validate_live_ingestion_baseline(
                fake_mps,
                {"ipsa_expenses": False},
                previous_metadata={"mp_count": 650, "claim_count": 250000, "interest_count": 3900},
            )


if __name__ == "__main__":
    unittest.main()
