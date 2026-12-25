"""Reproducible technical validation of the existing 14-agency pilot."""
import argparse
import datetime as dt
import gzip
import hashlib
import json
import os
import re
import time
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode, urljoin
from urllib.request import Request, build_opener
from urllib.robotparser import RobotFileParser

from hub.market.agency_candidate_pilot import CANDIDATES, agency_def, PREFIX as PILOT_PREFIX
from hub.market.agency_query import agency_scope
from hub.market.public_metadata import (
    allowed_url, public_dns, RestrictedRedirect, USER_AGENT, read_optional, date_value,
)
from hub.market.copyright_enrichment import extract_roles, MetadataParser
from hub.market.market_region_drilldown import public_link, public_title
from hub.market.subject_geography import classify_primary, normalize
from hub.market.publisher_regions import CODES, REGION
from hub.market.r2_market_cutover import build_store, assert_ready, create_verified, sha

SOURCE_KEY = PILOT_PREFIX + "runs/51247112389.json.gz"
SOURCE_SHA = "0edbf15a6b23a7fe5b82264ace909c673dcb888b132f8f6102b0b8de852974b6"
CALENDAR_KEY = "silver/market/multi-agency/calendar-2026-v1/manifest-run-51314745196.json"
PREFIX = "gold/market/agency-candidates/validation-v1/"
MAX_REQUESTS = 36
MAX_BYTES = 5 * 1024**2
HEAD_BYTES = 128 * 1024
BLOCKING_HTTP = {401, 403, 429, 503}
VERSION = sha(Path(__file__).read_bytes())[:16]
# Only the listing-path policy changed relative to this immutable validation batch.
LEGACY_VERSION = "ce63373bb68ba76b"


def unpack(raw):
    return json.loads(gzip.decompress(raw))


def source_report(store):
    raw = store.read(SOURCE_KEY)
    if sha(raw) != SOURCE_SHA:
        raise ValueError("source pilot checksum")
    report = unpack(raw)
    expected = {spec[0] for spec in CANDIDATES}
    if (report.get("schema") != 1 or report.get("sample_total") != 304
            or {a["agency"] for a in report["agencies"]} != expected
            or len(report["agencies"]) != len(expected)
            or sum(len(a["samples"]) for a in report["agencies"]) != 304):
        raise ValueError("source pilot reconciliation")
    if any(len(a["samples"]) != a["counts"]["sample"] for a in report["agencies"]):
        raise ValueError("agency sample mismatch")
    return report


class HeadMetadata(MetadataParser):
    def __init__(self):
        super().__init__()
        self.titles = []
        self.publication_dates = []
        self.canonicals = []
        self._title = False
        self._title_parts = []

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        attributes = dict(attrs)
        if tag == "title":
            self._title = True
            self._title_parts = []
        if tag == "meta":
            key = (attributes.get("property") or attributes.get("name") or "").lower()
            content = attributes.get("content", "").strip()
            if key in ("og:title", "twitter:title") and content:
                self.titles.append(content[:1200])
            if key in ("article:published_time", "datepublished", "pubdate", "date") and content:
                self.publication_dates.append(content[:100])
        if tag == "link" and "canonical" in attributes.get("rel", "").lower().split():
            self.canonicals.append(attributes.get("href", "")[:4096])

    def handle_data(self, data):
        super().handle_data(data)
        if self._title:
            self._title_parts.append(data[:1200])

    def handle_endtag(self, tag):
        super().handle_endtag(tag)
        if tag == "title" and self._title:
            self.titles.append(" ".join(self._title_parts)[:1200])
            self._title = False


def identity(url):
    parsed = urlsplit(url)
    query = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True)
             if not k.lower().startswith("utm_") and k.lower() not in ("fbclid", "gclid", "ref", "rss")]
    return urlunsplit(("", parsed.hostname.lower().removeprefix("www."),
                      parsed.path.rstrip("/"), urlencode(sorted(query)), ""))


def title_matches(expected, candidates):
    expected = normalize(expected)
    for title in candidates:
        candidate = normalize(title)
        if not candidate:
            continue
        if expected == candidate or expected in candidate:
            return True
        if SequenceMatcher(None, expected, candidate, autojunk=False).ratio() >= 0.85:
            return True
    return False


