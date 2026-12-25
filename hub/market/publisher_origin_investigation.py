"""Bounded editorial-origin investigation for the existing weekly private corpus."""
import concurrent.futures as futures
import ipaddress
import json
import os
import re
import socket
import time
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, urljoin
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from urllib.robotparser import RobotFileParser

from hub.market import publisher_regions as geo
from hub.market import agency_week_gold as week
from hub.market.public_publisher_index import destination
from hub.market.r2_market_cutover import build_store, assert_ready, create_verified, sha

VERSION = "editorial-origin-v3"
EXPECTED_UNKNOWN = 1742
MAX_BYTES = 65536
PATHS = ("/about", "/contact", "/expediente", "/about-us", "/contact-us", "/sobre", "/quem-somos")
AGENT = "IMEditorialOrigin/1.0"
CHUNK = 25
COUNTRIES = {"united states": "US", "united states of america": "US",
             "united kingdom": "GB", "brasil": "BR", "brazil": "BR",
             "portugal": "PT", "france": "FR", "germany": "DE",
             "deutschland": "DE", "canada": "CA", "india": "IN",
             "indonesia": "ID", "australia": "AU", "japan": "JP",
             "japão": "JP", "españa": "ES", "spain": "ES",
             "italy": "IT", "italia": "IT", "mexico": "MX", "méxico": "MX"}

def country_code(value):
    import pycountry
    if isinstance(value, dict):
        value = value.get("name") or value.get("@id")
    if not isinstance(value, str) or len(value) > 100:
        return None
    value = value.strip()
    if value.lower() in COUNTRIES:
        return COUNTRIES[value.lower()]
    if len(value) == 2:
        return value.upper() if pycountry.countries.get(alpha_2=value.upper()) else None
    try:
        return pycountry.countries.lookup(value).alpha_2
    except LookupError:
        return None

def exact_host(value, host):
    try:
        u = urlsplit(value)
        return u.scheme in ("http", "https") and not u.username and u.port in (None, 80, 443) and geo.hostname(value) == host
    except (ValueError, TypeError):
        return False

def structured_evidence(obj, host):
    """Only explicit news organization identities with their own site and address."""
    found = set()
    if isinstance(obj, list):
        for item in obj:
            found.update(structured_evidence(item, host))
    elif isinstance(obj, dict):
        types = obj.get("@type", [])
        if isinstance(types, str):
            types = [types]
        if any(t in ("NewsMediaOrganization", "NewsOrganization", "Newspaper") for t in types) and exact_host(obj.get("url", ""), host):
            addresses = obj.get("address", [])
            if isinstance(addresses, dict):
                addresses = [addresses]
            if isinstance(addresses, list):
                for address in addresses:
                    if isinstance(address, dict) and (code := country_code(address.get("addressCountry"))):
                        found.add(code)
        for value in obj.values():
            if isinstance(value, (list, dict)):
                found.update(structured_evidence(value, host))
    return found

