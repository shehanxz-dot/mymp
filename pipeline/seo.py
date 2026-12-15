"""SEO helper files (robots.txt and sitemap.xml) for the static MPCheckUK site."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from .rss import write_all_mp_rss_feeds, write_global_and_party_rss_feeds

SITE_URL = "https://mpcheck.uk"


def write_seo_files(
    member_ids: list[int],
    public_dir: Path,
    lastmod: str | None = None,
    site_url: str = SITE_URL,
) -> tuple[Path, Path]:
    """Write public/robots.txt and public/sitemap.xml (home + one URL per MP profile)."""
    public_dir.mkdir(parents=True, exist_ok=True)
    lastmod_day = (lastmod or datetime.now(timezone.utc).isoformat())[:10]

    robots_path = public_dir / "robots.txt"
    robots_path.write_text(
        f"User-agent: *\nAllow: /\n\nSitemap: {site_url}/sitemap.xml\n",
        encoding="utf-8",
    )

    urls = (
        [f"{site_url}/", f"{site_url}/methodology.html", f"{site_url}/feed.xml"]
        + [f"{site_url}/mp/{int(mid)}" for mid in sorted(set(member_ids))]
    )
    body = "\n".join(
        f"  <url><loc>{escape(u)}</loc><lastmod>{lastmod_day}</lastmod></url>" for u in urls
    )
    sitemap_path = public_dir / "sitemap.xml"
    sitemap_path.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{body}\n"
        "</urlset>\n",
        encoding="utf-8",
    )
    return robots_path, sitemap_path


def write_seo_index(mp_records: list[dict[str, Any]], public_dir: Path) -> Path:
    """Write a compact (~80 KB) public/data/seo-index.json for fast Cloudflare Worker SSR meta injection."""
    index: dict[str, dict[str, Any]] = {}
    for mp in mp_records:
        mid = str(int(mp["member_id"]))
        comp = mp.get("comparison") or {}
        exp_yr = (mp.get("expenses") or {}).get("primary_year_summary") or {}
        ints = mp.get("interests") or {}
        act = mp.get("activity_summary") or {}
        con = mp.get("contact") or {}
        entry: dict[str, Any] = {
            "n": mp.get("name") or "",
            "p": mp.get("party") or "",
            "c": mp.get("constituency") or "",
            "img": mp.get("thumbnail_url") or "",
            "cat": comp.get("comparison_category") or "",
            "pct": comp.get("percentile_rank"),
            "band": comp.get("assigned_band_label") or comp.get("primary_band_candidate") or "",
            "disc": exp_yr.get("discretionary_gbp"),
            "in_off": exp_yr.get("in_office", True),
            "int_gbp": ints.get("total_declared_gbp", 0),
            "int_n": ints.get("entry_count_counted", 0),
            "vp": act.get("divisions_participated"),
            "ve": act.get("eligible_divisions"),
            "wq": act.get("written_questions_total"),
        }
        if con.get("parliamentary_email"):
            entry["em"] = con["parliamentary_email"]
        if con.get("constituency_phone"):
            entry["tel"] = con["constituency_phone"]
        if con.get("website"):
            entry["web"] = con["website"]
        index[mid] = entry
    out_path = public_dir / "data" / "seo-index.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return out_path


def generate_from_existing_dataset(mps_json_path: Path, public_dir: Path) -> dict[str, Any]:
    doc = json.loads(mps_json_path.read_text(encoding="utf-8"))
    mps = doc["mps"]
    ids = [int(m["member_id"]) for m in mps]
    gen_at = doc.get("metadata", {}).get("generated_at")
    write_seo_files(ids, public_dir, lastmod=gen_at)
    seo_idx = write_seo_index(mps, public_dir)
    rss_stats = write_all_mp_rss_feeds(mps, public_dir, generated_at=gen_at)
    gp_stats = write_global_and_party_rss_feeds(doc, public_dir)
    return {
        "urls": len(ids) + 3,
        "seo_index_bytes": seo_idx.stat().st_size,
        "rss_feeds": rss_stats["feeds_written"],
        "party_feeds": gp_stats["party_feeds"],
    }
