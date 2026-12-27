"""Read-only checks for the active schedule and upcoming Google Drive media."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import re
import sys

import requests

import db
import drive


def inspect_source(file_id, token):
    if not file_id or file_id.strip().lower() in {"none", "null", "undefined", ""}:
        return "missing_reference"
    if file_id.startswith(("http://", "https://", "data:", "local:")):
        return "other_source_unchecked"
    if not re.fullmatch(r"[A-Za-z0-9_-]+", file_id):
        return "invalid_reference"
    if not token:
        return "credentials_unavailable"
    try:
        response = drive._get_thread_session(token).get(
            f"https://www.googleapis.com/drive/v3/files/{file_id}",
            params={"fields": "id,trashed"},
            timeout=8,
        )
        if response.status_code == 404:
            return "missing_or_inaccessible"
        if response.status_code == 200:
            payload = response.json()
            if not isinstance(payload, dict) or payload.get("id") != file_id:
                return "check_unavailable"
            return "trashed" if payload.get("trashed") else "available"
    except (requests.RequestException, ValueError):
        pass
    return "check_unavailable"


def read_queue(hours, limit):
    with db._conn() as conn, conn.cursor() as cur:
        cur.execute("set transaction read only")
        cur.execute("set local statement_timeout = '8s'")
        cur.execute(
            """select count(*) filter (
                          where sp.status = 'pending' and sp.scheduled_time_utc < now() - interval '15 minutes'
                      ) as overdue,
                      count(*) filter (
                          where sp.status in ('failed','abandoned')
                            and sp.updated_at >= now() - interval '24 hours'
                      ) as failed_or_abandoned_24h,
                      count(*) filter (
                          where sp.status = 'posted' and sp.posted_at >= now() - interval '24 hours'
                      ) as posted_24h
               from scheduled_posts sp join pages p on p.id = sp.page_id
               where p.is_active and coalesce(sp.platform, 'facebook') = 'facebook'"""
        )
        queue = cur.fetchone()
        cur.execute(
            """select sp.id, ci.drive_file_id, count(*) over() as due_media
               from scheduled_posts sp
               join pages p on p.id = sp.page_id
               join content_items ci on ci.id = sp.content_item_id
               where p.is_active and coalesce(sp.platform, 'facebook') = 'facebook'
                 and sp.status = 'pending'
                 and coalesce(ci.media_type, 'reel') <> 'text'
                 and sp.scheduled_time_utc < now() + (%s * interval '1 hour')
               order by sp.scheduled_time_utc, sp.id
               limit %s""",
            (hours, limit),
        )
        return queue, cur.fetchall()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hours", type=int, default=24, choices=range(1, 73), metavar="1–72")
    parser.add_argument("--limit", type=int, default=120, choices=range(1, 501), metavar="1–500")
    parser.add_argument("--details", action="store_true", help="Include affected schedule IDs in local output.")
    parser.add_argument("--status-only", action="store_true", help="Omit business volume and schedule IDs.")
    args = parser.parse_args()
    if args.status_only and args.details:
        parser.error("--status-only and --details cannot be combined")

    try:
        queue, pending = read_queue(args.hours, args.limit)
        token = None
        if any(row["drive_file_id"] for row in pending):
            try:
                token = drive._get_auth_token()
            except Exception:
                # Credential acquisition may include provider request details.
                # Report only the outcome.
                pass
        ids = list(dict.fromkeys(row["drive_file_id"] for row in pending))
        with ThreadPoolExecutor(max_workers=6) as executor:
            states = dict(zip(ids, executor.map(lambda file_id: inspect_source(file_id, token), ids)))
        findings = Counter(states[row["drive_file_id"]] for row in pending)
    except Exception as error:
        print(json.dumps({"status": "unavailable", "error_type": type(error).__name__}))
        return 1
    if args.status_only:
        source_issues = {"missing_reference", "invalid_reference", "missing_or_inaccessible", "trashed"}
        signals = {
            "overdue_posts": bool(queue["overdue"]),
            "recent_failures": bool(queue["failed_or_abandoned_24h"]),
            "source_issues": any(findings[state] for state in source_issues),
            "source_checks_unavailable": any(findings[state] for state in ("credentials_unavailable", "check_unavailable")),
            "inspection_capped": bool(pending and pending[0]["due_media"] > len(pending)),
        }
        print(json.dumps({"status": "attention" if any(signals.values()) else "healthy", **signals}))
        return 0
    report = {
        "queue": queue,
        "inspection_hours": args.hours,
        "upcoming_media": pending[0]["due_media"] if pending else 0,
        "inspected_rows": len(pending),
        "source_status": findings,
    }
    if args.details:
        report["attention"] = [
            {"schedule_id": row["id"], "source_status": states[row["drive_file_id"]]}
            for row in pending
            if states[row["drive_file_id"]] not in {"available", "other_source_unchecked"}
        ]
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
