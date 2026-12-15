"""Build static pre-rendered HTML pages, v1 JSON API, slug map, RSS feeds, OG PNGs, and sitemap."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from pipeline.api_export import write_v1_api_and_slugs
from pipeline.og_cards import check_static_file_budget, generate_og_pngs
from pipeline.prerender import prerender_static_pages
from pipeline.seo import generate_from_existing_dataset, verify_sitemap_and_static_outputs


def main() -> int:
    public_dir = ROOT_DIR / "public"
    mps_path = public_dir / "data" / "mps.json"
    meth_path = public_dir / "data" / "methodology.json"
    cfg_path = ROOT_DIR / "config.json"
    if meth_path.exists() and cfg_path.exists():
        cfg_doc = json.loads(cfg_path.read_text(encoding="utf-8"))
        meth_doc = json.loads(meth_path.read_text(encoding="utf-8"))
        featured_cfg = (cfg_doc.get("featured_officeholders") or {}).get("members")
        if featured_cfg:
            meth_doc["featured_officeholders"] = featured_cfg
            meth_path.write_text(json.dumps(meth_doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    mps_doc = json.loads(mps_path.read_text(encoding="utf-8"))

    api_stats = write_v1_api_and_slugs(
        mps_doc,
        public_dir=public_dir,
        slug_map_out_path=ROOT_DIR / "src" / "slug_map.json",
    )
    seo_stats = generate_from_existing_dataset(mps_path, public_dir)
    og_stats = generate_og_pngs(mps_doc, public_dir=public_dir)
    pre_stats = prerender_static_pages(public_dir=public_dir, mps_json_path=mps_path)
    verified_urls = verify_sitemap_and_static_outputs(public_dir)
    budget = check_static_file_budget(public_dir)

    print(
        f"Static build complete: sitemap_urls={seo_stats['urls']} (verified={verified_urls}), "
        f"api_files={api_stats['api_files_written']}, "
        f"mp_pages={pre_stats['mp_pages_written']} "
        f"(avg={pre_stats['mp_page_avg_bytes']}B, max={pre_stats['mp_page_max_bytes']}B), "
        f"directory_pages={pre_stats['directory_pages_written']}, "
        f"mp_rss={seo_stats['rss_feeds']}, party_rss={seo_stats['party_feeds']}, "
        f"og_rendered={og_stats['renderedCount']}, og_skipped={og_stats['skippedCount']}, "
        f"total_static_files={budget['total_files']}/{budget['ceiling']} ({budget['total_mb']} MiB), "
        f"last_sync={pre_stats['last_sync']}, next_sync={pre_stats['next_sync']}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
