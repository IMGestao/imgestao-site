"""Checkpointed six-agency calendar-year collection using the existing GAL policy."""
import datetime as dt
import gzip
import json
from collections import Counter
from urllib.parse import urlsplit, parse_qsl
from zoneinfo import ZoneInfo

from google.cloud import bigquery as bq
from google.api_core.exceptions import NotFound
from hub.market.agency_week_silver import SQL as DAILY_SQL
from hub.market.agency_query import AGENCIES, daily
from hub.market.afp_annual_pilot import audit, PROJECT_CAP
from hub.market.agency_live_pilot import DAY_CAP
from hub.market.r2_market_cutover import build_store, assert_ready, create_verified, sha

MONTH_CAP = 4 * 1024**3
RUN_CAP = 40 * 1024**3
PREFIX = "silver/market/multi-agency/calendar-2026-v1/"
SQL = DAILY_SQL.replace("g.desc", "CAST(NULL AS STRING)").replace(
    "SELECT TRIM(g.url) url,", "SELECT MIN(DATE(g.date)) first_day, TRIM(g.url) url,"
).replace(
    "g.date>=TIMESTAMP(@day) AND g.date<TIMESTAMP(DATE_ADD(@day,INTERVAL 1 DAY))",
    "g.date>=TIMESTAMP(@start) AND g.date<TIMESTAMP(@end)"
)


def windows(today):
    end = min(today, dt.date(2027, 1, 1))
    for month in range(1, 13):
        start = dt.date(2026, month, 1)
        stop = dt.date(2027, 1, 1) if month == 12 else dt.date(2026, month + 1, 1)
        stop = min(stop, end)
        if start < stop:
            yield start, stop


def decode(data, start, end):
    report = json.loads(gzip.decompress(data))
    if (report["schema"] != 1 or report["start"] != str(start)
            or report["end_exclusive"] != str(end)):
        raise ValueError("checkpoint period mismatch")
    urls = [row["url"] for row in report["rows"]]
    if len(urls) != len(set(urls)):
        raise ValueError("checkpoint contains duplicate URLs")
    for row in report["rows"]:
        if not str(start) <= row["observed_at"] < str(end):
            raise ValueError("observation outside checkpoint")
        if not row["agencies"] or not set(row["agencies"]) <= {a[0] for a in AGENCIES}:
            raise ValueError("invalid agency membership")
    return report


def query_parameters(start, end):
    return [bq.ScalarQueryParameter("start", "DATE", start),
            bq.ScalarQueryParameter("end", "DATE", end)]


def read_checkpoint(store, key):
    try:
        return store.read(key)
    except Exception as exc:
        if getattr(exc, "response", {}).get("ResponseMetadata", {}).get("HTTPStatusCode") != 404:
            raise
        return None


