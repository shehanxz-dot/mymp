"""Official data fetchers with raw snapshot archiving and strict Member ID keys."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import logging
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import DEFAULT_SNAPSHOTS_DIR, HTTP_TIMEOUT_SECONDS, USER_AGENT, load_config
from .sample_data import CONSTITUENCY_COORDS_FALLBACK, SAMPLE_INTERESTS, SAMPLE_IPSA_EXPENSES, SAMPLE_MPS

logger = logging.getLogger(__name__)

_GBP_RE = re.compile(r"(-?(?:£|GBP\s*)?[0-9][0-9,]*(?:\.[0-9]{1,2})?)", re.IGNORECASE)
_UK_DATE_RE = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")


def parse_gbp_amount(value: Any) -> float:
    """Parse a currency string or number into a rounded float (0.0 on N/A or empty)."""
    if value is None:
        return 0.0
    if isinstance(value, (int, float)):
        return round(float(value), 2)
    text = str(value).strip()
    if not text or text.upper() in ("N/A", "NONE", "-"):
        return 0.0
    cleaned = text.replace("£", "").replace(",", "").replace("GBP", "").strip()
    try:
        return round(float(cleaned), 2)
    except ValueError:
        match = _GBP_RE.search(text)
        if match:
            try:
                return round(float(match.group(1).replace("£", "").replace(",", "").replace("GBP", "").strip()), 2)
            except ValueError:
                return 0.0
        return 0.0


def normalize_date_iso(raw_date: str | None) -> str:
    """Normalize DD/MM/YYYY or ISO datetime strings to YYYY-MM-DD."""
    text = (raw_date or "").strip()
    if not text:
        return ""
    m = _UK_DATE_RE.match(text)
    if m:
        day, month, year = m.groups()
        return f"{year}-{month}-{day}"
    return text[:10]


class SnapshotRecorder:
    """Persist raw downloaded source payloads with build timestamp and licence provenance."""

    def __init__(
        self,
        snapshots_dir: Path = DEFAULT_SNAPSHOTS_DIR,
        enabled: bool = True,
        run_timestamp: str | None = None,
    ) -> None:
        self.enabled = enabled
        self.retrieval_iso = run_timestamp or datetime.now(timezone.utc).isoformat()
        slug = self.retrieval_iso.replace(":", "-").replace("+00:00", "Z").split(".")[0] + "Z"
        self.run_dir = snapshots_dir / slug
        self.records: list[dict[str, Any]] = []
        if self.enabled:
            self.run_dir.mkdir(parents=True, exist_ok=True)

    def record_bytes(
        self,
        filename: str,
        raw_bytes: bytes,
        source_name: str,
        source_url: str,
        financial_year: str,
        licence: str,
    ) -> dict[str, Any]:
        digest = hashlib.sha256(raw_bytes).hexdigest()
        rel_path = filename
        if self.enabled:
            target = self.run_dir / filename
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw_bytes)
        entry = {
            "source_name": source_name,
            "source_url": source_url,
            "financial_year": financial_year,
            "retrieved_at": self.retrieval_iso,
            "licence": licence,
            "snapshot_file": rel_path if self.enabled else None,
            "sha256": digest,
            "byte_size": len(raw_bytes),
        }
        self.records.append(entry)
        return entry

    def record_json(
        self,
        filename: str,
        obj: Any,
        source_name: str,
        source_url: str,
        financial_year: str,
        licence: str,
    ) -> dict[str, Any]:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        return self.record_bytes(filename, raw, source_name, source_url, financial_year, licence)

    def write_manifest(self) -> Path | None:
        if not self.enabled:
            return None
        manifest_path = self.run_dir / "manifest.json"
        manifest = {
            "retrieved_at": self.retrieval_iso,
            "artifact_count": len(self.records),
            "artifacts": self.records,
        }
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        return manifest_path


def _http_get_bytes(url: str, timeout: int = HTTP_TIMEOUT_SECONDS, retries: int = 3) -> bytes:
    last_exc: Exception | None = None
    for attempt in range(retries):
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/json, text/csv, text/html;q=0.9, */*;q=0.8",
            },
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            last_exc = exc
            if exc.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                time.sleep(0.6 * (2**attempt))
                continue
            raise
        except (urllib.error.URLError, TimeoutError) as exc:
            last_exc = exc
            if attempt < retries - 1:
                time.sleep(0.6 * (2**attempt))
                continue
            raise
    assert last_exc is not None
    raise last_exc


def _http_get_json(url: str, timeout: int = HTTP_TIMEOUT_SECONDS) -> Any:
    return json.loads(_http_get_bytes(url, timeout=timeout).decode("utf-8"))


def _http_post_json(url: str, payload: dict[str, Any], timeout: int = HTTP_TIMEOUT_SECONDS) -> Any:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "User-Agent": USER_AGENT,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _parse_member_entry(entry: dict[str, Any], base_url: str) -> dict[str, Any] | None:
    val = entry.get("value") or {}
    member_id = val.get("id")
    if not member_id:
        return None
    party = val.get("latestParty") or {}
    house_mem = val.get("latestHouseMembership") or {}
    constituency = house_mem.get("membershipFrom") or "Unknown"
    return {
        "member_id": int(member_id),
        "name": val.get("nameDisplayAs") or f"MP #{member_id}",
        "name_list_as": val.get("nameListAs") or "",
        "party": party.get("name") or "Independent",
        "party_abbreviation": party.get("abbreviation") or "",
        "constituency": constituency,
        "constituency_id": house_mem.get("membershipFromId"),
        "membership_start_date": normalize_date_iso(house_mem.get("membershipStartDate")),
        "membership_end_date": normalize_date_iso(house_mem.get("membershipEndDate")),
        "thumbnail_url": val.get("thumbnailUrl") or f"{base_url}/{member_id}/Thumbnail",
        "profile_url": f"https://members.parliament.uk/member/{member_id}/contact",
    }


def _fetch_member_biography(member_id: int, base_url: str) -> tuple[int, dict[str, Any]]:
    try:
        data = _http_get_json(f"{base_url}/{member_id}/Biography", timeout=20)
        return member_id, data.get("value") or {}
    except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError):
        return member_id, {}


def normalize_contact_platform(raw_type: Any) -> str:
    """Normalise UK Parliament Contact API platform names (mapping Twitter variants to 'X (Twitter)')."""
    label = str(raw_type or "").strip()
    if not label:
        return "Website"
    low = label.lower()
    if low in ("twitter", "x", "x (formerly twitter)", "x (twitter)") or "twitter" in low:
        return "X (Twitter)"
    return label


def normalize_contact_url(raw_url: Any, platform: str = "") -> str | None:
    """Normalise website/social URLs by prepending https:// when neither http:// nor https:// is present."""
    if raw_url is None:
        return None
    val = str(raw_url).strip()
    if not val:
        return None
    # Handle bare @handle entries on X/Twitter
    if val.startswith("@") and " " not in val and normalize_contact_platform(platform) == "X (Twitter)":
        handle = val.lstrip("@").strip()
        return f"https://x.com/{handle}" if handle else None
    # Reject values with whitespace or obvious non-URLs (unless they look like domain/path)
    if any(ch.isspace() for ch in val):
        val = val.split()[0].strip()
    low = val.lower()
    if low.startswith(("mailto:", "tel:", "javascript:")):
        return None
    if low.startswith(("http://", "https://")):
        return val
    cleaned = val.lstrip("/")
    if cleaned.startswith("://"):
        cleaned = cleaned[3:]
    if "." not in cleaned:
        # Bare username on X/Twitter without @
        if normalize_contact_platform(platform) == "X (Twitter)" and re.match(r"^[A-Za-z0-9_]{1,30}$", cleaned):
            return f"https://x.com/{cleaned}"
        return None
    return f"https://{cleaned}"


