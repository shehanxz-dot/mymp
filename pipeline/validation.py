"""Validation, confounder distribution checks, and pilot sample verification."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from .peer_analysis import compute_robust_group_stats

_FORBIDDEN_VERDICT_TERMS = (
    "red flag",
    "high scrutiny",
    "suspicious",
    "elevated claims",
    "within standard benchmarks",
    "traffic_light",
)


def compute_confounder_distributions(mp_records: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize discretionary spending and comparison state distributions across party, region/band, and role."""
    by_party: dict[str, list[float]] = defaultdict(list)
    by_band: dict[str, list[float]] = defaultdict(list)
    by_role: dict[str, list[float]] = defaultdict(list)
    state_counts: dict[str, int] = defaultdict(int)

    for mp in mp_records:
        comp = mp["comparison"]
        state_counts[comp["comparison_category"]] += 1
        disc = float(mp["expenses"]["primary_year_summary"]["discretionary_gbp"])
        edge = mp["edge_cases"]

        by_party[mp["party"]].append(disc)

        band_key = comp["assigned_band_label"] or (
            "Unstable (Sensitivity)" if comp["comparison_stability"] == "Unstable" else "Excluded (Edge Case)"
        )
        by_band[band_key].append(disc)

        if edge["is_speaker_or_deputy"]:
            role = "Speaker / Deputy"
        elif edge["is_non_sitting"]:
            role = "Non-sitting MP"
        elif edge["is_part_year"]:
            role = "Part-year MP"
        elif mp.get("is_minister"):
            role = "Minister (Government)"
        elif mp.get("opposition_posts"):
            role = "Opposition Role History"
        else:
            role = "Backbench MP"
        by_role[role].append(disc)

    def _summarize(groups: dict[str, list[float]]) -> dict[str, Any]:
        return {
            k: compute_robust_group_stats(v)
            for k, v in sorted(groups.items(), key=lambda kv: -len(kv[1]))
        }

    return {
        "comparison_state_counts": dict(state_counts),
        "by_party": _summarize(by_party),
        "by_assigned_band": _summarize(by_band),
        "by_role": _summarize(by_role),
    }


def validate_pilot_sample(
    mp_records: list[dict[str, Any]],
    cfg: dict[str, Any],
    pilot_size: int = 40,
) -> dict[str, Any]:
    """Validate a stratified pilot sample of 30-50 MPs before exporting public JSON files."""
    if not mp_records:
        raise ValueError("Validation failed: 0 MP records produced.")

    valid_states = set(cfg["peer_comparison_rules"]["states"])

    # Stratified selection across bands, parties, and edge cases
    sorted_mps = sorted(mp_records, key=lambda m: m["member_id"])
    step = max(1, len(sorted_mps) // min(pilot_size, len(sorted_mps)))
    pilot = sorted_mps[::step][:pilot_size]

    # Ensure edge cases / ministers are represented in pilot audit if present
    seen_ids = {m["member_id"] for m in pilot}
    for m in sorted_mps:
        if len(pilot) >= min(50, len(sorted_mps)):
            break
        if m["member_id"] not in seen_ids and (
            m["edge_cases"]["is_speaker_or_deputy"]
            or m["edge_cases"]["is_non_sitting"]
            or m["edge_cases"]["is_part_year"]
            or m["comparison"]["comparison_stability"] == "Unstable"
            or m.get("is_minister")
        ):
            pilot.append(m)
            seen_ids.add(m["member_id"])

    errors: list[str] = []
    for mp in mp_records:
        comp = mp["comparison"]
        if comp["comparison_category"] not in valid_states:
            errors.append(f"MP {mp['member_id']}: invalid comparison_category {comp['comparison_category']!r}")
        if comp["comparison_stability"] == "Unstable" and comp["assigned_band_label"] is not None:
            errors.append(f"MP {mp['member_id']}: Unstable comparison must have assigned_band_label=None")
        if "traffic_light" in mp:
            errors.append(f"MP {mp['member_id']}: forbidden traffic_light key present")
        summary_low = mp["templated_summary"].lower()
        for term in _FORBIDDEN_VERDICT_TERMS:
            if term in summary_low:
                errors.append(f"MP {mp['member_id']}: forbidden verdict term {term!r} in templated_summary")

        # Verify salary & provenance fields (non-sitting MPs legitimately draw £0.00)
        sal_val = mp["salary"]["base_salary_gbp"]
        if sal_val < 0 or (sal_val == 0 and not mp["edge_cases"]["is_non_sitting"]):
            errors.append(f"MP {mp['member_id']}: invalid base_salary_gbp ({sal_val})")
        if not mp["source_links"].get("parliament_profile"):
            errors.append(f"MP {mp['member_id']}: missing parliament_profile source link")

    if errors:
        raise ValueError("Pipeline validation failed:\n  " + "\n  ".join(errors[:10]))

    return {
        "pilot_sample_count": len(pilot),
        "pilot_member_ids": [m["member_id"] for m in pilot],
        "full_dataset_checked": len(mp_records),
        "all_invariants_passed": True,
    }


def validate_live_ingestion_baseline(
    mp_records: list[dict[str, Any]],
    fallback_flags: dict[str, bool],
    previous_metadata: dict[str, Any] | None = None,
) -> None:
    """Abort live ingestion if any source fell back to sample data or counts dropped unexpectedly."""
    failed_sources = [name for name, used in fallback_flags.items() if used]
    if failed_sources:
        raise RuntimeError(
            f"Live ingestion aborted: upstream fallback triggered for {', '.join(sorted(failed_sources))}."
        )

    mp_count = len(mp_records)
    if mp_count < 640:
        raise RuntimeError(f"Live ingestion aborted: MP count {mp_count} is below minimum safety floor (640).")

    if not previous_metadata:
        return

    prev_mps = int(previous_metadata.get("mp_count") or 0)
    if prev_mps > 0 and abs(mp_count - prev_mps) > 15:
        raise RuntimeError(
            f"Live ingestion aborted: MP count {mp_count} shifted by >15 from previous {prev_mps}."
        )

    cur_claims = sum(
        sum(int(y.get("claim_count") or 0) for y in ((m.get("expenses") or {}).get("multi_year") or []))
        for m in mp_records
    )
    prev_claims = int(previous_metadata.get("claim_count") or 0)
    if prev_claims > 0 and cur_claims < int(prev_claims * 0.95):
        raise RuntimeError(
            f"Live ingestion aborted: claim count {cur_claims} dropped >5% from previous {prev_claims}."
        )

    cur_interests = sum(int((m.get("interests") or {}).get("entry_count_counted") or 0) for m in mp_records)
    prev_interests = int(previous_metadata.get("interest_count") or 0)
    if prev_interests > 0 and cur_interests < int(prev_interests * 0.85):
        raise RuntimeError(
            f"Live ingestion aborted: interest count {cur_interests} dropped >15% from previous {prev_interests}."
        )