def structural_checks(row, spec):
    issues = []
    url = row.get("url", "")
    if not isinstance(url, str) or public_link(url) is None:
        issues.append("unsafe_public_link")
    else:
        host = (urlsplit(url).hostname or "").lower().rstrip(".")
        if host != str(row.get("publisher", "")).lower().rstrip("."):
            issues.append("publisher_url_mismatch")
        if not urlsplit(url).path.strip("/"):
            issues.append("not_article_url")
        scope = row.get("scope")
        if scope == "direct_domain":
            if agency_scope(host, "", agency_def(spec)) != "direct_domain":
                issues.append("agency_domain_mismatch")
            if row.get("method") == "listing" and not re.search(spec[7], urlsplit(url).path):
                issues.append("article_path_requires_review")
        elif scope != "explicit_credit":
            issues.append("missing_agency_evidence")
    title = row.get("title")
    if not isinstance(title, str) or not public_title(title):
        issues.append("invalid_display_title")
    observed = date_value(str(row.get("observed_at") or ""))
    published = date_value(str(row.get("published_at") or ""))
    if not observed:
        issues.append("invalid_observation_date")
    if row.get("published_at") and not published:
        issues.append("invalid_publication_date")
    period_date = published or observed
    if period_date and period_date[:4] != "2026":
        issues.append("outside_2026")
    return issues


class HeadReader:
    def __init__(self):
        self.calls = 0
        self.bytes = 0
        self.last = 0
        self.robots = {}
        self.blocked = set()

    def get(self, url, domains, delay=0.5):
        if not allowed_url(url, domains):
            raise ValueError("invalid metadata endpoint")
        public_dns(url)
        if self.calls >= MAX_REQUESTS or self.bytes >= MAX_BYTES:
            raise RuntimeError("metadata request budget")
        time.sleep(max(0, delay - (time.monotonic() - self.last)))
        self.calls += 1
        self.last = time.monotonic()
        request = Request(url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "identity"})
        with build_opener(RestrictedRedirect(domains)).open(request, timeout=15) as response:
            mime = response.headers.get_content_type()
            final = response.url
            data = response.read(min(HEAD_BYTES, MAX_BYTES - self.bytes))
        self.bytes += len(data)
        return data, mime, final

    def check(self, url, domains):
        parsed = urlsplit(url)
        origin = parsed.scheme + "://" + parsed.netloc
        if origin in self.blocked:
            return dict(status="access_unavailable", reason="source_blocked_in_batch")
        try:
            if origin not in self.robots:
                try:
                    raw, _, _ = self.get(origin + "/robots.txt", domains)
                except HTTPError as exc:
                    if exc.code not in (404, 410):
                        raise
                    raw = b""
                robot = RobotFileParser()
                robot.parse(raw.decode("utf-8", errors="replace").splitlines())
                if b"<html" in raw.lower():
                    return dict(status="access_unavailable", reason="invalid_robots_response")
                self.robots[origin] = robot
            robot = self.robots[origin]
            if not robot.can_fetch(USER_AGENT, url):
                return dict(status="access_unavailable", reason="robots_disallow")
            delay = robot.crawl_delay(USER_AGENT) or robot.crawl_delay("*") or 0.5
            rate = robot.request_rate(USER_AGENT) or robot.request_rate("*")
            if rate:
                delay = max(delay, rate.seconds / rate.requests)
            if delay > 5:
                return dict(status="access_unavailable", reason="crawl_delay_exceeds_batch_budget")
            raw, mime, final = self.get(url, domains, delay)
            if mime not in ("text/html", "application/xhtml+xml"):
                return dict(status="review", reason="unexpected_content_type")
            head = raw.decode("utf-8", errors="replace").split("</head>", 1)[0]
            metadata = HeadMetadata()
            metadata.feed(head)
            return dict(status="retrieved", final_url=final, titles=metadata.titles[:5],
                published=[d for value in metadata.publication_dates if (d := date_value(value))][:5],
                canonicals=[urljoin(final, value) for value in metadata.canonicals[:2]],
                claims=extract_roles(head), truncated=b"</head>" not in raw.lower())
        except HTTPError as exc:
            if exc.code in BLOCKING_HTTP:
                self.blocked.add(origin)
            return dict(status="access_unavailable", reason="http_" + str(exc.code))
        except Exception as exc:
            return dict(status="access_unavailable", reason=type(exc).__name__)


