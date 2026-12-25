"""Bounded public metadata ingestion for the existing private market R2 bucket."""
import datetime as dt
import gzip
import hashlib
import io
import ipaddress
import json
import os
import re
import socket
import time
import zipfile
from collections import Counter
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urlsplit, urljoin, parse_qsl
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.robotparser import RobotFileParser
from defusedxml import ElementTree as ET

from hub.market.agency_query import AGENCIES
from hub.market.news_contract import normalize
from hub.market.r2_market_cutover import build_store, assert_ready, create_verified, sha

USER_AGENT = "IMKnowledgeHub/1.0"
PREFIX = "silver/market/public-metadata/v1/"
DOMAINS = {domain: agency for agency, _, domains, _ in AGENCIES for domain in domains}
MAX_REQUESTS = 48
MAX_DOWNLOAD = 64 * 1024**2
MAX_XML = 4 * 1024**2
MAX_RECORDS = 1000
MAX_EXPANDED = 64 * 1024**2


def allowed_url(url, domains):
    try:
        p = urlsplit(url)
        host = (p.hostname or "").lower().rstrip(".")
        return (p.scheme in ("https", "http") and p.port in (None, 80, 443)
                and not p.username and not p.password and len(url) <= 4096
                and not any(c.isspace() or ord(c) < 32 for c in url)
                and "\\" not in url and any(host == d or host.endswith("." + d) for d in domains)
                and not any(any(k in name.casefold() for k in
                    ("token", "secret", "password", "signature", "session", "api_key", "authorization"))
                    for name, _ in parse_qsl(p.query, keep_blank_values=True)))
    except ValueError:
        return False


def public_dns(url):
    host = urlsplit(url).hostname
    addresses = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
        raise ValueError("non-public destination")


class RestrictedRedirect(HTTPRedirectHandler):
    def __init__(self, domains):
        self.domains = domains
    def redirect_request(self, request, fp, code, message, headers, newurl):
        if not allowed_url(newurl, self.domains):
            raise ValueError("redirect outside source")
        public_dns(newurl)
        return super().redirect_request(request, fp, code, message, headers, newurl)


class Fetcher:
    def __init__(self):
        self.calls = 0
        self.bytes = 0
        self.last_call = 0
    def fetch(self, url, domains, limit=MAX_XML):
        if not allowed_url(url, domains):
            raise ValueError("invalid endpoint")
        if self.calls >= MAX_REQUESTS or self.bytes >= MAX_DOWNLOAD:
            raise RuntimeError("request budget exhausted")
        public_dns(url)
        time.sleep(max(0, 0.5 - (time.monotonic() - self.last_call)))
        self.calls += 1
        self.last_call = time.monotonic()
        request = Request(url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "identity"})
        with build_opener(RestrictedRedirect(domains)).open(request, timeout=20) as response:
            data = response.read(min(limit, MAX_DOWNLOAD - self.bytes) + 1)
        self.bytes += len(data)
        if len(data) > limit or self.bytes > MAX_DOWNLOAD:
            raise ValueError("download limit exceeded")
        return data


def text(node, name):
    for child in node:
        if child.tag.rsplit("}", 1)[-1] == name:
            return "".join(child.itertext()).strip()
    return ""


def date_value(value):
    if not value:
        return None
    try:
        stamp = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        try:
            stamp = parsedate_to_datetime(value)
        except (TypeError, ValueError):
            return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=dt.timezone.utc)
    return stamp.astimezone(dt.timezone.utc).isoformat()


def parse_xml(data, kind):
    root = ET.fromstring(data)
    records, children = [], []
    root_kind = root.tag.rsplit("}", 1)[-1]
    if root_kind == "sitemapindex":
        children = [text(n, "loc") for n in root if n.tag.rsplit("}", 1)[-1] == "sitemap"]
        return records, children
    for node in root.iter():
        tag = node.tag.rsplit("}", 1)[-1]
        if tag not in ("item", "entry", "url"):
            continue
        if tag == "url":
            url = text(node, "loc")
            title = ""
            published = None
            for n in node.iter():
                if n.tag.endswith("}title"):
                    title = "".join(n.itertext()).strip()
                if n.tag.endswith("}publication_date"):
                    published = date_value(n.text or "")
        else:
            url = text(node, "link")
            for n in node:
                if n.tag.rsplit("}", 1)[-1] == "link" and n.get("rel", "alternate") == "alternate":
                    url = n.get("href", url)
            title = text(node, "title")
            published = date_value(text(node, "pubDate") or text(node, "published"))
        categories = [("".join(n.itertext()).strip() or n.get("term", ""))[:120]
                      for n in node if n.tag.rsplit("}", 1)[-1] == "category"][:10]
        records.append(dict(url=url, title=title[:1200], published_at=published,
                            publisher_categories=categories, collected_via=kind))
        if len(records) >= MAX_RECORDS:
            break
    return records, children


class FeedLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "link" and a.get("type", "").lower() in ("application/rss+xml", "application/atom+xml"):
            self.urls.append(a.get("href", ""))


def gkg_records(data):
    records = []
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if len(archive.infolist()) != 1 or sum(i.file_size for i in archive.infolist()) > MAX_EXPANDED:
            raise ValueError("archive expansion limit")
        with archive.open(archive.infolist()[0]) as source:
            for line in source:
                if len(line) > 2 * 1024**2:
                    raise ValueError("GKG row limit")
                fields = line.decode("utf-8", errors="replace").rstrip("\n").split("\t", 5)
                if len(fields) < 5 or fields[2] != "1" or not allowed_url(fields[4], DOMAINS):
                    continue
                records.append(dict(url=fields[4], title="", published_at=None,
                                    publisher_categories=[], collected_via="gdelt_gkg"))
                if len(records) >= MAX_RECORDS:
                    break
    return records


def read_optional(store, key):
    try:
        return store.read(key)
    except Exception as exc:
        if getattr(exc, "response", {}).get("ResponseMetadata", {}).get("HTTPStatusCode") != 404:
            raise
        return None


def persist(store, rows, now):
    counts = Counter()
    seen = set()
    for row in rows:
        if not allowed_url(row["url"], DOMAINS):
            counts["rejected"] += 1
            continue
        row["url"] = row["url"].split("#", 1)[0]
        host = urlsplit(row["url"]).hostname.lower().rstrip(".")
        agency = next(a for domain, a in DOMAINS.items() if host == domain or host.endswith("." + domain))
        record = normalize(dict(row, source_id="public_market", publisher=host, observed_at=now))
        if record["validation_status"] != "verified":
            counts["rejected"] += 1
            continue
        # The stable URL identifier joins the alternative collectors and existing editions.
        record["record_id"] = hashlib.sha256(row["url"].encode()).hexdigest()
        record["agencies"] = [agency]
        record["collected_via"] = row["collected_via"]
        record["publisher_categories"] = row.get("publisher_categories", [])
        stable = {k: v for k, v in record.items() if k != "observed_at"}
        fingerprint = sha(json.dumps(stable, sort_keys=True).encode())
        key = PREFIX + "records/" + record["record_id"][:2] + "/" + record["record_id"] + "/" + fingerprint + ".json.gz"
        if key in seen:
            counts["duplicates_in_batch"] += 1
            continue
        seen.add(key)
        if read_optional(store, key) is not None:
            counts["existing"] += 1
            continue
        data = gzip.compress(json.dumps(record, sort_keys=True, ensure_ascii=False).encode(), mtime=0)
        create_verified(store, key, data)
        counts["created"] += 1
        counts[row["collected_via"]] += 1
    return dict(counts)


def collect_source(fetcher, domain):
    domains = (domain,)
    base = "https://" + domain + "/"
    report = dict(domain=domain, rss=0, sitemap=0, errors=[])
    rows = []
    robots_data = fetcher.fetch(urljoin(base, "robots.txt"), domains)
    robots = RobotFileParser()
    robots.parse(robots_data.decode("utf-8", errors="replace").splitlines())
    maps = [line.split(":", 1)[1].strip() for line in robots_data.decode("utf-8", errors="replace").splitlines()
            if line.lower().startswith("sitemap:")][:2]
    feeds = []
    if domain == "agenciabrasil.ebc.com.br":
        feeds = [urljoin(base, "rss/ultimasnoticias/feed.xml")]
    if robots.can_fetch(USER_AGENT, base):
        try:
            parser = FeedLinks()
            parser.feed(fetcher.fetch(base, domains).decode("utf-8", errors="replace"))
            feeds += [urljoin(base, u) for u in parser.urls]
        except Exception as exc:
            report["errors"].append("feed_discovery:" + type(exc).__name__)
    queue = [("rss", u, 0) for u in dict.fromkeys(feeds)][:2] + [("sitemap", u, 0) for u in maps]
    visited = set()
    for kind, url, depth in queue:
        if len(visited) >= 5:
            break
        if url in visited or not allowed_url(url, domains) or not robots.can_fetch(USER_AGENT, url):
            continue
        visited.add(url)
        try:
            data = fetcher.fetch(url, domains)
            if data[:2] == b"\x1f\x8b":
                with gzip.GzipFile(fileobj=io.BytesIO(data)) as archive:
                    data = archive.read(MAX_XML + 1)
                if len(data) > MAX_XML:
                    raise ValueError("expanded XML limit")
            records, children = parse_xml(data, kind)
            rows += records
            report[kind] += len(records)
            if depth < 1:
                queue += [(kind, child, depth + 1) for child in children[:2]]
        except Exception as exc:
            report["errors"].append(kind + ":" + type(exc).__name__)
    return rows, report