def main():
    client = bq.Client(project=daily.PROJECT)
    store = build_store()
    assert_ready(store)
    plans = []
    run_estimate = 0
    oversized = False
    for start, end in windows(dt.datetime.now(dt.timezone.utc).date()):
        key = PREFIX + f"{start:%Y%m}-{end:%Y%m%d}.json.gz"
        data = read_checkpoint(store, key)
        estimate = 0
        if data is None:
            estimate = client.query(SQL, location="US", job_config=bq.QueryJobConfig(
                query_parameters=query_parameters(start, end), dry_run=True,
                use_query_cache=False)).total_bytes_processed
            print("CALENDAR_ESTIMATE", str(start), str(end), estimate, flush=True)
            if type(estimate) is not int or estimate < 0:
                raise RuntimeError("invalid monthly estimate")
            oversized = oversized or estimate > MONTH_CAP
            run_estimate += max(estimate, 10 * 1024**2)
        else:
            decode(data, start, end)
        plans.append((start, end, key, data, estimate))
        print("CALENDAR_PLAN", str(start), str(end), estimate, "cached", data is not None, flush=True)
    print("CALENDAR_TOTAL_ESTIMATE", run_estimate, flush=True)
    if oversized or run_estimate > RUN_CAP:
        raise RuntimeError("annual estimate exceeds 40 GiB run cap")
    used = audit(client)
    midnight = dt.datetime.now(ZoneInfo("America/Los_Angeles")).replace(
        hour=0, minute=0, second=0, microsecond=0)
    jobs = list(client.list_jobs(all_users=True, min_creation_time=midnight, max_results=10001))
    if len(jobs) > 10000 or any(j.job_type == "query" and j.state != "DONE" for j in jobs):
        raise RuntimeError("incomplete daily audit or concurrent query")
    day_used = sum(j.total_bytes_billed or 0 for j in jobs if j.job_type == "query")
    available = min(RUN_CAP, PROJECT_CAP - used, DAY_CAP - day_used)
    print("CALENDAR_AVAILABLE_BYTES", available, "DAILY_USED", day_used, "MONTH_USED", used, flush=True)
    if available < 10 * 1024**2:
        raise RuntimeError("existing daily or monthly budget exhausted")
    print("CALENDAR_BUDGET_APPROVED", run_estimate, day_used, used, flush=True)
    urls = set()
    manifest = []
    pending = []
    billed_run = 0
    for start, end, key, data, estimate in plans:
        if data is None:
            # Hard reservation also protects against differences between estimate and billing.
            cap = min(MONTH_CAP, max(10 * 1024**2, ((estimate + 1024**2 - 1) // 1024**2) * 1024**2))
            if billed_run + cap > available:
                pending.append(str(start))
                print("CALENDAR_DEFERRED", str(start), "budget", flush=True)
                continue
            job_id = f"im_market_calendar_2026_{start:%m}_{end:%Y%m%d}_v1"
            try:
                job = client.get_job(job_id, location="US")
            except NotFound:
                job = client.query(SQL, location="US", job_id=job_id, job_retry=None,
                    job_config=bq.QueryJobConfig(query_parameters=query_parameters(start, end),
                        maximum_bytes_billed=cap, job_timeout_ms=600000))
            if job.query != SQL or [p.to_api_repr() for p in job.query_parameters] != [p.to_api_repr() for p in query_parameters(start, end)]:
                raise RuntimeError("existing query job does not match period")
            rows = {}
            rejected = 0
            for record in job.result(timeout=660, job_retry=None):
                url = record.url
                parts = urlsplit(url)
                if (not parts.hostname or parts.username or parts.password or
                    any(c.isspace() for c in url) or any(
                        any(term in k.casefold() for term in (
                            "token", "secret", "password", "session", "signature", "api_key", "authorization"))
                        for k, _ in parse_qsl(parts.query, keep_blank_values=True))):
                    rejected += 1
                    continue
                item = dict(url=url, host=parts.hostname.lower(),
                    observed_at=str(record.first_day), agencies=sorted(record.agencies),
                    title=(record.metadata["title"] or "")[:1200],
                    description=(record.metadata["description"] or "")[:4000])
                previous = rows.get(url)
                if previous:
                    item["agencies"] = sorted(set(previous["agencies"] + item["agencies"]))
                    item["observed_at"] = min(previous["observed_at"], item["observed_at"])
                    if len(previous["title"]) + len(previous["description"]) > len(item["title"]) + len(item["description"]):
                        item.update(title=previous["title"], description=previous["description"])
                rows[url] = item
            billed_run += job.total_bytes_billed or 0
            report = dict(schema=1, start=str(start), end_exclusive=str(end),
                date_basis="gal_index_date", rows=sorted(rows.values(), key=lambda r: r["url"]),
                rejected=rejected, billed_bytes=job.total_bytes_billed)
            data = gzip.compress(json.dumps(report, ensure_ascii=False, sort_keys=True).encode(), mtime=0)
            decode(data, start, end)
            create_verified(store, key, data)
        report = decode(data, start, end)
        rows = report["rows"]
        urls.update(row["url"] for row in rows)
        entry = dict(start=str(start), end_exclusive=str(end), key=key, sha256=sha(data),
            records=len(rows), agencies=dict(Counter(a for row in rows for a in row["agencies"])),
            rejected=report["rejected"])
        manifest.append(entry)
        print("CALENDAR_MONTH_VERIFIED", json.dumps(entry), flush=True)
    summary = dict(schema=1, year=2026, end_exclusive=str(plans[-1][1]), pending_months=pending,
        unique_urls=len(urls), monthly_records=sum(m["records"] for m in manifest),
        months=manifest, billed_this_run=billed_run,
        source="GDELT GAL observed coverage", classification_status="pending")
    data = json.dumps(summary, sort_keys=True).encode()
    key = PREFIX + f"manifest-run-{__import__('os').environ['GITHUB_RUN_ID']}.json"
    existing = read_checkpoint(store, key)
    if existing is None:
        create_verified(store, key, data)
    else:
        prior = json.loads(existing)
        if prior["unique_urls"] != len(urls) or prior["months"] != manifest:
            raise RuntimeError("manifest mismatch")
    print("CALENDAR_PARTIAL" if pending else "CALENDAR_COMPLETE", json.dumps(summary), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        import traceback
        print("CALENDAR_BLOCKED", type(exc).__name__,
              [(f.name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)
               if f.filename.endswith("agency_calendar.py")], flush=True)
        raise SystemExit(1) from None