def assess(row, spec, http):
    issues = structural_checks(row, spec)
    headline = row.get("title") if isinstance(row.get("title"), str) else ""
    notes = []
    if http["status"] != "retrieved":
        issues.append(http.get("reason", "metadata_unavailable"))
    else:
        if not title_matches(headline, http["titles"]):
            issues.append("headline_not_confirmed")
        if identity(row["url"]) != identity(http["final_url"]):
            issues.append("redirect_identity_change")
        if any(public_link(value) is None or identity(value) != identity(row["url"])
               for value in http["canonicals"]):
            issues.append("canonical_identity_change")
        if row.get("scope") == "explicit_credit":
            host = urlsplit(row["url"]).hostname
            exact = any(claim["role"] in ("author", "source_organization") and
                agency_scope(host, claim["value"], agency_def(spec)) == "explicit_credit"
                for claim in http["claims"])
            if not exact:
                issues.append("credit_requires_review")
        published = date_value(str(row.get("published_at") or ""))
        if published and http["published"] and published[:10] not in {d[:10] for d in http["published"]}:
            issues.append("publication_date_differs")
        if http["truncated"]:
            notes.append("metadata_prefix_only")
    geography = classify_primary(headline, None)
    region, countries, method, secondary = geography
    if region not in CODES or any(REGION[c] != region for c in countries):
        raise ValueError("geographic contract")
    return dict(record_id=hashlib.sha256(row.get("url", "").encode()).hexdigest(),
        agency=spec[0], url=row.get("url"), title=public_title(headline),
        publisher=row.get("publisher"), scope=row.get("scope"),
        observed_at=row.get("observed_at"), published_at=row.get("published_at"),
        date_basis=row.get("date_basis"), method=row.get("method"),
        status="technical_ready" if not issues else "review",
        assessed_at=dt.datetime.now(dt.timezone.utc).isoformat(),
        issues=sorted(set(issues)), notes=notes, access_status=http["status"],
        region=region, primary_countries=countries, secondary_countries=secondary,
        geography_method=method, iptc_status="pending", rights_status="requires_review",
        license_evidence=[claim["value"] for claim in http.get("claims", []) if claim["role"]=="license"][:5])


def checkpoint_key(row, spec, version=VERSION):
    day = dt.datetime.now(dt.timezone.utc).date().isoformat()
    identity_hash = sha(json.dumps([spec[0], row], sort_keys=True).encode())
    return PREFIX + "checks/" + SOURCE_SHA[:16] + "/" + version + "/" + day + "/" + identity_hash + ".json"


def validate_agency(store, code):
    report = source_report(store)
    spec = next(spec for spec in CANDIDATES if spec[0] == code)
    samples = next(a["samples"] for a in report["agencies"] if a["agency"] == code)
    output_key = PREFIX + "runs/" + os.environ["GITHUB_RUN_ID"] + "/" + code + ".json.gz"
    previous = read_optional(store, output_key)
    if previous is not None:
        report = unpack(previous)
        summary = report["summary"]
        if (summary["source_sha256"] != SOURCE_SHA or summary["validator_version"] != VERSION
                or summary["agency"] != code or len(report["records"]) != len(samples)):
            raise ValueError("completed agency report mismatch")
        print("CANDIDATE_VALIDATION_AGENCY", json.dumps(summary), flush=True)
        return
    reader = HeadReader()
    results = []
    seen = set()
    for row in samples:
        if row["url"] in seen:
            results.append(dict(assess(row, spec, dict(status="review", reason="technical_duplicate")),
                                status="duplicate"))
            continue
        seen.add(row["url"])
        key = checkpoint_key(row, spec)
        cached = read_optional(store, key)
        if cached is None:
            legacy = read_optional(store, checkpoint_key(row, spec, LEGACY_VERSION))
            if legacy is not None:
                prior = json.loads(legacy)
                path_changed = row.get("method") != "listing" and "article_path_requires_review" in prior["issues"]
                if not path_changed:
                    cached = legacy
        if cached is not None:
            checked = json.loads(cached)
            if checked["record_id"] != hashlib.sha256(row["url"].encode()).hexdigest() or checked["agency"] != code:
                raise ValueError("checkpoint identity")
        else:
            issues = structural_checks(row, spec)
            if issues:
                http = dict(status="review", reason="structural_checks_failed")
            else:
                host = urlsplit(row["url"]).hostname
                domains = tuple(spec[3]) if row["scope"] == "direct_domain" else (host,)
                http = reader.check(row["url"], domains)
            checked = assess(row, spec, http)
            create_verified(store, key, json.dumps(checked, sort_keys=True, ensure_ascii=False).encode())
        results.append(checked)
    summary = dict(agency=code, samples=len(samples), counts=dict(Counter(r["status"] for r in results)),
        issues=dict(Counter(issue for row in results for issue in row["issues"])),
        regions=dict(Counter(row["region"] for row in results)), requests=reader.calls,
        downloaded_bytes=reader.bytes, source_sha256=SOURCE_SHA, validator_version=VERSION)
    payload = dict(schema=1, summary=summary, records=results)
    key = PREFIX + "runs/" + os.environ["GITHUB_RUN_ID"] + "/" + code + ".json.gz"
    create_verified(store, key, gzip.compress(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode(), mtime=0))
    print("CANDIDATE_VALIDATION_AGENCY", json.dumps(summary), flush=True)


