"""Enrich public/data/mps.json with v2.4 Constituency Context (GSS, electorate, area, density)
and generate all 650 stateless RSS 2.0 feeds at public/mp/{id}/feed.xml.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from pipeline.config import load_config
from pipeline.seo import generate_from_existing_dataset
from pipeline.sources import SnapshotRecorder, fetch_constituency_context

PUBLIC_DIR = ROOT_DIR / "public"
MPS_JSON_PATH = PUBLIC_DIR / "data" / "mps.json"


def main() -> int:
    t0 = time.time()
    cfg = load_config()
    doc = json.loads(MPS_JSON_PATH.read_text(encoding="utf-8"))
    mps = doc.get("mps") or []

    snap = SnapshotRecorder(enabled=False)
    ctx_by_mid, used_fallback = fetch_constituency_context(mps, cfg, snap, offline=False)

    missing = []
    for mp in mps:
        mid = int(mp["member_id"])
        ctx = ctx_by_mid.get(mid)
        if not ctx:
            missing.append((mid, mp.get("constituency")))
            continue
        mp["gssCode"] = ctx["gssCode"]
        mp["electorate"] = ctx["electorate"]
        mp["areaKm2"] = ctx["areaKm2"]
        mp["electorDensityKm2"] = ctx["electorDensityKm2"]

    if missing:
        print(f"ERROR: {len(missing)} constituencies failed to resolve: {missing}", file=sys.stderr)
        return 1

    MPS_JSON_PATH.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    seo_rss_stats = generate_from_existing_dataset(MPS_JSON_PATH, PUBLIC_DIR)

    print(
        f"v2.4 enrichment complete in {time.time() - t0:.1f}s! "
        f"Resolved {len(ctx_by_mid)}/{len(mps)} constituencies (fallback={used_fallback}) | "
        f"RSS feeds={seo_rss_stats['rss_feeds']} | seo-index={seo_rss_stats['seo_index_bytes']} bytes",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
