"""Verified annual geographic view from existing private calendar metadata."""
import gzip
import hashlib
import json
import os
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from hub.market.agency_query import AGENCIES
from hub.market.publisher_regions import CODES, REGION
from hub.market.subject_geography import classify, classify_primary, normalize
from hub.market.market_subject_geography import REVIEWED
from hub.market.market_region_drilldown import public_link, public_title
from hub.market.r2_market_cutover import assert_ready, build_store, create_verified, sha

SOURCE = "silver/market/multi-agency/calendar-2026-v1/manifest-run-51314745196.json"
EXPECTED = 921100
CHUNK = 5000
ROOT = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "market-calendar-view"
PREFIX = "gold/market/calendar-2026-geography-v1/"


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()


def combine(target, row):
    existing = target.get(row["url"])
    if existing is None:
        target[row["url"]] = dict(url=row["url"], title=row.get("title") or "",
            observed_at=row["observed_at"], agencies=set(row["agencies"]))
    else:
        existing["agencies"].update(row["agencies"])
        existing["observed_at"] = min(existing["observed_at"], row["observed_at"])
        if not existing["title"] and row.get("title"):
            existing["title"] = row["title"]


@lru_cache(maxsize=100000)
def geographic_title(title, reviewed=None):
    baseline = classify(title, None, reviewed=reviewed)
    result = classify_primary(title, None, reviewed=reviewed, baseline=baseline)
    region, primary, method, secondary = result
    if region not in CODES or any(country not in REGION for country in primary + secondary):
        raise ValueError("geographic contract")
    if primary and any(REGION[country] != region for country in primary):
        raise ValueError("principal region")
    if method in ("event_location", "primary_subject") and len(primary) != 1:
        raise ValueError("principal country")
    if set(primary) & set(secondary):
        raise ValueError("secondary country overlap")
    return region, primary, method, secondary, baseline[2]


def main():
    store = build_store()
    assert_ready(store)
    source_bytes = store.read(SOURCE)
    source = json.loads(source_bytes)
    if source["unique_urls"] != EXPECTED or source["pending_months"] or len(source["months"]) != 12:
        raise ValueError("calendar incomplete")
    records = {}
    for month in source["months"]:
        raw = store.read(month["key"])
        if sha(raw) != month["sha256"]:
            raise ValueError("source object hash")
        report = json.loads(gzip.decompress(raw))
        if len(report["rows"]) != month["records"]:
            raise ValueError("source count")
        for row in report["rows"]:
            combine(records, row)
        print("CALENDAR_VIEW_SOURCE", month["start"], len(records), flush=True)
    if len(records) != EXPECTED:
        raise ValueError("distinct URL reconciliation")
    months = [month["start"][:7] for month in source["months"]]
    agencies = [{"id": agency, "name": name} for agency, name, _, _ in AGENCIES]
    agency_indices = {agency["id"]: i for i, agency in enumerate(agencies)}
    cells, evidence = Counter(), Counter()
    groups = defaultdict(list)
    previous_ambiguous = resolved = withheld = 0
    for index, row in enumerate(records.values(), 1):
        title = row["title"]
        review = REVIEWED.get(row["url"])
        reviewed = review["country"] if review and normalize(review["title"]) == normalize(title) else None
        region, countries, method, secondary, baseline = geographic_title(title, reviewed)
        previous_ambiguous += baseline == "ambiguous"
        resolved += baseline == "ambiguous" and region != "XX"
        evidence[method] += 1
        month_index = months.index(row["observed_at"][:7])
        mask = sum(1 << agency_indices[a] for a in row["agencies"])
        if not mask:
            raise ValueError("missing agency")
        cells[month_index, mask, region] += 1
        link = public_link(row["url"])
        withheld += link is None
        groups[month_index, region].append([link, public_title(title) if link else None,
            mask, countries, method, secondary, row["observed_at"]])
        if index % 50000 == 0:
            print("CALENDAR_VIEW_CLASSIFIED", index, flush=True)
    if sum(cells.values()) != EXPECTED or sum(evidence.values()) != EXPECTED:
        raise ValueError("geographic total")
    ROOT.mkdir(parents=True, exist_ok=True)
    files = {}
    for (month, region), rows in sorted(groups.items()):
        rows.sort(key=lambda r: (r[6], r[0] or "", r[1] or ""), reverse=True)
        chunks = []
        for offset in range(0, len(rows), CHUNK):
            part = rows[offset:offset + CHUNK]
            filename = f"{months[month]}-{region.lower()}-{offset // CHUNK:03d}.json.gz"
            data = gzip.compress(compact(part), mtime=0)
            (ROOT / filename).write_bytes(data)
            chunks.append(dict(file=filename, count=len(part), sha256=sha(data)))
        files[f"{month}:{region}"] = dict(count=len(rows), chunks=chunks)
    cells_public = [[month, mask, region, count] for (month, mask, region), count in sorted(cells.items())]
    for month in range(12):
        for region in CODES:
            actual = sum(count for (m, _, r), count in cells.items() if m == month and r == region)
            if actual != files.get(f"{month}:{region}", {}).get("count", 0):
                raise ValueError("month-region reconciliation")
    evidence_public = {key: evidence[key] for key in
        ("context", "reviewed", "structured", "event_location", "primary_subject",
         "context_refined", "ambiguous", "insufficient")}
    summary = dict(schema=1, total=EXPECTED, periodStart="2026-01-01", periodEnd="2026-12-22",
        months=months, agencies=agencies, regionCodes=list(CODES), cells=cells_public, files=files,
        evidence=evidence_public, refinement=dict(previousAmbiguous=previous_ambiguous,
            resolved=resolved), withheld=withheld, basis="subject", headlineOnly=True,
        source=dict(runId=os.environ["GITHUB_RUN_ID"], inputSha256=sha(source_bytes),
            calendarRunId="51314745196"), iptcStatus="pending")
    data = compact(summary)
    (ROOT / "manifest.json").write_bytes(data)
    create_verified(store, PREFIX + sha(data) + ".json", data)
    print("CALENDAR_VIEW_COMPLETE", json.dumps(dict(total=EXPECTED, cells=len(cells_public),
        chunks=sum(len(v["chunks"]) for v in files.values()), evidence=evidence_public,
        regions=dict(Counter({code: sum(n for (_, _, region), n in cells.items()
            if region == code) for code in CODES})), withheld=withheld,
        manifestSha256=sha(data))), flush=True)


if __name__ == "__main__":
    main()
