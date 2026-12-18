"""Small real GAL archive probe; aggregate-only and not a BigQuery query."""
import datetime as dt
import gzip
import io
import json
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from hub.market.discovery_poc import SOURCES

SLOTS = ("20261101000100","20261101001600","20261101003100","20261101004600",
         "20261101120100","20261101121600","20261101123100","20261101124600")
MAX_COMPRESSED = 1024 * 1024
MAX_EXPANDED = 8 * 1024 * 1024

def main():
    started = time.monotonic()
    domains = {d: set() for _,d,_ in SOURCES}
    slots = []
    total_bytes = 0
    parsed = 0
    titles = 0
    for slot in SLOTS:
        record = {"slot_utc":slot}
        url = f"https://data.gdeltproject.org/gdeltv3/gal/{slot}.gal.json.gz"
        try:
            with urlopen(Request(url,headers={"User-Agent":"IM-Knowledge-Hub-GAL-PoC/1.0"}),timeout=8) as response:
                compressed = response.read(MAX_COMPRESSED+1)
            total_bytes += len(compressed)
            if len(compressed)>MAX_COMPRESSED:
                raise ValueError("compressed_limit")
            with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as f:
                data=f.read(MAX_EXPANDED+1)
            if len(data)>MAX_EXPANDED:
                raise ValueError("expanded_limit")
            # Parse entire slot before counting anything.
            rows = [json.loads(line) for line in data.splitlines() if line.strip()]
            if any(not isinstance(r,dict) or not isinstance(r.get("url"),str) or
                   not isinstance(r.get("domain"),str) for r in rows):
                raise ValueError("schema_mismatch")
            parsed += len(rows)
            titles += sum(isinstance(r.get("title"),str) and bool(r["title"].strip()) for r in rows)
            for r in rows:
                host = r["domain"].lower().rstrip(".")
                for d in domains:
                    if host==d or host.endswith("."+d):
                        domains[d].add(r["url"])
            record.update(status="read", rows=len(rows))
        except HTTPError as e:
            record.update(status=f"http_{e.code}")
            if e.code in (401,403,429,503):
                slots.append(record)
                break
        except (URLError, TimeoutError, OSError, ValueError) as e:
            record.update(status=type(e).__name__)
        slots.append(record)
    report = {"test":"public_gal_archives_not_bigquery","slots":slots,
        "slots_read":sum(r["status"]=="read" for r in slots),"slots_planned":len(SLOTS),
        "bytes_downloaded":total_bytes,"records_parsed":parsed,"records_with_title":titles,
        "source_distinct_literal_urls":{d:len(u) for d,u in domains.items()},
        "elapsed_seconds":round(time.monotonic()-started,3),"publishable":False,
        "coverage_approved":False}
    print("GAL_PROBE "+json.dumps(report,ensure_ascii=False))
    if not report["slots_read"]:
        raise SystemExit("No archive could be read; diagnostic only.")

if __name__=="__main__":
    main()
