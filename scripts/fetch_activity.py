"""Fetch UK Parliament activity data (Commons Votes, Written Questions, Committees) for all 650 MPs.

Uses only free, unauthenticated Open Parliament Licence v3.0 APIs, joined strictly by
official numeric Parliament Member ID:
  - Commons Votes API: https://commonsvotes-api.parliament.uk/data/divisions.json/search
                       https://commonsvotes-api.parliament.uk/data/division/{id}.json
  - Written Questions API: https://questions-statements-api.parliament.uk/api/writtenquestions/questions
  - Active Select Committees: from UK Parliament Members Biography (committee_memberships)

Outputs:
  - public/data/activity/{member_id}.json (650 compact per-MP files)
  - Updates activity_summary on each MP inside public/data/mps.json
"""

from __future__ import annotations

import argparse
import html as html_lib
import json
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
PUBLIC_DIR = ROOT_DIR / "public"
MPS_JSON_PATH = PUBLIC_DIR / "data" / "mps.json"
ACTIVITY_DIR = PUBLIC_DIR / "data" / "activity"

PARLIAMENT_START = "2024-07-04"
VOTES_SEARCH_URL = "https://commonsvotes-api.parliament.uk/data/divisions.json/search"
VOTE_DETAIL_URL = "https://commonsvotes-api.parliament.uk/data/division/{division_id}.json"
WQ_URL = "https://questions-statements-api.parliament.uk/api/writtenquestions/questions?askingMemberId={member_id}&expandMember=true&take=10"
COMMITTEES_URL = "https://committees-api.parliament.uk/api/Committees"
HEADERS = {"User-Agent": "MPCheckUK/2.1 (+https://mpcheck.uk)", "Accept": "application/json"}


def _get_json(url: str, timeout: int = 25, retries: int = 4) -> Any:
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
            last_err = exc
            if attempt + 1 < retries:
                time.sleep(0.6 * (2**attempt))
    raise RuntimeError(f"Failed GET {url}: {last_err}")


def _parse_iso(val: str | None) -> date | None:
    if not val:
        return None
    try:
        return date.fromisoformat(str(val)[:10])
    except ValueError:
        return None


def _get_continuous_commons_start(mp: dict[str, Any]) -> str:
    """Return start date of the MP's current continuous Commons tenure (merging dissolution gaps <= 90 days)."""
    reps = mp.get("representations") or []
    far_future = date(9999, 12, 31)
    dated: list[tuple[date, date]] = []
    for rep in reps:
        s_dt = _parse_iso(rep.get("start_date"))
        if s_dt is None:
            continue
        e_dt = _parse_iso(rep.get("end_date")) or far_future
        dated.append((s_dt, max(s_dt, e_dt)))
    if dated:
        dated.sort(key=lambda iv: iv[0])
        merged: list[list[date]] = [[dated[0][0], dated[0][1]]]
        for s_dt, e_dt in dated[1:]:
            prev_e = merged[-1][1]
            if prev_e == far_future:
                continue
            if (s_dt - prev_e).days <= 90:
                if e_dt > prev_e:
                    merged[-1][1] = e_dt
            else:
                merged.append([s_dt, e_dt])
        # Return start of the most recent (current) continuous interval
        return merged[-1][0].isoformat()
    return str(
        (mp.get("edge_cases") or {}).get("current_seat_start_date")
        or mp.get("membership_start_date")
        or mp.get("earliest_commons_start_date")
        or PARLIAMENT_START
    )[:10]