def _clean_contact_str(val: Any) -> str | None:
    if val is None:
        return None
    s = re.sub(r"\s+", " ", str(val)).strip()
    return s if s else None


def parse_member_contacts(raw_entries: Any) -> dict[str, Any]:
    """Extract & normalise parliamentary email, constituency phone/address, website, and social links."""
    empty: dict[str, Any] = {
        "parliamentary_email": None,
        "constituency_phone": None,
        "constituency_address": None,
        "website": None,
        "social_links": [],
    }
    if not isinstance(raw_entries, list):
        return empty

    parl_email: str | None = None
    fallback_email: str | None = None
    const_phone: str | None = None
    const_address: str | None = None
    website: str | None = None
    social_links: list[dict[str, str]] = []
    seen_urls: set[str] = set()

    for entry in raw_entries:
        if not isinstance(entry, dict):
            continue
        raw_type = str(entry.get("type") or entry.get("typeDescription") or "").strip()
        low_type = raw_type.lower()
        is_web = bool(entry.get("isWebAddress"))
        is_pref = bool(entry.get("isPreferred"))

        if is_web or low_type in (
            "website",
            "twitter",
            "x (formerly twitter)",
            "x",
            "bluesky",
            "facebook",
            "instagram",
            "linkedin",
            "youtube",
            "tiktok",
            "threads",
            "mastodon",
        ):
            raw_link = entry.get("website") or entry.get("line1") or entry.get("line2")
            platform = normalize_contact_platform(raw_type)
            norm_url = normalize_contact_url(raw_link, platform=platform)
            if not norm_url:
                continue
            if "website" in low_type or entry.get("typeId") == 6:
                if website is None or is_pref:
                    website = norm_url
                elif norm_url.lower() not in seen_urls:
                    seen_urls.add(norm_url.lower())
                    social_links.append({"platform": "Official Website", "url": norm_url})
            else:
                key = norm_url.lower()
                if key not in seen_urls:
                    seen_urls.add(key)
                    social_links.append({"platform": platform, "url": norm_url})
            continue

        # Office / postal / email / phone contact record
        email_val = _clean_contact_str(entry.get("email"))
        if email_val and "@" in email_val and " " not in email_val:
            if "parliamentary" in low_type or entry.get("typeId") == 1:
                if parl_email is None or is_pref:
                    parl_email = email_val
            elif fallback_email is None:
                fallback_email = email_val

        # Inline website field on an office entry, if present
        office_web = normalize_contact_url(entry.get("website"), platform="Website")
        if office_web and website is None:
            website = office_web

        if "constituency" in low_type or entry.get("typeId") == 4:
            phone_val = _clean_contact_str(entry.get("phone"))
            if phone_val and phone_val.lower() not in ("n/a", "none", "-"):
                if const_phone is None or is_pref:
                    const_phone = phone_val

            addr_parts: list[str] = []
            for field in ("line1", "line2", "line3", "line4", "line5", "postcode"):
                part = _clean_contact_str(entry.get(field))
                if part and (not addr_parts or addr_parts[-1].lower() != part.lower()):
                    addr_parts.append(part)
            if addr_parts and (const_address is None or is_pref):
                const_address = ", ".join(addr_parts)

    if website:
        social_links = [s for s in social_links if s["url"].lower() != website.lower()]

    return {
        "parliamentary_email": parl_email or fallback_email,
        "constituency_phone": const_phone,
        "constituency_address": const_address,
        "website": website,
        "social_links": social_links,
    }


def _fetch_member_contact(member_id: int, base_url: str) -> tuple[int, dict[str, Any]]:
    try:
        data = _http_get_json(f"{base_url}/{member_id}/Contact", timeout=20)
        return member_id, parse_member_contacts(data.get("value"))
    except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError, OSError):
        return member_id, parse_member_contacts(None)


