"""Fetch & normalise official UK Parliament MP Contact details for all sitting MPs.

Endpoint:
  https://members-api.parliament.uk/api/Members/{id}/Contact

Updates:
  - mp["contact"] on each MP record in public/data/mps.json
  - public/data/seo-index.json & public/sitemap.xml via pipeline.seo
"""

from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from pipeline.config import load_config
from pipeline.seo import generate_from_existing_dataset
from pipeline.sources import _fetch_member_contact, parse_member_contacts

PUBLIC_DIR = ROOT_DIR / "public"
MPS_JSON_PATH = PUBLIC_DIR / "data" / "mps.json"


def main() -> int:
    t0 = time.time()
    cfg = load_config()
    base_url = cfg["sources"]["members_api_base"]
    doc = json.loads(MPS_JSON_PATH.read_text(encoding="utf-8"))
    mps = doc.get("mps") or []
    member_ids = [int(m["member_id"]) for m in mps]

    print(f"Fetching official Parliament Contact records for {len(member_ids)} MPs...", flush=True)
    contacts_by_id = {}
    with ThreadPoolExecutor(max_workers=12) as pool:
        futs = [pool.submit(_fetch_member_contact, mid, base_url) for mid in member_ids]
        for idx, fut in enumerate(as_completed(futs), 1):
            mid, contact = fut.result()
            contacts_by_id[mid] = contact
            if idx % 100 == 0 or idx == len(member_ids):
                print(f"  [{idx}/{len(member_ids)}] contacts fetched", flush=True)

    with_email = 0
    with_phone = 0
    with_addr = 0
    with_web = 0
    with_social = 0

    for mp in mps:
        mid = int(mp["member_id"])
        con = contacts_by_id.get(mid) or parse_member_contacts(None)
        mp["contact"] = con
        if con.get("parliamentary_email"):
            with_email += 1
        if con.get("constituency_phone"):
            with_phone += 1
        if con.get("constituency_address"):
            with_addr += 1
        if con.get("website"):
            with_web += 1
        if con.get("social_links"):
            with_social += 1

    retrieved_at = datetime.now(timezone.utc).isoformat()
    doc.setdefault("metadata", {})["contacts_retrieved_at"] = retrieved_at
    MPS_JSON_PATH.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    seo_stats = generate_from_existing_dataset(MPS_JSON_PATH, PUBLIC_DIR)
    print(
        f"Done in {time.time() - t0:.1f}s! "
        f"Emails={with_email}/{len(mps)}, ConstituencyPhones={with_phone}, "
        f"ConstituencyAddresses={with_addr}, Websites={with_web}, Socials={with_social} | "
        f"seo-index={seo_stats['seo_index_bytes']} bytes",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