def select_balanced(rows, limit=200, store=None):
    """Share the bounded batch across collection methods and agency domains."""
    groups = {}
    for row in rows:
        if not allowed_url(row["url"], DOMAINS):
            continue
        host = urlsplit(row["url"]).hostname.lower().rstrip(".")
        agency = next(a for domain, a in DOMAINS.items() if host == domain or host.endswith("." + domain))
        groups.setdefault((row["collected_via"], agency), []).append(row)
    progress = []
    for group, values in groups.items():
        digest = sha(json.dumps(values, sort_keys=True).encode())
        prefix = PREFIX + "cursors/" + digest + "/"
        offset = 0
        if store is not None:
            result = store.client.list_objects_v2(Bucket=store.bucket, Prefix=prefix, MaxKeys=1000)
            if result.get("IsTruncated"):
                raise RuntimeError("cursor listing limit")
            offset = max((int(item["Key"].rsplit("/", 1)[-1].split(".")[0])
                          for item in result.get("Contents", [])), default=0)
        groups[group] = values[offset:]
        progress.append((group, prefix, offset))
    selected = []
    index = 0
    while len(selected) < limit:
        current = [values[index] for values in groups.values() if index < len(values)]
        if not current:
            break
        selected.extend(current[:limit - len(selected)])
        index += 1
    if store is None:
        return selected
    return selected, progress


def main():
    store = build_store()
    assert_ready(store)
    fetcher = Fetcher()
    reports, rows = [], []
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    for domain in DOMAINS:
        try:
            collected, report = collect_source(fetcher, domain)
            rows += collected
            reports.append(report)
        except Exception as exc:
            reports.append(dict(domain=domain, errors=[type(exc).__name__]))
    checkpoint = None
    gkg_rows = []
    try:
        domains = ("data.gdeltproject.org",)
        listing = fetcher.fetch("https://data.gdeltproject.org/gdeltv2/lastupdate.txt", domains)
        urls = [line.split()[-1] for line in listing.decode().splitlines() if line.endswith(".gkg.csv.zip")]
        if not urls:
            raise ValueError("GKG file absent from index")
        url = urls[0]
        if not re.fullmatch(r"https?://data[.]gdeltproject[.]org/gdeltv2/\d{14}[.]gkg[.]csv[.]zip", url):
            raise ValueError("invalid GKG index")
        checkpoint = PREFIX + "checkpoints/" + hashlib.sha256(url.encode()).hexdigest() + ".json"
        if read_optional(store, checkpoint) is None:
            collected = gkg_records(fetcher.fetch(url, domains, limit=16 * 1024**2))
            rows += collected
            gkg_rows = collected
            reports.append(dict(source="gdelt_gkg", records=len(collected), status="parsed"))
        else:
            checkpoint = None
            reports.append(dict(source="gdelt_gkg", status="already_processed"))
    except Exception as exc:
        checkpoint = None
        reports.append(dict(source="gdelt_gkg", errors=[type(exc).__name__]))
    input_records = len(rows)
    rows, progress = select_balanced(rows, store=store)
    counts = persist(store, rows, now)
    for (kind, agency), prefix, offset in progress:
        added = sum(r["collected_via"] == kind and any(
            a == agency and allowed_url(r["url"], (domain,)) for domain, a in DOMAINS.items()) for r in rows)
        if added:
            create_verified(store, prefix + f"{offset + added:08d}.json", b"{}")
    # Mark the source batch only after all its selected metadata has persisted.
    if checkpoint and all(row in rows for row in gkg_rows):
        create_verified(store, checkpoint, json.dumps(dict(processed_at=now)).encode())
    result = dict(schema=1, observed_at=now, counts=counts, sources=reports,
                  requests=fetcher.calls, downloaded_bytes=fetcher.bytes,
                  discovered_records=input_records, selected_records=len(rows),
                  selected_unique_urls=len({r["url"].split("#", 1)[0] for r in rows}),
                  classification_status="pending", publishable=False)
    key = PREFIX + "runs/" + os.environ["GITHUB_RUN_ID"] + ".json"
    create_verified(store, key, json.dumps(result, sort_keys=True).encode())
    print("PUBLIC_MARKET_RESULT", json.dumps(result), flush=True)
    if not input_records and all(report.get("errors") for report in reports):
        raise RuntimeError("no usable article metadata collected")


if __name__ == "__main__":
    main()