def _strip_html(text: str | None, preserve_paragraphs: bool = False) -> str:
    if not text:
        return ""
    s = html_lib.unescape(str(text))
    if preserve_paragraphs:
        s = re.sub(r"</(?:p|div|li|tr|h[1-6])>|<br\s*/?>", "\n\n", s, flags=re.IGNORECASE)
        s = re.sub(r"<[^>]+>", " ", s)
        paras = [re.sub(r"\s+", " ", p).strip() for p in s.split("\n\n")]
        return "\n\n".join(p for p in paras if p)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def fetch_all_divisions_since(start_date: str) -> list[dict[str, Any]]:
    """Fetch all Commons divisions since start_date and their full member vote lists."""
    print(f"[1/3] Listing all Commons divisions since {start_date}...", flush=True)
    stubs: list[dict[str, Any]] = []
    skip = 0
    take = 25
    while True:
        url = f"{VOTES_SEARCH_URL}?queryParameters.startDate={start_date}&queryParameters.skip={skip}&queryParameters.take={take}"
        batch = _get_json(url, timeout=30)
        if not isinstance(batch, list) or not batch:
            break
        stubs.extend(batch)
        if len(batch) < take:
            break
        skip += len(batch)

    div_ids = sorted({int(d["DivisionId"]) for d in stubs if d.get("DivisionId") is not None}, reverse=True)
    print(f"      Found {len(div_ids)} divisions. Fetching full vote rosters (8 workers)...", flush=True)

    details: list[dict[str, Any]] = []

    def _fetch_one(did: int) -> dict[str, Any]:
        raw = _get_json(VOTE_DETAIL_URL.format(division_id=did), timeout=25)
        ayes = {int(m["MemberId"]) for m in (raw.get("Ayes") or []) if m.get("MemberId") is not None}
        noes = {int(m["MemberId"]) for m in (raw.get("Noes") or []) if m.get("MemberId") is not None}
        aye_tellers = {int(m["MemberId"]) for m in (raw.get("AyeTellers") or []) if m.get("MemberId") is not None}
        no_tellers = {int(m["MemberId"]) for m in (raw.get("NoTellers") or []) if m.get("MemberId") is not None}
        return {
            "division_id": int(raw["DivisionId"]),
            "date": str(raw.get("Date") or "")[:10],
            "title": str(raw.get("Title") or "").strip(),
            "aye_count": int(raw.get("AyeCount") or 0),
            "no_count": int(raw.get("NoCount") or 0),
            "source_url": f"https://votes.parliament.uk/votes/commons/division/{int(raw['DivisionId'])}",
            "ayes": ayes,
            "noes": noes,
            "aye_tellers": aye_tellers,
            "no_tellers": no_tellers,
        }

    with ThreadPoolExecutor(max_workers=8) as pool:
        futs = {pool.submit(_fetch_one, did): did for did in div_ids}
        done = 0
        for fut in as_completed(futs):
            details.append(fut.result())
            done += 1
            if done % 150 == 0 or done == len(div_ids):
                print(f"      Divisions fetched: {done}/{len(div_ids)}", flush=True)

    details.sort(key=lambda d: (d["date"], d["division_id"]), reverse=True)
    return details


def fetch_written_questions_for_all(member_ids: list[int]) -> dict[int, dict[str, Any]]:
    """Fetch total written questions and 10 most recent questions per Member ID."""
    print(f"[2/3] Fetching Written Questions for {len(member_ids)} MPs (8 workers)...", flush=True)
    results: dict[int, dict[str, Any]] = {}

    def _fetch_wq(mid: int) -> tuple[int, dict[str, Any]]:
        raw = _get_json(WQ_URL.format(member_id=mid), timeout=25)
        total = int(raw.get("totalResults") or 0)
        recent: list[dict[str, Any]] = []
        for item in (raw.get("results") or [])[:10]:
            v = item.get("value") or {}
            dt_tabled = str(v.get("dateTabled") or "")[:10]
            dt_answered = str(v.get("dateAnswered") or "")[:10] or None
            uin = str(v.get("uin") or "").strip()
            qid = v.get("id")
            qtext = _strip_html(v.get("questionText"))
            if len(qtext) > 300:
                qtext = qtext[:297].rstrip() + "..."
            ans_clean = _strip_html(v.get("answerText"), preserve_paragraphs=True)
            ans_text = ans_clean if ans_clean else None
            ans_member = (v.get("answeringMember") or {}).get("name") or None
            src_url = (
                f"https://questions-statements.parliament.uk/written-questions/detail/{dt_tabled}/{uin}"
                if (dt_tabled and uin)
                else f"https://members.parliament.uk/member/{mid}/writtenquestions"
            )
            recent.append(
                {
                    "id": qid,
                    "uin": uin,
                    "date_tabled": dt_tabled,
                    "date_answered": dt_answered,
                    "answering_body": str(v.get("answeringBodyName") or "").strip(),
                    "answering_member_name": str(ans_member).strip() if ans_member else None,
                    "heading": str(v.get("heading") or "").strip(),
                    "question_text": qtext,
                    "answer_text": ans_text,
                    "source_url": src_url,
                }
            )
        return mid, {"total": total, "recent": recent}

    with ThreadPoolExecutor(max_workers=8) as pool:
        futs = {pool.submit(_fetch_wq, mid): mid for mid in member_ids}
        done = 0
        for fut in as_completed(futs):
            mid, payload = fut.result()
            results[mid] = payload
            done += 1
            if done % 150 == 0 or done == len(member_ids):
                print(f"      Written questions fetched: {done}/{len(member_ids)}", flush=True)

    return results


