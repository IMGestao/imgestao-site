"""Integrate authorized technical-ready agency metadata into the existing preview."""
import argparse
import datetime as dt
import gzip
import json
import os
from collections import Counter, defaultdict
from pathlib import Path

from hub.market.agency_candidate_pilot import CANDIDATES
from hub.market.market_region_drilldown import public_link, public_title
from hub.market.public_metadata import date_value
from hub.market.subject_geography import classify, classify_primary
from hub.market.r2_market_cutover import assert_ready, build_store, create_verified, sha

VALIDATION_RUN = "51436879276"
SOURCE_PREFIX = "gold/market/agency-candidates/validation-v1/runs/" + VALIDATION_RUN + "/"
EXPECTED_BASE = 921100
EXPECTED_PILOT = 227
SOURCE_SHA = "0edbf15a6b23a7fe5b82264ace909c673dcb888b132f8f6102b0b8de852974b6"


def compact(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def verified_ready(report, summary):
    rows = report["technical_ready"]
    if (report["source_sha256"] != SOURCE_SHA or summary["source_sha256"] != SOURCE_SHA
            or summary["run_id"] != VALIDATION_RUN or len(report["records"]) != 304
            or len(rows) != EXPECTED_PILOT or summary["unique_technical_ready"] != EXPECTED_PILOT
            or summary["already_in_annual"] != 0):
        raise ValueError("validation provenance or totals")
    seen = set()
    for row in rows:
        if (row["status"] != "technical_ready" or row["issues"]
                or public_link(row["url"]) is None or not public_title(row["title"])
                or row["url"] in seen or row["already_in_annual"]):
            raise ValueError("unapproved or duplicate reference")
        seen.add(row["url"])
    return rows


def agency_catalog(baseline, summaries):
    result = [dict(agency, coverage="annual", enabled=True) for agency in baseline]
    by_id = {item["agency"]: item for item in summaries}
    for spec in CANDIDATES:
        code, name = spec[:2]
        summary = by_id[code]
        ready = summary["counts"].get("technical_ready", 0)
        result.append(dict(id=code, name=name, coverage="pilot", enabled=ready>0,
            validatedCount=ready, sampleCount=summary["samples"],
            validationStatus="technical_ready" if ready else "review" if summary["samples"] else "no_samples"))
    if len(result) != 20 or len({agency["id"] for agency in result}) != 20:
        raise ValueError("agency identity")
    return result


def reference_date(row):
    published = date_value(str(row.get("published_at") or ""))
    observed = date_value(str(row.get("observed_at") or ""))
    value = published or observed
    if not value or value[:4] != "2026":
        raise ValueError("reference date")
    day = value[:10]
    if day > dt.datetime.now(dt.timezone.utc).date().isoformat():
        raise ValueError("future reference date")
    return day, "publication" if published else row.get("date_basis") or "collection_observation"


def extend_manifest(data, rows, summaries, existing_urls, directory, integration_run):
    if data.get("pilot", {}).get("validationRun") == VALIDATION_RUN:
        if data["total"] != EXPECTED_BASE + EXPECTED_PILOT or data["pilotTotal"] != EXPECTED_PILOT:
            raise ValueError("existing integration mismatch")
        return data, False
    if data["total"] != EXPECTED_BASE or len(data["agencies"]) != 6:
        raise ValueError("unexpected annual edition")
    baseline_end = data["periodEnd"]
    agencies = agency_catalog(data["agencies"], summaries)
    indices = {agency["id"]: i for i, agency in enumerate(agencies)}
    cells = Counter({(month, mask, region): count for month, mask, region, count in data["cells"]})
    additions = defaultdict(list)
    new_evidence = Counter()
    new_previous_ambiguous = new_resolved = 0
    latest = baseline_end
    for row in rows:
        if row["url"] in existing_urls:
            raise ValueError("overlap must be reconciled before adding another universe")
        existing_urls.add(row["url"])
        day, basis = reference_date(row)
        month = data["months"].index(day[:7])
        if not row["agencies"] or any(code not in indices for code in row["agencies"]):
            raise ValueError("agency membership")
        mask = sum(1 << indices[code] for code in set(row["agencies"]))
        baseline = classify(row["title"], None)
        region, primary, method, secondary = classify_primary(row["title"], None, baseline=baseline)
        if (region != row["region"] or primary != row["primary_countries"]
                or method != row["geography_method"] or secondary != row["secondary_countries"]):
            raise ValueError("geographic validation changed")
        new_previous_ambiguous += baseline[2] == "ambiguous"
        new_resolved += baseline[2] == "ambiguous" and region != "XX"
        cells[month, mask, region] += 1
        new_evidence[method] += 1
        additions[month, region].append([row["url"], public_title(row["title"]),
            mask, primary, method, secondary, day, basis])
        latest = max(latest, day)
    for (month, region), values in sorted(additions.items()):
        values.sort(key=lambda row: (row[6], row[0]), reverse=True)
        entry = data["files"].setdefault(f"{month}:{region}", dict(count=0, chunks=[]))
        filename = f"{data['months'][month]}-{region.lower()}-{len(entry['chunks']):03d}.json.gz"
        path = directory / filename
        raw = gzip.compress(compact(values), mtime=0)
        if path.exists() and path.read_bytes() != raw:
            raise ValueError("public metadata collision")
        path.write_bytes(raw)
        entry["chunks"].append(dict(file=filename, count=len(values), sha256=sha(raw)))
        entry["count"] += len(values)
    data.update(agencies=agencies, total=EXPECTED_BASE+len(rows),
        baselineTotal=EXPECTED_BASE, baselinePeriodEnd=baseline_end, pilotTotal=len(rows),
        source=dict(data.get("source", {}), baselineGeographyRunId=data.get("source", {}).get("runId"),
            runId=integration_run, pilotValidationRun=VALIDATION_RUN),
        periodEnd=latest,
        pilot=dict(validationRun=VALIDATION_RUN, integrationRun=integration_run,
            validatedAgencies=sum(agency.get("coverage")=="pilot" and agency["enabled"] for agency in agencies),
            rightsStatus="requires_review", coverage="pilot"),
        cells=[[month, mask, region, count] for (month, mask, region), count in sorted(cells.items())])
    for method, count in new_evidence.items():
        data["evidence"][method] += count
    data["refinement"]["previousAmbiguous"] += new_previous_ambiguous
    data["refinement"]["resolved"] += new_resolved
    if sum(cell[3] for cell in data["cells"]) != data["total"]:
        raise ValueError("integrated total")
    for key, entry in data["files"].items():
        month, region = key.split(":")
        expected = sum(n for m, _, r, n in data["cells"] if m == int(month) and r == region)
        if expected != entry["count"] or sum(chunk["count"] for chunk in entry["chunks"]) != expected:
            raise ValueError("region-month reconciliation")
    return data, True



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, required=True)
    args = parser.parse_args()
    directory = args.site / "public/observatorio/market/calendar-2026"
    store = build_store()
    assert_ready(store)
    report = json.loads(gzip.decompress(store.read(SOURCE_PREFIX+"report.json.gz")))
    summary = json.loads(store.read(SOURCE_PREFIX+"summary.json"))
    rows = verified_ready(report, summary)
    manifest_path = directory / "manifest.json"
    data = json.loads(manifest_path.read_bytes())
    urls = set()
    count = withheld = 0
    for entry in data["files"].values():
        for chunk in entry["chunks"]:
            raw = (directory / chunk["file"]).read_bytes()
            if sha(raw) != chunk["sha256"]:
                raise ValueError("existing public metadata hash")
            values = json.loads(gzip.decompress(raw))
            if len(values) != chunk["count"]:
                raise ValueError("existing public metadata count")
            for value in values:
                count += 1
                if value[0] is None:
                    withheld += 1
                else:
                    if value[0] in urls:
                        raise ValueError("existing duplicate URL")
                    urls.add(value[0])
    if count != data["total"] or withheld != data["withheld"]:
        raise ValueError("existing view total")
    updated, changed = extend_manifest(data, rows, summary["agencies"], urls, directory, os.environ["GITHUB_RUN_ID"])
    raw = compact(updated)
    if changed:
        manifest_path.write_bytes(raw)
        create_verified(store, "gold/market/agency-candidates/preview-integration-v1/"+sha(raw)+".json", raw)
    print("CANDIDATE_PREVIEW_INTEGRATED", json.dumps(dict(total=updated["total"],
        baseline=updated["baselineTotal"], pilot=updated["pilotTotal"],
        agencies=len(updated["agencies"]), active_agencies=sum(a["enabled"] for a in updated["agencies"]),
        validationRun=VALIDATION_RUN, changed=changed, manifest_sha256=sha(raw))), flush=True)


if __name__ == "__main__":
    main()
