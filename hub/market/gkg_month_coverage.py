"""Measure availability in the GDELT GKG v1 index for the November pilot."""
import argparse
import hashlib
import io
import json
import re
import time
import zipfile
from collections import Counter
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from discovery_poc import SOURCES

INDEX = "https://data.gdeltproject.org/gkg/"
INDEX_DOC = INDEX + "index.html"
MONTH = "2026-11"
DATES = tuple(f"202611{day:02}" for day in range(1, 31))
DOMAINS = tuple(domain for _, domain, _ in SOURCES)
MIB = 1024 * 1024
MAX_DOWNLOAD = 48 * MIB
MAX_MONTH = 850 * MIB
MAX_UNCOMPRESSED = 512 * MIB
STOP_HTTP = {401, 403, 429, 503}


class ProbeError(ValueError):
    pass


class DownloadBudget:
    def __init__(self):
        self.used = 0

    def receive(self, response):
        data = bytearray()
        while True:
            remaining = min(MAX_MONTH - self.used, MAX_DOWNLOAD + 1 - len(data))
            if remaining <= 0:
                raise ProbeError("download_budget_reached")
            chunk = response.read(min(remaining, MIB))
            if not chunk:
                return data
            self.used += len(chunk)
            data.extend(chunk)
            if len(data) > MAX_DOWNLOAD:
                raise ProbeError("archive_too_large")


def article_domain(raw_url):
    try:
        url = urlsplit(raw_url.decode("utf-8"))
        if url.scheme in ("http", "https") and url.hostname:
            return url.hostname.rstrip(".").removeprefix("www.")
    except ValueError:
        pass
    return None


def scan_archive(payload, day):
    matches = {domain: Counter() for domain in DOMAINS}
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        members = archive.infolist()
        if len(members) != 1 or members[0].filename.lower() != f"{day}.gkg.csv":
            raise ProbeError("unexpected_zip_entries")
        if members[0].file_size > MAX_UNCOMPRESSED:
            raise ProbeError("archive_member_too_large")
        count = 0
        with archive.open(members[0]) as lines:
            for line in lines:
                columns = line.rstrip(b"\r\n").split(b"\t")
                if columns[0].upper() == b"DATE" and not count:
                    if columns[-1].upper() != b"SOURCEURLS":
                        raise ProbeError("unexpected_gkg_header")
                    continue
                if len(columns) != 11 or not re.fullmatch(rb"\d{8}", columns[0]):
                    raise ProbeError("unexpected_gkg_row")
                count += 1
                for raw_url in columns[-1].split(b"<UDIV>"):
                    domain = article_domain(raw_url)
                    if domain in matches:
                        # Identical index strings only. A literal URL hash is not a publisher canonical ID.
                        digest = hashlib.sha256(raw_url).digest()
                        matches[domain][digest] += 1
        if not count:
            raise ProbeError("empty_gkg_archive")
    return matches


def fetch_day(day, md5, budget):
    request = Request(
        INDEX + f"{day}.gkg.csv.zip",
        headers={"User-Agent": "IM-Knowledge-Hub-Monthly-Coverage/1.0"},
    )
    with urlopen(request, timeout=35) as response:
        data = budget.receive(response)
    if hashlib.md5(data, usedforsecurity=False).hexdigest() != md5:
        raise ProbeError("checksum_mismatch")
    return scan_archive(data, day)


def save_report(output, archives, hits, repeats, budget):
    scanned = sum(a["status"] == "verified" for a in archives)
    report = {
        "schema_version": 1,
        "month": MONTH,
        "provider": "The GDELT Project",
        "manifest": INDEX_DOC,
        "scope": "gkg_v1_index_release_days",
        "basis": "index_release_day_not_verified_publisher_publication_day",
        "archive_days_expected": len(DATES),
        "archive_days_read": scanned,
        "compressed_bytes_read": budget.used,
        "archives": archives,
        "sources": [{
            "domain": domain,
            "days_observed": len(hits[domain]) if scanned else None,
            "observed_days": hits[domain],
            "identical_index_url_repetitions": (
                repeats[domain].total() - len(repeats[domain]) if scanned else None
            ),
        } for domain in DOMAINS],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def run(output):
    manifest = json.loads(Path(__file__).with_name("gkg_daily_november_manifest.json").read_text(encoding="utf-8"))
    if set(manifest) != set(DATES) or not all(re.fullmatch(r"[a-f0-9]{32}", md5) for md5 in manifest.values()):
        raise RuntimeError("Invalid pinned official manifest")
    budget = DownloadBudget()
    archives = []
    hits = {domain: [] for domain in DOMAINS}
    repeats = {domain: Counter() for domain in DOMAINS}
    paused = None
    for day in DATES:
        if paused:
            archives.append({"day": day, "status": "not_attempted", "reason": paused})
            continue
        time.sleep(2)
        try:
            matches = fetch_day(day, manifest[day], budget)
        except HTTPError as error:
            error.close()
            reason = f"http_{error.code}"
            if error.code in STOP_HTTP:
                paused = reason
        except ProbeError as error:
            reason = str(error)
            if reason == "download_budget_reached":
                paused = reason
        except (OSError, zipfile.BadZipFile, RuntimeError):
            reason = "unreadable_archive"
        else:
            archives.append({"day": day, "status": "verified"})
            for domain, urls in matches.items():
                if urls:
                    hits[domain].append(day)
                    repeats[domain].update(urls)
            save_report(output, archives, hits, repeats, budget)
            print(day, "verified", flush=True)
            continue
        archives.append({"day": day, "status": "unavailable", "reason": reason})
        save_report(output, archives, hits, repeats, budget)
        print(day, reason, flush=True)
    save_report(output, archives, hits, repeats, budget)
    return 0 if all(a["status"] == "verified" for a in archives) else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    raise SystemExit(run(parser.parse_args().output))