def fetch_active_committees_for_all(member_ids: list[int]) -> dict[int, list[dict[str, Any]]]:
    """Fetch current Commons and Joint committee memberships directly from committees-api.parliament.uk."""
    print("[2b/3] Fetching active Commons & Joint committees from committees-api.parliament.uk...", flush=True)
    valid_set = set(member_ids)
    all_comms: list[dict[str, Any]] = []
    seen_cids: set[int] = set()
    for house in ("Commons", "Joint"):
        skip = 0
        while True:
            page = _get_json(f"{COMMITTEES_URL}?CommitteeStatus=Current&House={house}&skip={skip}&take=50")
            items = page.get("items") or []
            for c in items:
                cid = int(c["id"])
                if cid not in seen_cids:
                    seen_cids.add(cid)
                    all_comms.append(c)
            if len(items) < 50:
                break
            skip += len(items)

    by_mid: dict[int, list[dict[str, Any]]] = {mid: [] for mid in member_ids}

    def _fetch_mems(c_obj: dict[str, Any]) -> tuple[int, str, list[dict[str, Any]]]:
        cid = int(c_obj["id"])
        cname = str(c_obj.get("name") or "").strip()
        mems: list[dict[str, Any]] = []
        skip = 0
        while True:
            page = _get_json(f"{COMMITTEES_URL}/{cid}/Members?MembershipStatus=Current&skip={skip}&take=50")
            its = page.get("items") or []
            mems.extend(its)
            if len(its) < 50:
                break
            skip += len(its)
        return cid, cname, mems

    with ThreadPoolExecutor(max_workers=8) as pool:
        for fut in as_completed([pool.submit(_fetch_mems, c) for c in all_comms]):
            cid, cname, mems = fut.result()
            for m in mems:
                if m.get("isLayMember"):
                    continue
                mnis = (m.get("memberInfo") or {}).get("mnisId")
                if mnis is not None and int(mnis) in valid_set:
                    roles = m.get("roles") or []
                    active_roles = [r for r in roles if r.get("endDate") is None] or roles
                    start_dt = str(active_roles[0].get("startDate") or "")[:10] if active_roles else None
                    by_mid[int(mnis)].append(
                        {
                            "committee_id": cid,
                            "name": cname,
                            "start_date": start_dt,
                            "source_url": f"https://committees.parliament.uk/committee/{cid}/",
                        }
                    )

    for mid in by_mid:
        by_mid[mid].sort(key=lambda x: (x["name"], x["committee_id"]))
    print(f"      Indexed {len(all_comms)} active Commons & Joint committees.", flush=True)
    return by_mid


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch UK Parliament activity records for all 650 MPs.")
    parser.add_argument(
        "--questions-only",
        action="store_true",
        help="Refresh only Written Questions (including official ministerial answers) in existing activity files.",
    )
    args = parser.parse_args(argv)

    t0 = time.time()
    retrieved_at = datetime.now(timezone.utc).isoformat()
    mps_doc = json.loads(MPS_JSON_PATH.read_text(encoding="utf-8"))
    mps: list[dict[str, Any]] = mps_doc["mps"]
    member_ids = [int(m["member_id"]) for m in mps]

    if args.questions_only:
        wq_by_mid = fetch_written_questions_for_all(member_ids)
        for mp in mps:
            mid = int(mp["member_id"])
            act_path = ACTIVITY_DIR / f"{mid}.json"
            act = json.loads(act_path.read_text(encoding="utf-8"))
            wq_info = wq_by_mid[mid]
            act["written_questions"] = {
                "total": wq_info["total"],
                "recent": wq_info["recent"],
                "source_url": f"https://members.parliament.uk/member/{mid}/writtenquestions",
            }
            act["retrieved_at"] = retrieved_at
            act_path.write_text(json.dumps(act, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            mp["activity_summary"]["written_questions_total"] = wq_info["total"]
            mp["activity_summary"]["retrieved_at"] = retrieved_at
        mps_doc.setdefault("metadata", {})["activity_retrieved_at"] = retrieved_at
        MPS_JSON_PATH.write_text(json.dumps(mps_doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"Done in {time.time() - t0:.1f}s! Refreshed written questions + answers for {len(mps)} MPs.", flush=True)
        return 0

    divisions = fetch_all_divisions_since(PARLIAMENT_START)
    wq_by_mid = fetch_written_questions_for_all(member_ids)
    comms_by_mid = fetch_active_committees_for_all(member_ids)

    print(f"[3/3] Writing public/data/activity/{{id}}.json and updating public/data/mps.json...", flush=True)
    ACTIVITY_DIR.mkdir(parents=True, exist_ok=True)

    # Clean stale files not in current 650 MPs
    valid_set = set(member_ids)
    for p in ACTIVITY_DIR.glob("*.json"):
        if p.stem.isdigit() and int(p.stem) not in valid_set:
            p.unlink()

    for mp in mps:
        mid = int(mp["member_id"])
        cont_start = _get_continuous_commons_start(mp)
        win_start = max(PARLIAMENT_START, cont_start)

        eligible_count = 0
        participated_count = 0
        aye_n = 0
        no_n = 0
        teller_n = 0
        recent_divs: list[dict[str, Any]] = []

        for d in divisions:
            if d["date"] < win_start:
                continue
            eligible_count += 1
            if mid in d["aye_tellers"]:
                vote = "Aye (Teller)"
                participated_count += 1
                teller_n += 1
            elif mid in d["no_tellers"]:
                vote = "No (Teller)"
                participated_count += 1
                teller_n += 1
            elif mid in d["ayes"]:
                vote = "Aye"
                participated_count += 1
                aye_n += 1
            elif mid in d["noes"]:
                vote = "No"
                participated_count += 1
                no_n += 1
            else:
                vote = "No Vote Recorded"

            if len(recent_divs) < 15:
                recent_divs.append(
                    {
                        "division_id": d["division_id"],
                        "date": d["date"],
                        "title": d["title"],
                        "vote": vote,
                        "aye_count": d["aye_count"],
                        "no_count": d["no_count"],
                        "source_url": d["source_url"],
                    }
                )

        wq_info = wq_by_mid[mid]
        active_committees = comms_by_mid.get(mid, [])

        activity_payload = {
            "member_id": mid,
            "retrieved_at": retrieved_at,
            "division_window_start": win_start,
            "divisions": {
                "participated": participated_count,
                "eligible": eligible_count,
                "aye": aye_n,
                "no": no_n,
                "teller": teller_n,
                "recent": recent_divs,
                "source_url": f"https://members.parliament.uk/member/{mid}/voting",
            },
            "written_questions": {
                "total": wq_info["total"],
                "recent": wq_info["recent"],
                "source_url": f"https://members.parliament.uk/member/{mid}/writtenquestions",
            },
            "active_committees": active_committees,
        }

        out_file = ACTIVITY_DIR / f"{mid}.json"
        out_file.write_text(json.dumps(activity_payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

        mp["activity_summary"] = {
            "division_window_start": win_start,
            "divisions_participated": participated_count,
            "eligible_divisions": eligible_count,
            "written_questions_total": wq_info["total"],
            "active_committee_count": len(active_committees),
            "activity_file": f"data/activity/{mid}.json",
            "retrieved_at": retrieved_at,
        }

    prev_divs = int((mps_doc.get("metadata") or {}).get("activity_division_count_since_2024") or 0)
    if prev_divs > 0 and len(divisions) < prev_divs:
        raise RuntimeError(
            f"Activity ingestion aborted: Commons division count {len(divisions)} dropped below previous {prev_divs}."
        )

    mps_doc.setdefault("metadata", {})["activity_retrieved_at"] = retrieved_at
    mps_doc["metadata"]["activity_division_count_since_2024"] = len(divisions)
    MPS_JSON_PATH.write_text(json.dumps(mps_doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    print(
        f"Done in {time.time() - t0:.1f}s! Wrote {len(mps)} activity files ({len(divisions)} divisions indexed).",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