def ready_records(records, annual_urls):
    ready = {}
    for row in records:
        if row["status"] != "technical_ready":
            continue
        url = row["url"]
        if url not in ready:
            ready[url] = dict(row, agencies=[], already_in_annual=url in annual_urls)
            ready[url].pop("agency")
        if row["agency"] not in ready[url]["agencies"]:
            ready[url]["agencies"].append(row["agency"])
    return list(ready.values())


def consolidate(store, directory):
    source_report(store)
    records, summaries = [], []
    for spec in CANDIDATES:
        key = PREFIX + "runs/" + os.environ["GITHUB_RUN_ID"] + "/" + spec[0] + ".json.gz"
        report = unpack(store.read(key))
        if report["schema"] != 1 or report["summary"]["source_sha256"] != SOURCE_SHA:
            raise ValueError("agency validation provenance")
        summaries.append(report["summary"])
        records.extend(report["records"])
    if len(records) != 304:
        raise ValueError("validation total")
    annual = json.loads(store.read(CALENDAR_KEY))
    annual_urls = set()
    for month in annual["months"]:
        raw = store.read(month["key"])
        if sha(raw) != month["sha256"]:
            raise ValueError("annual source hash")
        annual_urls.update(row["url"] for row in unpack(raw)["rows"])
    if len(annual_urls) != annual["unique_urls"]:
        raise ValueError("annual source total")
    unique_ready = ready_records(records, annual_urls)
    private = dict(schema=1, source_sha256=SOURCE_SHA, source_run="51247112389",
        validator_version=VERSION, records=records, technical_ready=unique_ready,
        source_activation=False, publishable=False)
    run_prefix = PREFIX + "runs/" + os.environ["GITHUB_RUN_ID"] + "/"
    create_verified(store, run_prefix + "report.json.gz",
        gzip.compress(json.dumps(private, sort_keys=True, ensure_ascii=False).encode(), mtime=0))
    summary = dict(schema=1, source_run="51247112389", source_sha256=SOURCE_SHA,
        run_id=os.environ["GITHUB_RUN_ID"], validator_version=VERSION,
        agencies=summaries, sample_associations=len(records),
        unique_sample_urls=len({row["url"] for row in records}),
        counts=dict(Counter(row["status"] for row in records)),
        unique_technical_ready=len(unique_ready),
        already_in_annual=sum(row["already_in_annual"] for row in unique_ready),
        new_technical_ready=sum(not row["already_in_annual"] for row in unique_ready),
        region_counts=dict(Counter(row["region"] for row in unique_ready)),
        rights_status="requires_review", iptc_status="pending",
        source_activation=False, publishable=False,
        requests=sum(a["requests"] for a in summaries),
        downloaded_bytes=sum(a["downloaded_bytes"] for a in summaries))
    if sum(summary["counts"].values()) != 304 or sum(summary["region_counts"].values()) != len(unique_ready):
        raise ValueError("summary reconciliation")
    directory.mkdir(parents=True, exist_ok=True)
    output = json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=2).encode()
    (directory / "candidate-validation-summary.json").write_bytes(output)
    create_verified(store, run_prefix + "summary.json", output)
    print("CANDIDATE_VALIDATION_COMPLETE", json.dumps(summary), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("preflight", "agency", "consolidate"))
    parser.add_argument("--agency", choices=[spec[0] for spec in CANDIDATES])
    args = parser.parse_args()
    store = build_store()
    assert_ready(store)
    if args.mode == "preflight":
        report = source_report(store)
        print("CANDIDATE_VALIDATION_SOURCE_VERIFIED", report["sample_total"], len(report["agencies"]), SOURCE_SHA)
    elif args.mode == "agency":
        if not args.agency:
            parser.error("--agency is required")
        validate_agency(store, args.agency)
    else:
        consolidate(store, Path(os.environ["RUNNER_TEMP"]) / "candidate-validation")


if __name__ == "__main__":
    main()
