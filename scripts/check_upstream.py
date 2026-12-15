"""Lightweight upstream release marker probe for MPCheckUK (stdlib-only).

Checks IPSA CSV headers (HEAD / 1-byte Range) and single-record UK Parliament API
endpoints to detect upstream data changes in ~2-5 seconds before running full ingestion.
Stores the last-seen fingerprint in data/upstream_state.json.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_STATE_PATH = ROOT_DIR / "data" / "upstream_state.json"
DEFAULT_CONFIG_PATH = ROOT_DIR / "config.json"
USER_AGENT = "MPCheckUK-UpstreamProbe/1.0 (+https://mpcheck.uk)"


def _http_head_or_range(url: str, timeout: int = 15) -> dict[str, Any]:
    """Probe a static CSV/file URL with HEAD, falling back to 1-byte Range GET."""
    for method, extra_headers in (("HEAD", {}), ("GET", {"Range": "bytes=0-0"})):
        req = urllib.request.Request(
            url,
            headers={"User-Agent": USER_AGENT, **extra_headers},
            method=method,
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                hdrs = {k.lower(): v for k, v in resp.headers.items()}
                content_range = hdrs.get("content-range", "")
                total_len = hdrs.get("content-length")
                if "/" in content_range:
                    total_len = content_range.split("/")[-1].strip()
                return {
                    "status": resp.status,
                    "etag": hdrs.get("etag", ""),
                    "last_modified": hdrs.get("last-modified", ""),
                    "content_length": total_len or "",
                }
        except urllib.error.HTTPError as exc:
            if method == "HEAD" and exc.code in (403, 405, 501):
                continue
            raise RuntimeError(f"HTTP {exc.code} probing {url}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise RuntimeError(f"Network error probing {url}: {exc}") from exc
    raise RuntimeError(f"Failed to probe {url}")


def _http_get_json(url: str, timeout: int = 15) -> Any:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"HTTP {exc.code} probing {url}") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Failed JSON probe {url}: {exc}") from exc


def collect_upstream_markers(
    cfg: dict[str, Any],
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Collect lightweight upstream release markers across all 6 official sources."""
    now = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    sources = cfg["sources"]
    years_cfg = cfg["financial_years"]["multi_year_codes"]

    # 1. IPSA CSVs (HEAD / Range per year & dataset)
    ipsa_markers: dict[str, Any] = {}
    for y_info in years_cfg:
        ycode = y_info["code"]
        ylabel = y_info["label"]
        indiv_url = sources["ipsa_individual_costs"].format(year_code=ycode)
        ipsa_markers[f"{ylabel}:individual"] = _http_head_or_range(indiv_url)
        if y_info.get("has_total_spend"):
            ts_url = sources["ipsa_total_spend"].format(year_code=ycode)
            ipsa_markers[f"{ylabel}:totalSpend"] = _http_head_or_range(ts_url)
    other_url = sources["ipsa_other_info"].format(year_code=cfg["financial_years"]["primary_comparison_code"])
    ipsa_markers["primary:otherInfo"] = _http_head_or_range(other_url)

    # 2. Register of Members' Financial Interests
    interests_doc = _http_get_json(f"{sources['interests_api']}?Take=1&Skip=0&ExpandChildInterests=False")
    top_int = (interests_doc.get("items") or [{}])[0]
    interests_marker = {
        "total_results": int(interests_doc.get("totalResults") or 0),
        "top_id": top_int.get("id"),
        "top_last_updated": top_int.get("lastUpdatedDate") or top_int.get("registrationDate") or "",
    }

    # 3. Commons Votes
    votes_list = _http_get_json(f"{sources['commons_votes_api']}?queryParameters.skip=0&queryParameters.take=1")
    top_div = votes_list[0] if isinstance(votes_list, list) and votes_list else {}
    votes_marker = {
        "latest_division_id": top_div.get("DivisionId"),
        "latest_date": str(top_div.get("Date") or "")[:10],
    }

    # 4. Written Questions
    wq_doc = _http_get_json("https://questions-statements-api.parliament.uk/api/writtenquestions/questions?take=1")
    top_wq = ((wq_doc.get("results") or [{}])[0]).get("value") or {}
    wq_marker = {
        "total_results": int(wq_doc.get("totalResults") or 0),
        "top_id": top_wq.get("id"),
        "top_date_tabled": str(top_wq.get("dateTabled") or "")[:10],
        "top_date_answered": str(top_wq.get("dateAnswered") or "")[:10],
    }

    # 5. Select Committees
    comm_doc = _http_get_json("https://committees-api.parliament.uk/api/Committees?Take=1")
    top_comm = (comm_doc.get("items") or [{}])[0]
    committees_marker = {
        "total_results": int(comm_doc.get("totalResults") or 0),
        "top_id": top_comm.get("id"),
    }

    # 6. Members & Contacts (plus weekly Monday refresh bucket for /Contact)
    mem_doc = _http_get_json(f"{sources['members_api_search']}?House=1&IsCurrentMember=true&take=1")
    top_mem = ((mem_doc.get("items") or [{}])[0]).get("value") or {}
    mem_ship = top_mem.get("latestHouseMembership") or {}
    members_marker = {
        "total_results": int(mem_doc.get("totalResults") or 0),
        "top_id": top_mem.get("id"),
        "top_membership_start": str(mem_ship.get("membershipStartDate") or "")[:10],
    }

    is_monday = now.weekday() == 0
    contact_week_bucket = now.strftime("%G-W%V") if is_monday else None

    markers = {
        "ipsa": ipsa_markers,
        "interests": interests_marker,
        "votes": votes_marker,
        "written_questions": wq_marker,
        "committees": committees_marker,
        "members": members_marker,
        "weekly_contact_bucket": now.strftime("%G-W%V") if is_monday else "",
    }
    canonical = json.dumps(markers, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    overall_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    return {
        "checked_at": now.isoformat(),
        "is_monday_contact_refresh": is_monday,
        "contact_week_bucket": contact_week_bucket,
        "overall_hash": overall_hash,
        "markers": markers,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check upstream UK Parliament & IPSA markers for changes.")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH)
    parser.add_argument("--state", type=Path, default=DEFAULT_STATE_PATH)
    parser.add_argument("--dry-run", action="store_true", help="Print probe result without writing state file.")
    parser.add_argument("--force", action="store_true", help="Force changed=true regardless of hash.")
    args = parser.parse_args(argv)

    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    probe = collect_upstream_markers(cfg)

    prev_state: dict[str, Any] = {}
    if args.state.exists():
        prev_state = json.loads(args.state.read_text(encoding="utf-8"))

    prev_hash = prev_state.get("overall_hash")
    prev_markers = prev_state.get("markers") or {}
    cur_markers = probe["markers"]

    core_changed = (
        args.force
        or prev_hash is None
        or prev_markers.get("ipsa") != cur_markers.get("ipsa")
        or prev_markers.get("interests") != cur_markers.get("interests")
        or prev_markers.get("members") != cur_markers.get("members")
    )
    activity_changed = (
        args.force
        or prev_hash is None
        or prev_markers.get("votes") != cur_markers.get("votes")
        or prev_markers.get("written_questions") != cur_markers.get("written_questions")
        or prev_markers.get("committees") != cur_markers.get("committees")
    )
    contacts_refresh = bool(args.force or probe["is_monday_contact_refresh"] or prev_markers.get("members") != cur_markers.get("members"))
    changed = bool(args.force or prev_hash != probe["overall_hash"])

    new_state = {
        "last_checked_at": probe["checked_at"],
        "last_changed_at": probe["checked_at"] if changed else prev_state.get("last_changed_at"),
        "overall_hash": probe["overall_hash"],
        "markers": cur_markers,
    }

    if changed and not args.dry_run:
        args.state.parent.mkdir(parents=True, exist_ok=True)
        args.state.write_text(json.dumps(new_state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a", encoding="utf-8") as fh:
            fh.write(f"changed={'true' if changed else 'false'}\n")
            fh.write(f"core_changed={'true' if core_changed else 'false'}\n")
            fh.write(f"activity_changed={'true' if activity_changed else 'false'}\n")
            fh.write(f"contacts_refresh={'true' if contacts_refresh else 'false'}\n")
            fh.write(f"overall_hash={probe['overall_hash']}\n")

    print(
        json.dumps(
            {
                "changed": changed,
                "core_changed": core_changed,
                "activity_changed": activity_changed,
                "contacts_refresh": contacts_refresh,
                "is_monday_contact_refresh": probe["is_monday_contact_refresh"],
                "prev_hash": prev_hash,
                "overall_hash": probe["overall_hash"],
                "checked_at": probe["checked_at"],
                "dry_run": args.dry_run,
            },
            indent=2,
        ),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