def _extract_biography_context(bio: dict[str, Any], cfg: dict[str, Any]) -> dict[str, Any]:
    """Extract ministerial status, tenure, boundary changes, and committee memberships."""
    gov_posts = bio.get("governmentPosts") or []
    opp_posts = bio.get("oppositionPosts") or []
    other_posts = bio.get("otherPosts") or []
    committees = bio.get("committeeMemberships") or []
    representations = bio.get("representations") or []
    house_memberships = bio.get("houseMemberships") or []

    active_gov = [
        {
            "name": p.get("name"),
            "department": p.get("additionalInfo"),
            "start_date": normalize_date_iso(p.get("startDate")),
            "end_date": normalize_date_iso(p.get("endDate")) or None,
        }
        for p in gov_posts
        if p.get("name")
    ]
    active_opp = [
        {
            "name": p.get("name"),
            "department": p.get("additionalInfo"),
            "start_date": normalize_date_iso(p.get("startDate")),
            "end_date": normalize_date_iso(p.get("endDate")) or None,
        }
        for p in opp_posts
        if p.get("name")
    ]
    committee_list = [
        {
            "committee_id": c.get("id"),
            "name": c.get("name"),
            "start_date": normalize_date_iso(c.get("startDate")),
            "end_date": normalize_date_iso(c.get("endDate")) or None,
            "is_current": c.get("endDate") is None,
            "source_url": f"https://committees.parliament.uk/committee/{c.get('id')}/" if c.get("id") else None,
        }
        for c in committees
        if c.get("name")
    ]
    chair_keywords = tuple(cfg["edge_cases"]["chair_post_keywords"])
    is_chair_or_deputy = any(
        any(kw in str(p.get("name") or "").lower() for kw in chair_keywords)
        for p in other_posts + gov_posts
    )

    # Earliest Commons start date for tenure
    commons_starts = [
        normalize_date_iso(h.get("startDate"))
        for h in house_memberships
        if h.get("house") == 1 and h.get("startDate")
    ]
    earliest_commons_start = min(commons_starts) if commons_starts else ""

    # Representations & 2024 constituency/boundary change check
    rep_list = [
        {
            "constituency": r.get("name"),
            "constituency_id": r.get("id"),
            "start_date": normalize_date_iso(r.get("startDate")),
            "end_date": normalize_date_iso(r.get("endDate")) or None,
        }
        for r in representations
        if r.get("name")
    ]
    # Boundary/constituency change if multiple distinct constituency IDs or names since 2023
    distinct_const_ids = {r["constituency_id"] for r in rep_list if r.get("constituency_id")}
    distinct_const_names = {r["constituency"] for r in rep_list if r.get("constituency")}
    constituency_changed_recently = len(distinct_const_ids) > 1 or len(distinct_const_names) > 1

    # Current ministerial status (either currently in post or held post during 2025-26)
    fy_start = cfg["financial_years"]["primary_year_start"]
    fy_end = cfg["financial_years"]["primary_year_end"]
    ministerial_in_primary_fy = any(
        (p["start_date"] <= fy_end) and (p["end_date"] is None or p["end_date"] >= fy_start)
        for p in active_gov
    )

    return {
        "earliest_commons_start_date": earliest_commons_start,
        "government_posts": active_gov,
        "opposition_posts": active_opp,
        "is_minister": ministerial_in_primary_fy,
        "is_chair_or_deputy": is_chair_or_deputy,
        "committee_memberships": committee_list,
        "representations": rep_list,
        "constituency_changed_2024": constituency_changed_recently,
    }


def fetch_parliament_members(
    cfg: dict[str, Any],
    snapshot: SnapshotRecorder,
    limit: int | None = None,
    offline: bool = False,
) -> tuple[list[dict[str, Any]], bool]:
    """Fetch active House of Commons MPs + Biography metadata keyed strictly by member_id."""
    search_url = cfg["sources"]["members_api_search"]
    base_url = cfg["sources"]["members_api_base"]
    licence = cfg["licences"]["parliament"]["name"]

    if offline:
        members = []
        for m in (SAMPLE_MPS[:limit] if limit else SAMPLE_MPS):
            copy_m = dict(m)
            copy_m.setdefault("membership_start_date", "2024-07-04")
            copy_m.setdefault("earliest_commons_start_date", "2019-12-12")
            copy_m.setdefault("government_posts", [])
            copy_m.setdefault("opposition_posts", [])
            copy_m.setdefault("is_minister", False)
            copy_m.setdefault("is_chair_or_deputy", False)
            copy_m.setdefault("committee_memberships", [])
            copy_m.setdefault("representations", [])
            copy_m.setdefault("constituency_changed_2024", False)
            copy_m.setdefault("contact", parse_member_contacts(copy_m.get("raw_contacts")))
            members.append(copy_m)
        return members, True

    take = 20
    try:
        first_q = urllib.parse.urlencode({"House": 1, "IsCurrentMember": "true", "skip": 0, "take": take})
        first_page = _http_get_json(f"{search_url}?{first_q}")
        first_items = first_page.get("items") or []
        if not first_items:
            raise ValueError("Parliament Members API returned 0 active Commons members")

        total_results = int(first_page.get("totalResults") or len(first_items))
        target_total = min(limit, total_results) if limit else total_results

        pages_by_skip: dict[int, list[dict[str, Any]]] = {0: first_items}
        remaining_skips = list(range(take, target_total, take))
        if remaining_skips:
            def _fetch_page(skip_val: int) -> tuple[int, list[dict[str, Any]]]:
                q = urllib.parse.urlencode({"House": 1, "IsCurrentMember": "true", "skip": skip_val, "take": take})
                return skip_val, (_http_get_json(f"{search_url}?{q}").get("items") or [])

            with ThreadPoolExecutor(max_workers=8) as pool:
                for fut in as_completed([pool.submit(_fetch_page, s) for s in remaining_skips]):
                    s, items = fut.result()
                    pages_by_skip[s] = items

        members: list[dict[str, Any]] = []
        for s in sorted(pages_by_skip):
            for entry in pages_by_skip[s]:
                parsed = _parse_member_entry(entry, base_url=base_url)
                if parsed:
                    members.append(parsed)
                    if limit and len(members) >= limit:
                        break
            if limit and len(members) >= limit:
                break

        # Fetch Biography & Contact details for every MP strictly by member_id (gentle concurrency)
        bios_by_id: dict[int, dict[str, Any]] = {}
        contacts_by_id: dict[int, dict[str, Any]] = {}
        with ThreadPoolExecutor(max_workers=6) as pool:
            bio_futs = [pool.submit(_fetch_member_biography, m["member_id"], base_url) for m in members]
            con_futs = [pool.submit(_fetch_member_contact, m["member_id"], base_url) for m in members]
            for fut in as_completed(bio_futs):
                mid, bio = fut.result()
                bios_by_id[mid] = bio
            for fut in as_completed(con_futs):
                mid, con = fut.result()
                contacts_by_id[mid] = con

        for m in members:
            bio_ctx = _extract_biography_context(bios_by_id.get(m["member_id"], {}), cfg)
            m.update(bio_ctx)
            m["contact"] = contacts_by_id.get(m["member_id"]) or parse_member_contacts(None)
            if not m["earliest_commons_start_date"]:
                m["earliest_commons_start_date"] = m["membership_start_date"]

        snapshot.record_json(
            "parliament_members.json",
            {"members": members, "bios_count": len(bios_by_id)},
            source_name="UK Parliament Members API",
            source_url=search_url,
            financial_year="Current Parliament",
            licence=licence,
        )
        return members, False

    except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
        logger.warning("Parliament Members API unavailable (%s); using offline fallback.", exc)
        return fetch_parliament_members(cfg, snapshot, limit=limit, offline=True)


