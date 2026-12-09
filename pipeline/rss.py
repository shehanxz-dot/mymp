"""Stateless RSS 2.0 XML feed generator for MPCheckUK (/mp/{id}/feed.xml)."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

SITE_URL = "https://mpcheck.uk"
_ILLEGAL_XML_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def escape_rss_text(value: Any) -> str:
    """Strip illegal XML 1.0 control characters and escape &, <, >, \", and '."""
    cleaned = _ILLEGAL_XML_CHARS_RE.sub("", str(value or ""))
    return xml_escape(cleaned, {'"': "&quot;", "'": "&apos;"})


def _iso_to_rfc2822(iso_str: str | None, fallback_dt: datetime) -> tuple[str, str]:
    """Convert YYYY-MM-DD or ISO-8601 timestamp into (sort_iso_key, RFC-2822 pubDate)."""
    raw = str(iso_str or "").strip()
    if raw:
        try:
            if len(raw) == 10:
                dt = datetime.strptime(raw, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            else:
                dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                else:
                    dt = dt.astimezone(timezone.utc)
            return dt.strftime("%Y-%m-%dT%H:%M:%SZ"), format_datetime(dt)
        except ValueError:
            pass
    fb_utc = fallback_dt.astimezone(timezone.utc)
    return fb_utc.strftime("%Y-%m-%dT%H:%M:%SZ"), format_datetime(fb_utc)


def _format_gbp(val: Any) -> str:
    try:
        return f"£{float(val):,.2f}"
    except (TypeError, ValueError):
        return "£0.00"


def _stable_slug(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def build_mp_rss_xml(
    mp: dict[str, Any],
    activity_doc: dict[str, Any] | None = None,
    generated_at: str | None = None,
    site_url: str = SITE_URL,
) -> str:
    """Build a valid, deterministic RSS 2.0 XML feed string for a single MP."""
    mid = int(mp["member_id"])
    name = str(mp.get("name") or f"MP #{mid}")
    constituency = str(mp.get("constituency") or "Unknown Constituency")
    party = str(mp.get("party") or "Independent")

    now_dt = datetime.now(timezone.utc)
    build_sort, build_rfc = _iso_to_rfc2822(generated_at, now_dt)

    profile_url = f"{site_url}/mp/{mid}"
    feed_url = f"{site_url}/mp/{mid}/feed.xml"

    items_with_sort: list[tuple[str, str, str]] = []

    # 1. Latest IPSA expense dataset release summary
    exp = mp.get("expenses") or {}
    primary_yr = str(exp.get("primary_year") or "2025-26")
    yr_sum = exp.get("primary_year_summary") or {}
    comp = mp.get("comparison") or {}
    edge = mp.get("edge_cases") or {}
    in_office = yr_sum.get("in_office", True)
    is_non_sitting = bool(edge.get("is_non_sitting"))
    claim_count = int(yr_sum.get("claim_count") or 0)

    if is_non_sitting and claim_count == 0:
        ipsa_desc = (
            f"Official IPSA {primary_yr} summary for {name} ({party}, {constituency}): "
            "Member has not taken their seat in the House of Commons (no IPSA claims recorded)."
        )
    elif not in_office:
        ipsa_desc = (
            f"Official IPSA {primary_yr} summary for {name} ({party}, {constituency}): "
            f"Not in office during {primary_yr}. Subsequent claims are published incrementally by IPSA."
        )
    else:
        disc_str = _format_gbp(yr_sum.get("discretionary_gbp", 0.0))
        staff_str = _format_gbp(yr_sum.get("staffing_gbp", 0.0))
        demand_str = _format_gbp(yr_sum.get("demand_led_gbp", 0.0))
        cat_str = str(comp.get("comparison_category") or "Not enough data to compare")
        band_str = comp.get("assigned_band_label")
        peer_note = f"{cat_str} ({band_str} peer group)" if band_str else cat_str
        ipsa_desc = (
            f"IPSA {primary_yr} release for {name} ({constituency}): "
            f"Discretionary office, accommodation & travel: {disc_str} ({peer_note}); "
            f"Separated staffing payroll: {staff_str}; Demand-led costs: {demand_str} ({claim_count} published claim lines)."
        )

    ipsa_guid = f"mpcheck-{mid}-ipsa-{primary_yr}"
    ipsa_date_hint = str(yr_sum.get("latest_claim_date") or "2026-03-31")
    ipsa_sort, ipsa_rfc = _iso_to_rfc2822(ipsa_date_hint, now_dt)
    items_with_sort.append(
        (
            ipsa_sort,
            ipsa_guid,
            f"""    <item>
      <title>{escape_rss_text(f"IPSA Business Costs Summary ({primary_yr}) — {name}")}</title>
      <link>{escape_rss_text(f"{profile_url}#sec-expenses")}</link>
      <guid isPermaLink="false">{escape_rss_text(ipsa_guid)}</guid>
      <pubDate>{escape_rss_text(ipsa_rfc)}</pubDate>
      <category>IPSA Expenses</category>
      <description>{escape_rss_text(ipsa_desc)}</description>
    </item>""",
        )
    )

    # 2. Recent declared financial interests (ordered by registered date descending)
    raw_interests = [
        it for it in ((mp.get("interests") or {}).get("items") or []) if isinstance(it, dict) and not it.get("is_parent_container")
    ]
    raw_interests.sort(
        key=lambda it: (str(it.get("registration_date") or it.get("published_date") or ""), str(it.get("interest_id") or "")),
        reverse=True,
    )
    for it in raw_interests[:10]:
        iid = it.get("interest_id")
        reg_dt = str(it.get("registration_date") or it.get("published_date") or "")[:10]
        cat = str(it.get("category") or "Declared Interest").strip()
        summary = str(it.get("summary") or "Registered financial interest").strip()
        rec_key = str(iid) if iid is not None else _stable_slug(f"{cat}|{reg_dt}|{summary}")
        guid = f"mpcheck-{mid}-interest-{rec_key}"
        sort_k, pub_rfc = _iso_to_rfc2822(reg_dt or generated_at, now_dt)
        amt = float(it.get("amount_gbp") or 0.0)
        amt_prefix = f"Declared value {_format_gbp(amt)} — " if amt > 0 else ""
        link = str(it.get("source_url") or f"{profile_url}#sec-interests")
        items_with_sort.append(
            (
                sort_k,
                guid,
                f"""    <item>
      <title>{escape_rss_text(f"Register of Interests ({cat}) — {name}")}</title>
      <link>{escape_rss_text(link)}</link>
      <guid isPermaLink="false">{escape_rss_text(guid)}</guid>
      <pubDate>{escape_rss_text(pub_rfc)}</pubDate>
      <category>Declared Interests</category>
      <description>{escape_rss_text(f"{amt_prefix}{summary}")}</description>
    </item>""",
            )
        )

    # 3. Recent Commons divisions (votes)
    act_divs = ((activity_doc or {}).get("divisions") or {}).get("recent")
    votes_source = act_divs if isinstance(act_divs, list) and act_divs else (mp.get("votes") or [])
    for v in votes_source[:10]:
        if not isinstance(v, dict):
            continue
        div_id = v.get("division_id")
        v_date = str(v.get("date") or "")[:10]
        v_title = str(v.get("title") or "Commons Division").strip()
        v_vote = str(v.get("vote") or "No Vote Recorded").strip()
        aye_c = int(v.get("aye_count") or 0)
        no_c = int(v.get("no_count") or 0)
        rec_key = str(div_id) if div_id is not None else _stable_slug(f"{v_date}|{v_title}")
        guid = f"mpcheck-{mid}-vote-{rec_key}"
        sort_k, pub_rfc = _iso_to_rfc2822(v_date or generated_at, now_dt)
        v_link = str(v.get("source_url") or f"{profile_url}#sec-activity")
        v_desc = f"Recorded position: {v_vote}. House of Commons division result: Ayes {aye_c:,}, Noes {no_c:,}."
        items_with_sort.append(
            (
                sort_k,
                guid,
                f"""    <item>
      <title>{escape_rss_text(f"Commons Division: {v_title} ({v_vote})")}</title>
      <link>{escape_rss_text(v_link)}</link>
      <guid isPermaLink="false">{escape_rss_text(guid)}</guid>
      <pubDate>{escape_rss_text(pub_rfc)}</pubDate>
      <category>Commons Divisions</category>
      <description>{escape_rss_text(v_desc)}</description>
    </item>""",
            )
        )

    # 4. Recent written questions
    act_wqs = ((activity_doc or {}).get("written_questions") or {}).get("recent") or []
    for wq in act_wqs[:10]:
        if not isinstance(wq, dict):
            continue
        qid = wq.get("id") or wq.get("uin")
        dt_tab = str(wq.get("date_tabled") or "")[:10]
        heading = str(wq.get("heading") or wq.get("answering_body") or "Written Question").strip()
        body_dept = str(wq.get("answering_body") or "Government Department").strip()
        q_text = str(wq.get("question_text") or "").strip()
        ans_text = str(wq.get("answer_text") or "").strip()
        rec_key = str(qid) if qid else _stable_slug(f"{dt_tab}|{heading}|{q_text}")
        guid = f"mpcheck-{mid}-wq-{rec_key}"
        sort_k, pub_rfc = _iso_to_rfc2822(dt_tab or generated_at, now_dt)
        wq_link = str(wq.get("source_url") or f"{profile_url}#sec-activity")
        desc = f"To {body_dept}: {q_text}"
        if ans_text:
            ans_excerpt = ans_text[:320].rstrip() + ("..." if len(ans_text) > 320 else "")
            desc = f"{desc} — Official answer: {ans_excerpt}"
        items_with_sort.append(
            (
                sort_k,
                guid,
                f"""    <item>
      <title>{escape_rss_text(f"Written Question ({body_dept}): {heading}")}</title>
      <link>{escape_rss_text(wq_link)}</link>
      <guid isPermaLink="false">{escape_rss_text(guid)}</guid>
      <pubDate>{escape_rss_text(pub_rfc)}</pubDate>
      <category>Written Questions</category>
      <description>{escape_rss_text(desc)}</description>
    </item>""",
            )
        )

    items_with_sort.sort(key=lambda row: (row[0], row[1]), reverse=True)
    items_xml = "\n".join(row[2] for row in items_with_sort)

    channel_title = f"{name} ({constituency}) — MPCheckUK Updates"
    channel_desc = (
        f"Official UK parliamentary transparency feed for {name} ({party}, {constituency}): "
        "IPSA business costs, Register of Members' Financial Interests, Commons divisions, and written questions."
    )

    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<?xml-stylesheet type="text/xsl" href="/rss.xsl"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        "  <channel>\n"
        f"    <title>{escape_rss_text(channel_title)}</title>\n"
        f"    <link>{escape_rss_text(profile_url)}</link>\n"
        f'    <atom:link href="{escape_rss_text(feed_url)}" rel="self" type="application/rss+xml" />\n'
        f"    <description>{escape_rss_text(channel_desc)}</description>\n"
        "    <language>en-gb</language>\n"
        f"    <lastBuildDate>{escape_rss_text(build_rfc)}</lastBuildDate>\n"
        "    <copyright>Contains Parliamentary information licensed under the Open Parliament Licence v3.0 and IPSA Publication Terms.</copyright>\n"
        "    <docs>https://www.rssboard.org/rss-specification</docs>\n"
        f"{items_xml}\n"
        "  </channel>\n"
        "</rss>\n"
    )


def write_all_mp_rss_feeds(
    mp_records: list[dict[str, Any]],
    public_dir: Path,
    generated_at: str | None = None,
    site_url: str = SITE_URL,
) -> dict[str, Any]:
    """Generate static RSS 2.0 feeds at public/mp/{id}/feed.xml for all active MPs."""
    activity_dir = public_dir / "data" / "activity"
    mp_root = public_dir / "mp"
    mp_root.mkdir(parents=True, exist_ok=True)

    written = 0
    total_bytes = 0
    for mp in mp_records:
        mid = int(mp["member_id"])
        act_path = activity_dir / f"{mid}.json"
        act_doc: dict[str, Any] | None = None
        if act_path.exists():
            try:
                act_doc = json.loads(act_path.read_text(encoding="utf-8"))
            except (ValueError, OSError):
                act_doc = None
        xml_str = build_mp_rss_xml(mp, activity_doc=act_doc, generated_at=generated_at, site_url=site_url)
        out_path = mp_root / str(mid) / "feed.xml"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        raw_bytes = xml_str.encode("utf-8")
        out_path.write_bytes(raw_bytes)
        written += 1
        total_bytes += len(raw_bytes)

    return {"feeds_written": written, "total_bytes": total_bytes}
