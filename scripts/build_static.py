"""Build static pre-rendered HTML pages (index.html + methodology.html) and SEO/RSS artifacts."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from pipeline.prerender import prerender_static_pages
from pipeline.seo import generate_from_existing_dataset


def main() -> int:
    public_dir = ROOT_DIR / "public"
    mps_path = public_dir / "data" / "mps.json"
    seo_stats = generate_from_existing_dataset(mps_path, public_dir)
    pre_stats = prerender_static_pages(public_dir=public_dir, mps_json_path=mps_path)
    print(
        f"Static build complete: sitemap_urls={seo_stats['urls']}, "
        f"rss_feeds={seo_stats['rss_feeds']}, "
        f"last_sync={pre_stats['last_sync']}, next_sync={pre_stats['next_sync']}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