def _geojson_centroid(geometry_obj: dict[str, Any]) -> tuple[float, float] | None:
    gtype = geometry_obj.get("type")
    coords = geometry_obj.get("coordinates")
    if not coords:
        return None
    points: list[tuple[float, float]] = []
    if gtype == "Polygon":
        for ring in coords[:1]:
            for pt in ring:
                if len(pt) >= 2:
                    points.append((float(pt[1]), float(pt[0])))
    elif gtype == "MultiPolygon":
        for poly in coords:
            if poly and poly[0]:
                for pt in poly[0]:
                    if len(pt) >= 2:
                        points.append((float(pt[1]), float(pt[0])))
    if not points:
        return None
    lats = [p[0] for p in points]
    lons = [p[1] for p in points]
    return round((min(lats) + max(lats)) / 2.0, 5), round((min(lons) + max(lons)) / 2.0, 5)


# Explicit fallback alias map for normalised UK constituency name variants -> canonical ONS PCON24CD or normalised name
CONSTITUENCY_NAME_ALIASES: dict[str, str] = {
    "montgomeryshire and glyndwr": "W07000102",
    "ynys mon": "W07000112",
    "na h eileanan an iar": "S14000027",
    "western isles": "S14000027",
    "kingston upon hull east": "E14001313",
    "hull east": "E14001313",
    "kingston upon hull north and cottingham": "E14001314",
    "hull north and cottingham": "E14001314",
    "kingston upon hull west and haltemprice": "E14001315",
    "hull west and haltemprice": "E14001315",
}


def normalize_constituency_name(name: str | None) -> str:
    """Normalise constituency name (handling accents, ampersands, hyphens, apostrophes, commas, and spacing)."""
    raw = unicodedata.normalize("NFKD", str(name or ""))
    ascii_text = "".join(ch for ch in raw if not unicodedata.combining(ch)).lower()
    ascii_text = ascii_text.replace("&", " and ")
    ascii_text = re.sub(r"['’`]", "", ascii_text)
    ascii_text = re.sub(r"[^a-z0-9]+", " ", ascii_text)
    cleaned = re.sub(r"\s+", " ", ascii_text).strip()
    if cleaned.startswith("the "):
        cleaned = cleaned[4:].strip()
    return cleaned


def parse_constituency_context_csv(csv_text: str) -> dict[str, Any]:
    """Parse ONS / Boundary Commission consolidated constituency CSV (PCON24CD, electorate, area km², density)."""
    by_gss: dict[str, dict[str, Any]] = {}
    by_norm_name: dict[str, str] = {}

    reader = csv.DictReader(io.StringIO(csv_text))
    for row in reader:
        gss = str(row.get("gss_code") or row.get("PCON24CD") or "").strip().upper()
        name = str(row.get("name") or row.get("PCON24NM") or "").strip()
        name_cy = str(row.get("name_cy") or row.get("PCON24NMW") or "").strip()
        if not gss or not name:
            continue
        try:
            elec_raw = float(row.get("electorate") or 0)
            area_raw = float(row.get("area") or row.get("area_km2") or 0)
        except (TypeError, ValueError):
            continue
        if elec_raw <= 0 or area_raw <= 0:
            continue

        electorate = int(round(elec_raw))
        area_km2 = round(area_raw, 2)
        density_km2 = round(electorate / area_raw, 1)

        rec = {
            "gssCode": gss,
            "name": name,
            "electorate": electorate,
            "areaKm2": area_km2,
            "electorDensityKm2": density_km2,
        }
        by_gss[gss] = rec
        by_norm_name[normalize_constituency_name(name)] = gss
        if name_cy:
            by_norm_name[normalize_constituency_name(name_cy)] = gss

    return {"by_gss": by_gss, "by_norm_name": by_norm_name, "by_constituency_id": {}}


def resolve_mp_constituency_context(mp: dict[str, Any], lookup: dict[str, Any]) -> dict[str, Any] | None:
    """Deterministically resolve constituency context:
    1. Official ONS GSS code (PCON24CD) if present
    2. Official UK Parliament constituency_id mapping
    3. Normalised constituency name + explicit alias fallback map
    """
    by_gss: dict[str, dict[str, Any]] = lookup.get("by_gss") or {}
    by_cid: dict[str, str] = lookup.get("by_constituency_id") or {}
    by_norm: dict[str, str] = lookup.get("by_norm_name") or {}

    raw_gss = str(mp.get("gssCode") or mp.get("gss_code") or "").strip().upper()
    if raw_gss and raw_gss in by_gss:
        hit = by_gss[raw_gss]
        return {
            "gssCode": hit["gssCode"],
            "electorate": hit["electorate"],
            "areaKm2": hit["areaKm2"],
            "electorDensityKm2": hit["electorDensityKm2"],
        }

    cid = mp.get("constituency_id")
    if cid is not None and str(cid) in by_cid:
        mapped_gss = by_cid[str(cid)]
        if mapped_gss in by_gss:
            hit = by_gss[mapped_gss]
            return {
                "gssCode": hit["gssCode"],
                "electorate": hit["electorate"],
                "areaKm2": hit["areaKm2"],
                "electorDensityKm2": hit["electorDensityKm2"],
            }

    norm_name = normalize_constituency_name(mp.get("constituency"))
    if norm_name:
        if norm_name in by_norm and by_norm[norm_name] in by_gss:
            hit = by_gss[by_norm[norm_name]]
            return {
                "gssCode": hit["gssCode"],
                "electorate": hit["electorate"],
                "areaKm2": hit["areaKm2"],
                "electorDensityKm2": hit["electorDensityKm2"],
            }
        alias_target = CONSTITUENCY_NAME_ALIASES.get(norm_name)
        if alias_target:
            if alias_target in by_gss:
                hit = by_gss[alias_target]
                return {
                    "gssCode": hit["gssCode"],
                    "electorate": hit["electorate"],
                    "areaKm2": hit["areaKm2"],
                    "electorDensityKm2": hit["electorDensityKm2"],
                }
            if alias_target in by_norm and by_norm[alias_target] in by_gss:
                hit = by_gss[by_norm[alias_target]]
                return {
                    "gssCode": hit["gssCode"],
                    "electorate": hit["electorate"],
                    "areaKm2": hit["areaKm2"],
                    "electorDensityKm2": hit["electorDensityKm2"],
                }

    return None


