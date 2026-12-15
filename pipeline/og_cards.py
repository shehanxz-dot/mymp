"""Build-time 1200x630 OG PNG generator & static file budget guard (v2.6)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from .api_export import validate_snapshot_metadata

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_RENDERER_JS = ROOT_DIR / "scripts" / "render_og.mjs"
MAX_STATIC_FILES_CEILING = 18000


def _format_gbp(val: Any) -> str:
    try:
        return f"£{float(val):,.2f}"
    except (TypeError, ValueError):
        return "£0.00"


def build_og_card_inputs(mps_doc: dict[str, Any]) -> list[dict[str, Any]]:
    """Build deterministic card input records for all MPs (no build-time timestamps)."""
    meta = mps_doc.get("metadata")
    _, ipsa_period = validate_snapshot_metadata(meta)
    mps = sorted(mps_doc.get("mps") or [], key=lambda m: int(m["member_id"]))

    cards: list[dict[str, Any]] = []
    for mp in mps:
        mid = int(mp["member_id"])
        exp = mp.get("expenses") or {}
        primary_yr = str(exp.get("primary_year") or "2025-26")
        yr_sum = exp.get("primary_year_summary") or {}
        comp = mp.get("comparison") or {}
        ints = mp.get("interests") or {}
        in_office = yr_sum.get("in_office", True)

        band_label = (
            "Unstable band"
            if comp.get("comparison_stability") == "Unstable"
            else (comp.get("assigned_band_label") or comp.get("primary_band_candidate") or "Distance N/A")
        )
        cards.append(
            {
                "member_id": mid,
                "name": mp.get("name") or f"MP #{mid}",
                "constituency": mp.get("constituency") or "",
                "party": mp.get("party") or "Independent",
                "distance_band": band_label,
                "comparison_category": comp.get("comparison_category") or "Not enough data to compare",
                "discretionary_sub": f"DISCRETIONARY ({primary_yr})",
                "discretionary_display": _format_gbp(yr_sum.get("discretionary_gbp")) if in_office else "Not in office",
                "interests_display": _format_gbp(ints.get("total_declared_gbp")),
                "staffing_display": _format_gbp(yr_sum.get("staffing_gbp")) if in_office else "Not in office",
                "ipsa_period": ipsa_period,
            }
        )
    return cards


def generate_og_pngs(
    mps_doc: dict[str, Any],
    public_dir: Path,
    manifest_path: Path | None = None,
    renderer_js_path: Path = DEFAULT_RENDERER_JS,
) -> dict[str, Any]:
    """Render deterministic 1200x630 PNGs at public/mp/{id}/og.png."""
    if not renderer_js_path.exists():
        raise FileNotFoundError(f"OG PNG renderer script not found: {renderer_js_path}")

    cards = build_og_card_inputs(mps_doc)
    meta = mps_doc.get("metadata") or {}
    _, ipsa_period = validate_snapshot_metadata(meta)
    payload = {
        "mpRootDir": str((public_dir / "mp").resolve()),
        "manifestPath": str(manifest_path.resolve()) if manifest_path else str((ROOT_DIR / "data" / "og_cards_manifest.json").resolve()),
        "cards": cards,
        "defaultCard": {
            "mp_count": len(cards),
            "ipsa_period": ipsa_period,
        },
        "defaultOutPath": str((public_dir / "og-default.png").resolve()),
    }

    proc = subprocess.run(
        ["node", str(renderer_js_path.resolve())],
        input=json.dumps(payload, ensure_ascii=False),
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "Unknown OG PNG render error").strip()
        raise RuntimeError(f"OG PNG rendering failed: {err}")
    return json.loads(proc.stdout)


def check_static_file_budget(public_dir: Path, max_files: int = MAX_STATIC_FILES_CEILING) -> dict[str, Any]:
    """Count all static files under public/ and fail if count exceeds max_files."""
    files = [p for p in public_dir.rglob("*") if p.is_file()]
    total_files = len(files)
    total_bytes = sum(p.stat().st_size for p in files)
    if total_files > max_files:
        raise RuntimeError(
            f"Static file budget exceeded: {total_files} files in {public_dir} > ceiling {max_files}"
        )
    return {
        "total_files": total_files,
        "total_bytes": total_bytes,
        "total_mb": round(total_bytes / (1024 * 1024), 2),
        "ceiling": max_files,
    }