class Metadata(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_ld = False
        self.parts = []
        self.objects = []
        self.lang = None
        self.text = []
        self.skip = 0
        self.links = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style", "noscript"):
            self.skip += 1
        if tag == "a" and isinstance(a.get("href"), str) and len(self.links) < 300:
            self.links.append(a["href"])
        if tag == "html":
            self.lang = (a.get("lang") or "")[:20]
        if tag == "script" and (a.get("type") or "").lower() == "application/ld+json":
            self.in_ld = True
            self.parts = []
    def handle_data(self, data):
        if self.in_ld:
            self.parts.append(data)
        if not self.skip:
            self.text.append(data[:1000])
    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self.skip = max(0, self.skip - 1)
        if tag == "script" and self.in_ld:
            try:
                self.objects.append(json.loads("".join(self.parts)))
            except (ValueError, RecursionError):
                pass
            self.in_ld = False

class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old, new = urlsplit(req.full_url), urlsplit(newurl)
        if (new.scheme != "https" or new.username or new.password or new.port not in (None, 443)
            or geo.hostname(req.full_url) != geo.hostname(newurl)
            or new.path.rstrip("/") != old.path.rstrip("/") or new.query or new.fragment
            or not public_host(new.hostname or "")):
            raise ValueError("redirect outside approved destination")
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def public_host(host):
    if (not re.fullmatch(r"[a-z0-9.-]+", host) or
        geo.hostname("https://" + host) != host.removeprefix("www.") or host != host.lower()):
        return False
    try:
        ips = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        return bool(ips) and all(ipaddress.ip_address(x[4][0]).is_global for x in ips)
    except (OSError, ValueError):
        return False

def approved_path(path):
    return (path in ("/", "/robots.txt") + PATHS or
            (len(path) <= 160 and re.fullmatch(r"/[a-zA-Z0-9/_-]+", path) is not None
             and re.search(r"about|contact|sobre|contato|expediente|impressum|imprint|quem-somos|redacao|redaction|redaccion|nous-joindre|kontakt", path, re.I)
             and "//" not in path))

def get_page(host, path):
    if not public_host(host) or not approved_path(path):
        raise ValueError("unsafe destination")
    req = Request("https://" + host + path, headers={"User-Agent": AGENT, "Accept": "text/html,text/plain"})
    with build_opener(SafeRedirect()).open(req, timeout=8) as res:
        data = res.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("response too large")
        return data.decode("utf-8", errors="replace")

def decide(codes, directory_codes=()):
    codes = set(codes)
    directory_codes = set(directory_codes)
    all_codes = codes | directory_codes
    if len(all_codes) > 1:
        return None, "conflict"
    if len(codes) == 1:
        return next(iter(codes)), "institutional_candidate"
    if len(directory_codes) == 1:
        return next(iter(directory_codes)), "directory_candidate"
    return None, "unknown"

def investigate(host):
    # Country suffix and language are retained as hints only.
    suffix = host.rsplit(".", 1)[-1].upper()
    hints = {"suffix": suffix if country_code(suffix) else None}
    evidence, failures, codes = [], Counter(), set()
    try:
        robots = RobotFileParser()
        try:
            robots.parse(get_page(host, "/robots.txt").splitlines())
        except HTTPError as exc:
            if exc.code not in (404, 410):
                raise
            # An absent robots file has no published exclusion rules.
            robots.parse([])
    except Exception as exc:
        return dict(host=host, country=None, status="access_unavailable", hints=hints,
                    evidence=[], failures={type(exc).__name__: 1})
    for path in PATHS:
        url = "https://" + host + path
        if not robots.can_fetch(AGENT, url):
            failures["robots_disallowed"] += 1
            continue
        try:
            parser = Metadata()
            parser.feed(get_page(host, path))
            if parser.lang:
                hints["language"] = parser.lang
            current = set()
            for obj in parser.objects:
                current.update(structured_evidence(obj, host))
            # Explicit country near an editorial address marker is a candidate only.
            lines = " ".join(parser.text)
            for match in re.finditer(r"\b(?:editorial office|newsroom|redação|redacao|redacción|rédaction|postal address|endereço editorial)\b", lines, re.I):
                context = lines[match.end():match.end()+180].casefold()
                for name, code in COUNTRIES.items():
                    if len(name) > 3 and re.search(r"\b" + re.escape(name) + r"\b", context):
                        current.add(code)
            for code in sorted(current):
                evidence.append(dict(type="institutional_page_candidate", country=code, url=url))
            codes.update(current)
        except Exception as exc:
            failures[("http_" + str(exc.code)) if isinstance(exc, HTTPError) else type(exc).__name__] += 1
    country, status = decide(codes)
    return dict(host=host, country=country, status=status, hints=hints,
                evidence=evidence, failures=dict(failures))

def investigate_extra(host, prior):
    """Follow institutional links discovered on the public home page, within robots rules."""
    if prior.get("country") or prior["status"] != "unknown" or "http_429" in prior.get("failures", {}):
        return prior
    evidence = list(prior.get("evidence", []))
    failures = Counter(prior.get("failures", {}))
    codes = set()
    try:
        robots = RobotFileParser()
        try:
            robots.parse(get_page(host, "/robots.txt").splitlines())
        except HTTPError as exc:
            if exc.code not in (404, 410):
                raise
            robots.parse([])
        if not robots.can_fetch(AGENT, "https://" + host + "/"):
            failures["robots_disallowed"] += 1
            return dict(prior, failures=dict(failures))
        home = Metadata()
        home.feed(get_page(host, "/"))
        paths = []
        for link in home.links:
            try:
                target = urlsplit(urljoin("https://" + host + "/", link))
                path = target.path
                if (target.scheme != "https" or target.username or target.password or
                    target.port not in (None, 443) or target.query or target.fragment or
                    geo.hostname(target.geturl()) != host or not approved_path(path) or
                    path in ("/", "/robots.txt") or path in paths):
                    continue
                paths.append(path)
            except ValueError:
                continue
            if len(paths) >= 4:
                break
        for path in ["/"] + paths:
            url = "https://" + host + path
            if not robots.can_fetch(AGENT, url):
                failures["robots_disallowed"] += 1
                continue
            try:
                page = home if path == "/" else Metadata()
                if path != "/":
                    page.feed(get_page(host, path))
                current = set()
                for obj in page.objects:
                    current.update(structured_evidence(obj, host))
                # An explicit editorial address on an institutional page is a candidate.
                text = " ".join(page.text).casefold()
                for match in re.finditer(r"\b(?:editorial office|newsroom|redação|redacao|redacción|rédaction|postal address|endereço editorial|impressum)\b", text):
                    context = text[match.end():match.end()+220]
                    for name, code in COUNTRIES.items():
                        if len(name) > 3 and re.search(r"\b" + re.escape(name) + r"\b", context):
                            current.add(code)
                for code in sorted(current):
                    evidence.append(dict(type="institutional_page_candidate", country=code, url=url))
                codes.update(current)
            except HTTPError as exc:
                failures["http_" + str(exc.code)] += 1
                if exc.code == 429:
                    break
            except Exception as exc:
                failures[type(exc).__name__] += 1
    except HTTPError as exc:
        failures["http_" + str(exc.code)] += 1
    except Exception as exc:
        failures[type(exc).__name__] += 1
    country, status = decide(codes)
    return dict(prior, country=country, status=status, evidence=evidence, failures=dict(failures))

def baseline(store, external):
    raw = store.read("silver/market/market-qualification-202611-v3.json.gz")
    if sha(raw) != geo.CATALOG_SHA:
        raise ValueError("catalog hash")
    directory = geo.directory_index(week.unpacked(raw)["candidates"])
    config = json.loads(Path(geo.__file__).with_name("publisher_regions.json").read_text())
    verified = {**config["verified"], **{h: v[0] for h, v in config["additional"].items()}}
    for host, countries in external.items():
        zones = {geo.REGION.get(c, "XX") for c in countries}
        if host in directory:
            zones.add(directory[host])
        directory[host] = next(iter(zones)) if len(zones) == 1 else "XX"
    sources, hashes = week.read_week(store)
    groups, counts = Counter(), Counter()
    for source in sources.values():
        zone, basis = geo.locate(source["url"], verified, directory)
        counts[basis] += 1
        if zone == "XX":
            host = geo.hostname(source["url"])
            groups[host or "(invalid)"] += 1
    if len(sources) != 14203 or counts["unknown"] != EXPECTED_UNKNOWN:
        print("ORIGIN_BASELINE_MISMATCH", json.dumps(dict(total=len(sources), counts=dict(counts))), flush=True)
        raise ValueError("baseline differs from requested edition")
    return groups, counts, hashes

def read_optional(store, key):
    try:
        return store.read(key)
    except Exception as exc:
        if getattr(exc, "response", {}).get("ResponseMetadata", {}).get("HTTPStatusCode") == 404:
            return None
        raise

def run(store, external, investigate_fn=investigate):
    groups, counts, hashes = baseline(store, external)
    ordered = sorted(groups, key=lambda host: (-groups[host], host))
    fingerprint = sha(json.dumps([VERSION, hashes, sorted(groups.items())], sort_keys=True).encode())
    prefix = "silver/market/editorial-origin/" + fingerprint + "/"
    prior_fingerprint = sha(json.dumps(["editorial-origin-v2", hashes, sorted(groups.items())], sort_keys=True).encode())
    prior_prefix = "silver/market/editorial-origin/" + prior_fingerprint + "/"
    results = []
    for offset in range(0, len(ordered), CHUNK):
        hosts = ordered[offset:offset + CHUNK]
        key = prefix + f"chunk-{offset:05d}.json"
        raw = read_optional(store, key)
        if raw is not None:
            saved = json.loads(raw)
            if saved["fingerprint"] != fingerprint or [r["host"] for r in saved["results"]] != hosts:
                raise ValueError("checkpoint mismatch")
            batch = saved["results"]
        else:
            prior_raw = read_optional(store, prior_prefix + f"chunk-{offset:05d}.json")
            if prior_raw is None:
                raise ValueError("missing prior checkpoint")
            prior = json.loads(prior_raw)
            if prior["fingerprint"] != prior_fingerprint or [r["host"] for r in prior["results"]] != hosts:
                raise ValueError("prior checkpoint mismatch")
            with futures.ThreadPoolExecutor(max_workers=6) as pool:
                batch = list(pool.map(lambda r: investigate_extra(r["host"], r) if r["host"] != "(invalid)" else r,
                                      prior["results"]))
            raw = json.dumps(dict(fingerprint=fingerprint, results=batch), sort_keys=True, ensure_ascii=False).encode()
            create_verified(store, key, raw)
        results.extend(batch)
        print("ORIGIN_CHECKPOINT", len(results), "of", len(ordered), flush=True)
    by_status, by_region, failure_hosts = Counter(), Counter(), Counter()
    for row in results:
        n = groups[row["host"]]
        by_status[row["status"]] += n
        for reason in row.get("failures", {}):
            failure_hosts[reason] += 1
        region = geo.REGION.get(row.get("country"), "XX")
        by_region[region] += n
    if sum(by_status.values()) != EXPECTED_UNKNOWN or sum(by_region.values()) != EXPECTED_UNKNOWN:
        raise ValueError("count reconciliation")
    report = dict(version=VERSION, fingerprint=fingerprint, observed=14203,
                  baseline=dict(counts), unknown_news=EXPECTED_UNKNOWN, unknown_hosts=len(ordered),
                  news_by_status=dict(by_status), news_by_proposed_region=dict(by_region),
                  domains_by_failure_reason=dict(failure_hosts),
                  publishable=False, bigquery_queries=0, source_hashes=hashes,
                  limitations=["Institutional candidates require review", "Suffix and language are hints only",
                               "Inaccessible sites remain unknown", "Baseline public index may change"])
    payload = json.dumps(report, ensure_ascii=False, sort_keys=True).encode()
    create_verified(store, prefix + "report-" + sha(payload) + ".json", payload)
    print("ORIGIN_INVESTIGATION_VERIFIED", json.dumps(report, ensure_ascii=True), sha(payload), flush=True)
    return report

def main():
    try:
        store = build_store()
        assert_ready(store)
        external = json.loads(destination().read_text())
        run(store, external)
    except Exception as exc:
        print("ORIGIN_INVESTIGATION_BLOCKED", type(exc).__name__, flush=True)
        raise SystemExit(1) from None

if __name__ == "__main__":
    main()