def fetch_constituency_context(
    mps: list[dict[str, Any]],
    cfg: dict[str, Any],
    snapshot: SnapshotRecorder,
    offline: bool = False,
) -> tuple[dict[int, dict[str, Any]], bool]:
    """Ingest ONS / Boundary Commission constituency context (PCON24CD, electorate, area km², density)."""
    cache_path = DEFAULT_SNAPSHOTS_DIR.parent / "constituency_context_cache.json"
    cached_lookup: dict[str, Any] = {"by_gss": {}, "by_norm_name": {}, "by_constituency_id": {}}
    if cache_path.exists():
        try:
            cached_lookup = json.loads(cache_path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            cached_lookup = {"by_gss": {}, "by_norm_name": {}, "by_constituency_id": {}}

    used_fallback = offline
    lookup = cached_lookup

    if not offline:
        csv_url = cfg.get("sources", {}).get(
            "constituency_context_csv",
            "https://pages.mysociety.org/2025-constituencies/data/parliament_con_2025/latest/parl_constituencies_2025.csv",
        )
        try:
            raw_bytes = _http_get_bytes(csv_url, timeout=25)
            snapshot.record_bytes(
                "parl_constituencies_2025.csv",
                raw_bytes,
                source_name="ONS / UK Boundary Commissions Consolidated Constituency Dataset (2024)",
                source_url=csv_url,
                financial_year="2024 Parliament",
                licence="Open Government Licence v3.0 / ONS",
            )
            parsed = parse_constituency_context_csv(raw_bytes.decode("utf-8-sig", "replace"))
            if len(parsed["by_gss"]) >= 650:
                parsed["by_constituency_id"] = dict(cached_lookup.get("by_constituency_id") or {})
                lookup = parsed
                used_fallback = False
            else:
                used_fallback = True
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
            logger.warning("Constituency context CSV unavailable (%s); using committed cache.", exc)
            used_fallback = True

    resolved_by_member: dict[int, dict[str, Any]] = {}
    cache_dirty = False
    by_cid = lookup.setdefault("by_constituency_id", {})

    for m in mps:
        mid = int(m["member_id"])
        ctx = resolve_mp_constituency_context(m, lookup)
        if ctx:
            resolved_by_member[mid] = ctx
            cid = m.get("constituency_id")
            if cid is not None and by_cid.get(str(cid)) != ctx["gssCode"]:
                by_cid[str(cid)] = ctx["gssCode"]
                cache_dirty = True

    if (not offline) and lookup.get("by_gss") and (cache_dirty or not cache_path.exists()):
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(json.dumps(lookup, indent=2, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass

    return resolved_by_member, used_fallback


def fetch_constituency_coordinates(
    mps: list[dict[str, Any]],
    cfg: dict[str, Any],
    snapshot: SnapshotRecorder,
    offline: bool = False,
) -> tuple[dict[str, dict[str, Any]], bool]:
    """Resolve coordinates for all MP constituencies via Parliament Geometry + Postcodes.io."""
    coords: dict[str, dict[str, Any]] = {
        k: dict(v) for k, v in CONSTITUENCY_COORDS_FALLBACK.items()
    }
    if offline:
        return coords, True

    geom_tpl = cfg["sources"]["constituency_geometry"]
    postcodes_url = cfg["sources"]["postcodes_api"]
    const_id_to_name = {
        int(m["constituency_id"]): m["constituency"]
        for m in mps
        if m.get("constituency_id") and m.get("constituency")
    }

    def _fetch_geom(cid: int) -> tuple[int, tuple[float, float] | None]:
        try:
            data = _http_get_json(geom_tpl.format(constituency_id=cid), timeout=15)
            val = data.get("value")
            if isinstance(val, str):
                val = json.loads(val)
            if isinstance(val, dict):
                return cid, _geojson_centroid(val)
        except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError):
            pass
        return cid, None

    cache_path = DEFAULT_SNAPSHOTS_DIR.parent / "constituency_centroids_cache.json"
    cached_by_cid: dict[str, dict[str, Any]] = {}
    if cache_path.exists():
        try:
            cached_by_cid = json.loads(cache_path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            cached_by_cid = {}

    to_fetch: dict[int, str] = {}
    for cid, cname in const_id_to_name.items():
        hit = cached_by_cid.get(str(cid))
        if hit and hit.get("latitude") is not None:
            existing = coords.get(cname, {})
            coords[cname] = {
                "latitude": hit["latitude"],
                "longitude": hit["longitude"],
                "postcode": hit.get("postcode") or existing.get("postcode"),
            }
        else:
            to_fetch[cid] = cname

    used_fallback = False
    if to_fetch:
        with ThreadPoolExecutor(max_workers=5) as pool:
            for fut in as_completed([pool.submit(_fetch_geom, cid) for cid in to_fetch]):
                cid, centroid = fut.result()
                if centroid is not None:
                    cname = to_fetch[cid]
                    existing = coords.get(cname, {})
                    coords[cname] = {
                        "latitude": centroid[0],
                        "longitude": centroid[1],
                        "postcode": existing.get("postcode"),
                    }
                    cached_by_cid[str(cid)] = {
                        "constituency": cname,
                        "latitude": centroid[0],
                        "longitude": centroid[1],
                        "postcode": existing.get("postcode"),
                    }
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(json.dumps(cached_by_cid, indent=2, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass

    # Bulk reverse-geocode representative postcodes via Postcodes.io
    missing_pc = {
        m["constituency"]: coords[m["constituency"]]
        for m in mps
        if m.get("constituency") in coords and not coords[m["constituency"]].get("postcode")
    }
    geo_items = list(missing_pc.items())
    if geo_items:
        try:
            for i in range(0, len(geo_items), 100):
                batch = geo_items[i : i + 100]
                payload = {
                    "geolocations": [
                        {"longitude": info["longitude"], "latitude": info["latitude"], "radius": 2500, "limit": 1}
                        for _, info in batch
                    ]
                }
                resp = _http_post_json(postcodes_url, payload, timeout=20)
                for (cname, _), row in zip(batch, resp.get("result") or []):
                    hits = row.get("result") or []
                    if hits and hits[0].get("postcode"):
                        coords[cname]["postcode"] = hits[0]["postcode"]
        except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
            logger.warning("Postcodes.io bulk geolocation failed (%s)", exc)
            used_fallback = True

    snapshot.record_json(
        "constituency_coordinates.json",
        coords,
        source_name="UK Parliament Geometry + Postcodes.io",
        source_url=postcodes_url,
        financial_year="Current Boundaries",
        licence=cfg["licences"]["postcodes"]["name"],
    )
    return coords, used_fallback


def fetch_financial_interests(
    cfg: dict[str, Any],
    snapshot: SnapshotRecorder,
    member_ids: list[int] | None = None,
    offline: bool = False,
) -> tuple[list[dict[str, Any]], bool]:
    """Fetch all Register of Members' Financial Interests records keyed by member_id."""
    interests_url = cfg["sources"]["interests_api"]
    licence = cfg["licences"]["parliament"]["name"]

    if offline:
        return list(SAMPLE_INTERESTS), True

    try:
        if member_ids and len(member_ids) <= 25:
            raw_items: list[dict[str, Any]] = []
            for mid in member_ids:
                q = urllib.parse.urlencode({"MemberId": mid, "Take": 100, "ExpandChildInterests": "False"})
                data = _http_get_json(f"{interests_url}?{q}")
                raw_items.extend(data.get("items") or [])
        else:
            first_q = urllib.parse.urlencode({"Take": 100, "Skip": 0, "ExpandChildInterests": "False"})
            first_page = _http_get_json(f"{interests_url}?{first_q}")
            first_items = first_page.get("items") or []
            if not first_items:
                raise ValueError("Financial Interests API returned 0 items")
            total_results = int(first_page.get("totalResults") or len(first_items))
            page_size = max(1, len(first_items))
            pages: dict[int, list[dict[str, Any]]] = {0: first_items}
            remaining_skips = list(range(page_size, total_results, page_size))

            def _fetch_page(s: int) -> tuple[int, list[dict[str, Any]]]:
                q = urllib.parse.urlencode({"Take": 100, "Skip": s, "ExpandChildInterests": "False"})
                return s, (_http_get_json(f"{interests_url}?{q}", timeout=20).get("items") or [])

            if remaining_skips:
                with ThreadPoolExecutor(max_workers=10) as pool:
                    for fut in as_completed([pool.submit(_fetch_page, s) for s in remaining_skips]):
                        s, items = fut.result()
                        pages[s] = items
            raw_items = [it for s in sorted(pages) for it in pages[s]]

        snapshot.record_json(
            "financial_interests_raw.json",
            raw_items,
            source_name="UK Parliament Register of Members' Financial Interests API",
            source_url=interests_url,
            financial_year="Active Register Snapshot",
            licence=licence,
        )
        return raw_items, False

    except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
        logger.warning("Financial Interests API unavailable (%s); using offline fallback.", exc)
        return list(SAMPLE_INTERESTS), True


def _normalize_ipsa_claim_row(raw: dict[str, Any], year_label: str, source_url: str) -> dict[str, Any] | None:
    lowered = {str(k).strip().lower(): (v or "").strip() for k, v in raw.items() if k is not None}

    def pick(*keys: str) -> str:
        for k in keys:
            val = lowered.get(k.lower(), "")
            if val:
                return val
        return ""

    pid_raw = pick("Parliamentary ID", "pID", "Member ID")
    try:
        member_id = int(pid_raw) if pid_raw else None
    except ValueError:
        member_id = None
    if member_id is None:
        return None

    return {
        "member_id": member_id,
        "financial_year": year_label,
        "date": normalize_date_iso(pick("Date", "Date Incurred")),
        "claim_number": pick("Claim Number"),
        "mp_name": pick("MP's Name", "Name"),
        "constituency": pick("Constituency"),
        "ipsa_category": pick("Category"),
        "cost_type": pick("Cost Type", "Expense Type"),
        "short_description": pick("Short Description"),
        "details": pick("Details"),
        "journey_type": pick("Journey Type"),
        "from_location": pick("From"),
        "to_location": pick("To"),
        "travel_mode": pick("Travel"),
        "nights": pick("Nights"),
        "mileage": pick("Mileage"),
        "amount_claimed": parse_gbp_amount(pick("Amount Claimed")),
        "amount_paid": parse_gbp_amount(pick("Amount Paid")),
        "amount_not_paid": parse_gbp_amount(pick("Amount Not Paid")),
        "amount_repaid": parse_gbp_amount(pick("Amount Repaid")),
        "status": pick("Status"),
        "source_url": source_url,
    }


def _parse_total_spend_csv(raw_bytes: bytes, year_label: str, source_url: str) -> dict[int, dict[str, Any]]:
    text = raw_bytes.decode("utf-8-sig", errors="replace")
    if text.lstrip().startswith("<"):
        return {}
    reader = csv.DictReader(io.StringIO(text))
    by_member: dict[int, dict[str, Any]] = {}
    for raw in reader:
        lowered = {str(k).strip().lstrip("\ufeff").lower(): (v or "").strip() for k, v in raw.items() if k is not None}
        pid_raw = lowered.get("pid", "")
        try:
            member_id = int(pid_raw) if pid_raw else None
        except ValueError:
            member_id = None
        if member_id is None:
            continue
        by_member[member_id] = {
            "member_id": member_id,
            "financial_year": year_label,
            "mp_name": lowered.get("mp's name", ""),
            "office_budget_gbp": parse_gbp_amount(lowered.get("office budget")),
            "office_spend_gbp": parse_gbp_amount(lowered.get("office spend")),
            "staffing_budget_gbp": parse_gbp_amount(lowered.get("staffing budget")),
            "staffing_spend_gbp": parse_gbp_amount(lowered.get("staffing spend")),
            "winding_up_budget_gbp": parse_gbp_amount(lowered.get("winding-up budget")),
            "winding_up_spend_gbp": parse_gbp_amount(lowered.get("winding-up spend")),
            "accommodation_budget_gbp": parse_gbp_amount(lowered.get("accommodation budget")),
            "accommodation_spend_gbp": parse_gbp_amount(lowered.get("accommodation spend")),
            "travel_subsistence_spend_gbp": parse_gbp_amount(lowered.get("travel and subsistence (uncapped)")),
            "other_costs_uncapped_gbp": parse_gbp_amount(lowered.get("other costs (uncapped)")),
            "source_url": source_url,
        }
    return by_member


def _parse_other_info_csv(raw_bytes: bytes, year_label: str, source_url: str) -> dict[int, dict[str, Any]]:
    text = raw_bytes.decode("utf-8-sig", errors="replace")
    if text.lstrip().startswith("<"):
        return {}
    reader = csv.DictReader(io.StringIO(text))
    by_member: dict[int, dict[str, Any]] = {}
    for raw in reader:
        lowered = {str(k).strip().lstrip("\ufeff").lower(): (v or "").strip() for k, v in raw.items() if k is not None}
        pid_raw = lowered.get("pid", "")
        try:
            member_id = int(pid_raw) if pid_raw else None
        except ValueError:
            member_id = None
        if member_id is None:
            continue
        reason = lowered.get("reason for additional salary", "")
        if reason.upper() in ("N/A", "NONE", "-"):
            reason = ""
        by_member[member_id] = {
            "member_id": member_id,
            "base_salary_gbp": parse_gbp_amount(lowered.get("basic salary")),
            "additional_salary_gbp": parse_gbp_amount(lowered.get("additional salary")),
            "additional_salary_reason": reason or None,
            "lalp_amount_gbp": parse_gbp_amount(lowered.get("lalp amount")),
            "salary_year": year_label,
            "is_standard_default": False,
            "source_url": source_url,
        }
    return by_member


def fetch_ipsa_multi_year(
    cfg: dict[str, Any],
    snapshot: SnapshotRecorder,
    offline: bool = False,
) -> dict[str, Any]:
    """Fetch multi-year IPSA individual claims, totalSpend releases, and salary data."""
    licence = cfg["licences"]["ipsa"]["name"]
    years_cfg = cfg["financial_years"]["multi_year_codes"]
    indiv_tpl = cfg["sources"]["ipsa_individual_costs"]
    total_tpl = cfg["sources"]["ipsa_total_spend"]
    other_tpl = cfg["sources"]["ipsa_other_info"]

    claims_by_year: dict[str, list[dict[str, Any]]] = {}
    total_spend_by_year: dict[str, dict[int, dict[str, Any]]] = {}
    salaries_by_member: dict[int, dict[str, Any]] = {}
    salary_source_meta: dict[str, Any] = {
        "source_name": "IPSA Individual Financial Data",
        "source_url": cfg["sources"]["ipsa_pay_and_pensions"],
        "financial_year": "2026-27 (Standard Rate)",
        "used_fallback": True,
    }
    year_sources: list[dict[str, Any]] = []

    if offline:
        sample_mid_by_name = {m["name"].lower(): int(m["member_id"]) for m in SAMPLE_MPS}
        offline_rows = []
        for r in SAMPLE_IPSA_EXPENSES:
            mid = sample_mid_by_name.get(r["MP's Name"].lower())
            if mid is None:
                continue
            raw_cat = r["Category"]
            mapped_cat = {
                "Travel": "MP Travel",
                "Accommodation": "Accommodation",
                "Subsistence": "MP Travel",
                "Office Costs": "Office Costs",
                "Staffing": "Staffing",
            }.get(raw_cat, raw_cat)
            offline_rows.append(
                {
                    "member_id": mid,
                    "financial_year": "2025-26",
                    "date": r["Date"],
                    "claim_number": "",
                    "mp_name": r["MP's Name"],
                    "constituency": r["Constituency"],
                    "ipsa_category": mapped_cat,
                    "cost_type": r["Expense Type"],
                    "short_description": r["Short Description"],
                    "details": r["Details"],
                    "amount_claimed": parse_gbp_amount(r["Amount Claimed"]),
                    "amount_paid": parse_gbp_amount(r["Amount Paid"]),
                    "amount_not_paid": 0.0,
                    "amount_repaid": 0.0,
                    "status": "Paid",
                    "source_url": r["Source URL"],
                }
            )
        claims_by_year["2025-26"] = offline_rows
        return {
            "claims_by_year": claims_by_year,
            "total_spend_by_year": total_spend_by_year,
            "salaries_by_member": salaries_by_member,
            "salary_source_meta": salary_source_meta,
            "year_sources": year_sources,
            "used_fallback": True,
        }

    # Fetch each configured financial year
    for y_info in years_cfg:
        ycode = y_info["code"]
        ylabel = y_info["label"]
        indiv_url = indiv_tpl.format(year_code=ycode)
        try:
            raw_bytes = _http_get_bytes(indiv_url, timeout=45)
            text = raw_bytes.decode("utf-8-sig", errors="replace")
            if text.lstrip().startswith("<"):
                raise ValueError("HTML response instead of CSV")
            snapshot.record_bytes(
                f"ipsa_individual_{ycode}.csv",
                raw_bytes,
                source_name="IPSA Individual Business Costs",
                source_url=indiv_url,
                financial_year=ylabel,
                licence=licence,
            )
            reader = csv.DictReader(io.StringIO(text))
            parsed_rows = []
            for r in reader:
                norm = _normalize_ipsa_claim_row(r, year_label=ylabel, source_url=indiv_url)
                if norm:
                    parsed_rows.append(norm)
            claims_by_year[ylabel] = parsed_rows
            year_sources.append(
                {
                    "financial_year": ylabel,
                    "dataset": "individualBusinessCosts",
                    "source_url": indiv_url,
                    "row_count": len(parsed_rows),
                    "is_complete": y_info["is_complete"],
                }
            )
        except (urllib.error.URLError, TimeoutError, ValueError, csv.Error) as exc:
            logger.warning("IPSA individualBusinessCosts %s unavailable (%s)", ylabel, exc)

        if y_info.get("has_total_spend"):
            ts_url = total_tpl.format(year_code=ycode)
            try:
                ts_bytes = _http_get_bytes(ts_url, timeout=30)
                parsed_ts = _parse_total_spend_csv(ts_bytes, year_label=ylabel, source_url=ts_url)
                if parsed_ts:
                    snapshot.record_bytes(
                        f"ipsa_total_spend_{ycode}.csv",
                        ts_bytes,
                        source_name="IPSA Annual Total Spend",
                        source_url=ts_url,
                        financial_year=ylabel,
                        licence=licence,
                    )
                    total_spend_by_year[ylabel] = parsed_ts
                    year_sources.append(
                        {
                            "financial_year": ylabel,
                            "dataset": "totalSpend",
                            "source_url": ts_url,
                            "row_count": len(parsed_ts),
                            "is_complete": y_info["is_complete"],
                        }
                    )
            except (urllib.error.URLError, TimeoutError, ValueError, csv.Error) as exc:
                logger.warning("IPSA totalSpend %s unavailable (%s)", ylabel, exc)

    # Fetch latest available otherInfo (salary) CSV, newest year first
    for y_info in reversed(years_cfg):
        ycode = y_info["code"]
        ylabel = y_info["label"]
        other_url = other_tpl.format(year_code=ycode)
        try:
            other_bytes = _http_get_bytes(other_url, timeout=30)
            parsed_sal = _parse_other_info_csv(other_bytes, year_label=ylabel, source_url=other_url)
            if parsed_sal:
                snapshot.record_bytes(
                    f"ipsa_other_info_{ycode}.csv",
                    other_bytes,
                    source_name="IPSA Individual Financial Data (Salaries)",
                    source_url=other_url,
                    financial_year=ylabel,
                    licence=licence,
                )
                salaries_by_member = parsed_sal
                salary_source_meta = {
                    "source_name": "IPSA Individual Financial Data",
                    "source_url": other_url,
                    "financial_year": ylabel,
                    "used_fallback": False,
                }
                break
        except (urllib.error.URLError, TimeoutError, ValueError, csv.Error):
            continue

    return {
        "claims_by_year": claims_by_year,
        "total_spend_by_year": total_spend_by_year,
        "salaries_by_member": salaries_by_member,
        "salary_source_meta": salary_source_meta,
        "year_sources": year_sources,
        "used_fallback": len(claims_by_year) == 0,
    }


def fetch_commons_votes(
    cfg: dict[str, Any],
    snapshot: SnapshotRecorder,
    offline: bool = False,
) -> tuple[dict[int, list[dict[str, Any]]], list[dict[str, Any]]]:
    """Fetch key House of Commons divisions from commonsvotes-api.parliament.uk keyed by MemberId."""
    if offline:
        return {}, []

    search_url = cfg["sources"]["commons_votes_api"]
    detail_tpl = cfg["sources"]["commons_division_detail"]
    licence = cfg["licences"]["parliament"]["name"]
    terms = cfg.get("commons_votes_search_terms") or []

    divisions_meta: dict[int, dict[str, Any]] = {}
    for term in terms:
        try:
            q = urllib.parse.urlencode({"queryParameters.searchTerm": term, "queryParameters.take": 2})
            items = _http_get_json(f"{search_url}?{q}", timeout=20)
            if isinstance(items, list) and items:
                d = items[0]
                did = int(d["DivisionId"])
                divisions_meta[did] = {
                    "division_id": did,
                    "title": d.get("Title") or term,
                    "date": normalize_date_iso(d.get("Date")),
                    "aye_count": int(d.get("AyeCount") or 0),
                    "no_count": int(d.get("NoCount") or 0),
                    "source_url": f"https://votes.parliament.uk/votes/commons/division/{did}",
                    "api_url": detail_tpl.format(division_id=did),
                    "search_topic": term,
                }
        except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
            logger.warning("Commons Votes search '%s' failed (%s)", term, exc)

    votes_by_member: dict[int, list[dict[str, Any]]] = {}
    division_summaries: list[dict[str, Any]] = []

    for did, meta in divisions_meta.items():
        try:
            detail = _http_get_json(meta["api_url"], timeout=20)
            division_summaries.append(meta)
            for vote_label, list_key in (
                ("Aye", "Ayes"),
                ("No", "Noes"),
                ("Aye (Teller)", "AyeTellers"),
                ("No (Teller)", "NoTellers"),
                ("No Vote Recorded", "NoVoteRecorded"),
            ):
                for entry in detail.get(list_key) or []:
                    mid = entry.get("MemberId")
                    if mid is None:
                        continue
                    votes_by_member.setdefault(int(mid), []).append(
                        {
                            "division_id": did,
                            "title": meta["title"],
                            "date": meta["date"],
                            "vote": vote_label,
                            "aye_count": meta["aye_count"],
                            "no_count": meta["no_count"],
                            "source_url": meta["source_url"],
                            "licence": licence,
                        }
                    )
        except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
            logger.warning("Commons Division %s detail failed (%s)", did, exc)

    if division_summaries:
        snapshot.record_json(
            "commons_divisions.json",
            division_summaries,
            source_name="UK Parliament Commons Votes API",
            source_url=search_url,
            financial_year="2024-2026",
            licence=licence,
        )

    return votes_by_member, division_summaries


def check_standards_source(cfg: dict[str, Any], offline: bool = False) -> dict[str, Any]:
    """Check Parliamentary Commissioner for Standards page accessibility cleanly."""
    url = cfg["sources"]["standards_commissioner"]
    if offline:
        return {
            "source_name": "Parliamentary Commissioner for Standards",
            "source_url": url,
            "accessible": False,
            "note": "Offline run; rectification records from Register of Financial Interests API used where available.",
        }
    try:
        _http_get_bytes(url, timeout=10)
        return {
            "source_name": "Parliamentary Commissioner for Standards",
            "source_url": url,
            "accessible": True,
            "note": "Official findings page accessible.",
        }
    except urllib.error.HTTPError as exc:
        return {
            "source_name": "Parliamentary Commissioner for Standards",
            "source_url": url,
            "accessible": False,
            "http_status": exc.code,
            "note": (
                f"www.parliament.uk returned HTTP {exc.code} (no machine-readable public Standards JSON API); "
                "official 'rectified' / 'rectifiedDetails' records from interests-api.parliament.uk are included."
            ),
        }
    except (urllib.error.URLError, TimeoutError) as exc:
        return {
            "source_name": "Parliamentary Commissioner for Standards",
            "source_url": url,
            "accessible": False,
            "note": f"Standards page unreachable ({exc}); interests-api rectification records used.",
        }
