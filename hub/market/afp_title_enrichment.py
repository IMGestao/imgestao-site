"""Bounded enrichment of the verified AFP display edition; only public page metadata.
Never transfers article bodies, credentials, or raw source records to artifacts/logs.
"""
import concurrent.futures
import hashlib
import http.client
import ipaddress
import json
import os
import socket
import ssl
import sys
import time
from collections import Counter, defaultdict
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from hub.market.afp_references_r2 import DISPLAY, check_url, optional_read
from hub.market.r2_market_cutover import build_store, create_verified, sha

BASE_SHA = "88bc1cdd307050aa8dde915ffd994e806d5be3f420b048bc9b052f494d17636b"
OUT = "gold/market/afp/display-references-v3.json"
REPORT = "logs/market/afp-title-enrichment-v1.json"
UA = "IMObservatorioMetadata/1.0"
MAX_BYTES = 512 * 1024
MAX_MISSING = 454
MAX_SECONDS = 240

class PageMetadata(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta, self.scripts, self.canonical = defaultdict(list), [], []
        self.in_ld = False
        self.parts = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta":
            k = (a.get("property") or a.get("name") or "").lower()
            if k in ("og:title", "og:type", "og:url") and a.get("content"):
                self.meta[k].append(a["content"])
        if tag == "link" and "canonical" in (a.get("rel") or "").lower().split() and a.get("href"):
            self.canonical.append(a["href"])
        if tag == "script" and (a.get("type") or "").lower().split(";")[0].strip() == "application/ld+json":
            self.in_ld, self.parts = True, []
    def handle_data(self, data):
        if self.in_ld:
            self.parts.append(data)
    def handle_endtag(self, tag):
        if tag == "script" and self.in_ld:
            self.scripts.append("".join(self.parts))
            self.in_ld = False
            self.parts = []

def page_key(value):
    try:
        p = urlsplit(value)
        if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password or p.port not in (None,80,443):
            return None
        return (p.hostname.lower().removeprefix("www."), p.path.rstrip("/") or "/", p.query)
    except (ValueError, TypeError):
        return None

def headline(value):
    if not isinstance(value, str):
        return None
    value = " ".join(value.split())
    if not 4 <= len(value) <= 1200 or any(ord(c) < 32 or ord(c) == 127 for c in value):
        return None
    if value.casefold() in {"access denied", "just a moment...", "page not found", "forbidden", "not found", "attention required!"}:
        return None
    return value

def article_nodes(obj):
    if isinstance(obj, list):
        for o in obj:
            yield from article_nodes(o)
    elif isinstance(obj, dict):
        kinds = obj.get("@type", [])
        if isinstance(kinds, str):
            kinds = [kinds]
        if isinstance(kinds, list) and any(isinstance(k,str) and k.rsplit("/",1)[-1] in ("NewsArticle","Article","ReportageNewsArticle","AnalysisNewsArticle","OpinionNewsArticle") for k in kinds):
            yield obj
        if "@graph" in obj:
            yield from article_nodes(obj["@graph"])

def extract_title(url, markup):
    parser = PageMetadata()
    try:
        parser.feed(markup)
        key = page_key(url)
        identities = parser.canonical + parser.meta["og:url"]
        # Prevent mistaking redirects, home pages and unrelated articles for this URL.
        if not key or any(page_key(v) != key for v in identities):
            return None, "page_identity_mismatch"
        candidates = set()
        for script in parser.scripts:
            try:
                items = list(article_nodes(json.loads(script)))
            except (ValueError, TypeError, RecursionError):
                continue
            for node in items:
                ident = node.get("url") or node.get("mainEntityOfPage")
                if isinstance(ident, dict):
                    ident = ident.get("@id") or ident.get("url")
                if ident and page_key(ident) != key:
                    continue
                if not ident and not identities:
                    continue
                if v := headline(node.get("headline")):
                    candidates.add(v)
        if len(candidates) == 1:
            return next(iter(candidates)), "jsonld_headline"
        if len(candidates) > 1:
            return None, "ambiguous_headline"
        if identities and any(v.lower() == "article" for v in parser.meta["og:type"]):
            candidates = {v for raw in parser.meta["og:title"] if (v := headline(raw))}
            if len(candidates) == 1:
                return next(iter(candidates)), "og_article_title"
        return None, "no_verified_headline"
    except (ValueError, TypeError, RecursionError):
        return None, "invalid_markup"

class PinnedHTTPS(http.client.HTTPSConnection):
    def connect(self):
        addresses = socket.getaddrinfo(self.host, 443, type=socket.SOCK_STREAM)
        if not addresses or not all(ipaddress.ip_address(a[4][0]).is_global for a in addresses):
            raise OSError("nonpublic address")
        # Connect directly to the verified public address; TLS still verifies the original hostname.
        sock = socket.create_connection((addresses[0][4][0], 443), timeout=self.timeout)
        try:
            self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
        except Exception:
            sock.close()
            raise

def fetch(url, robots=False):
    try:
        p = urlsplit(url)
        if p.scheme != "https" or p.port not in (None,443) or check_url(url,p.hostname):
            return None, "unsafe_or_non_https"
        conn = PinnedHTTPS(p.hostname, timeout=5, context=ssl.create_default_context())
        try:
            conn.request("GET", (p.path or "/") + ("?"+p.query if p.query else ""), headers={
                "User-Agent": UA, "Accept": "text/plain" if robots else "text/html",
                "Accept-Encoding": "identity", "Connection": "close"})
            response = conn.getresponse()
            if robots and response.status == 404:
                return "", "robots_absent"
            if response.status != 200:
                return None, "http_" + str(response.status)
            if response.getheader("Content-Encoding","identity").lower() != "identity":
                return None, "encoded_response"
            if not robots and "text/html" not in response.getheader("Content-Type","").lower():
                return None, "not_html"
            data = response.read(MAX_BYTES + 1)
            if robots and len(data) > MAX_BYTES:
                return None, "robots_oversize"
            return data[:MAX_BYTES].decode("utf-8", errors="replace"), "ok"
        finally:
            conn.close()
    except (OSError, ValueError, http.client.HTTPException, UnicodeError):
        return None, "inaccessible"

def enrich_host(items, deadline, *, extract=extract_title):
    from protego import Protego
    host = urlsplit(items[0]["url"]).hostname
    robots, status = fetch("https://" + host + "/robots.txt", robots=True)
    if robots is None:
        return [(r["id"], None, "robots_unavailable") for r in items]
    policy = Protego.parse(robots)
    delay = max(1.0, float(policy.crawl_delay(UA) or 0))
    if delay > 10:
        return [(r["id"], None, "crawl_delay_exceeds_budget") for r in items]
    results = []
    for r in items:
        if time.monotonic() + delay >= deadline:
            results.append((r["id"], None, "time_budget"))
            continue
        if not policy.can_fetch(r["url"], UA):
            results.append((r["id"], None, "robots_denied"))
            continue
        time.sleep(delay)
        original = urlsplit(r["url"])
        # Upgrade only the transport for the same hostname, path and query; keep original display URL.
        target = urlunsplit(("https", original.hostname, original.path, original.query, "")) if original.scheme == "http" and original.port in (None,80) else r["url"]
        if not policy.can_fetch(target, UA):
            results.append((r["id"], None, "robots_denied"))
            continue
        markup, status = fetch(target)
        title, evidence = extract(r["url"], markup) if markup is not None else (None,status)
        results.append((r["id"], title, evidence))
    return results

def enrich(payload, *, worker=enrich_host, seconds=MAX_SECONDS, http_only=False, expected_missing=MAX_MISSING):
    if payload.get("status") != "ready" or payload.get("complete") is not True or len(payload["references"]) != 499:
        raise ValueError("unexpected base edition")
    groups = defaultdict(list)
    for r in payload["references"]:
        if r.get("title") is None and (not http_only or urlsplit(r["url"]).scheme == "http"):
            groups[urlsplit(r["url"]).hostname].append(r)
    if sum(map(len,groups.values())) != expected_missing:
        raise ValueError("base title count mismatch")
    statuses = Counter()
    titles = {}
    deadline = time.monotonic() + seconds
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        for result in pool.map(lambda items: worker(items, deadline), sorted(groups.values(), key=len, reverse=True)):
            for ident, title, evidence in result:
                if ident in titles:
                    raise ValueError("duplicate enrichment")
                titles[ident] = title
                statuses[evidence] += 1
    if len(titles) != expected_missing:
        raise ValueError("incomplete attempt accounting")
    refs = [dict(r, title=titles[r["id"]]) if r["id"] in titles else r for r in payload["references"]]
    result = dict(payload, references=refs)
    report = {"references":len(refs),"original_titles":sum(r["title"] is not None for r in payload["references"]),
              "new_titles":sum(t is not None for t in titles.values()),
              "missing_titles":sum(r["title"] is None for r in refs),
              "statuses":dict(statuses),"attempted":len(titles),"bigquery_queries":0,"article_bodies_persisted":0}
    return result, report

def main():
    try:
        store = build_store()
        upgrade = sys.argv[1:] == ['--upgrade-http']
        if sys.argv[1:] and not upgrade:
            raise ValueError('invalid mode')
        source = OUT if upgrade else DISPLAY
        base_sha = '2c740a004f3f824691835eb96a3cb4ade51233904ff3bc767211a2e0fd65eb09' if upgrade else BASE_SHA
        output = 'gold/market/afp/display-references-v4.json' if upgrade else OUT
        report_key = 'logs/market/afp-title-http-upgrade-v1.json' if upgrade else REPORT
        base = store.read(source)
        if sha(base) != base_sha:
            raise ValueError("base integrity mismatch")
        existing = optional_read(store, output)
        if existing is not None:
            result = json.loads(existing)
            report = json.loads(store.read(report_key))
            if report["sha256"] != sha(existing):
                raise ValueError("previous enrichment integrity mismatch")
            data = existing
        else:
            result, report = enrich(json.loads(base), http_only=upgrade, expected_missing=111 if upgrade else MAX_MISSING)
            data = json.dumps(result,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()
            report["sha256"] = sha(data)
            # Persist the immutable report and the exact minimal display projection, never HTML.
            create_verified(store, report_key, json.dumps(report,sort_keys=True,separators=(",",":")).encode())
            create_verified(store, output, data)
        print("AFP_TITLE_ENRICHMENT_VERIFIED",json.dumps(report,sort_keys=True),flush=True)
        print("AFP_TITLE_DISPLAY_OBJECT",len(data),sha(data),flush=True)
        Path(os.environ["RUNNER_TEMP"],"afp-display-references.json").write_bytes(data)
    except Exception as exc:
        print("AFP_TITLE_ENRICHMENT_BLOCKED",type(exc).__name__,flush=True)
        raise SystemExit(1) from None

if __name__ == "__main__":
    main()
