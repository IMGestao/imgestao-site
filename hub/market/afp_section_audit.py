"""Measure explicit article sections on the verified AFP edition, per publication."""
import gzip
import json
import os
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from hub.market.afp_title_enrichment import PageMetadata, article_nodes, enrich_host, page_key
from hub.market.afp_references_r2 import optional_read
from hub.market.semantic_market_r2 import SOURCE_SHA, read_source
from hub.market.r2_market_cutover import build_store, create_verified

DEST = "silver/market/afp/editorias-observadas-v1.json.gz"

class Metadata(PageMetadata):
    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        attr = dict(attrs)
        if tag == "meta" and (attr.get("property") or attr.get("name") or "").lower() == "article:section":
            self.meta["section"].append(attr.get("content"))


def labels(value):
    values = value if isinstance(value, list) else [value]
    return {" ".join(s.split()) for s in values if isinstance(s, str) and 0 < len(s.strip()) <= 150}


def extract(url, markup):
    parser = Metadata()
    parser.feed(markup)
    key = page_key(url)
    def identity(value):
        return page_key(urljoin(url, value)) if isinstance(value, str) and value.strip() else None
    ids = parser.canonical + parser.meta["og:url"]
    if not key or any(identity(v) != key for v in ids):
        return None, "identity_mismatch"
    typed = any(v.lower() == "article" for v in parser.meta["og:type"])
    verified = bool(ids and typed)
    sections = set()
    for script in parser.scripts:
        try:
            nodes = list(article_nodes(json.loads(script)))
        except (ValueError, TypeError, RecursionError):
            continue
        for node in nodes:
            ident = node.get("url") or node.get("mainEntityOfPage")
            if isinstance(ident, dict):
                ident = ident.get("@id") or ident.get("url")
            if (ident and identity(ident) == key) or (not ident and ids and len(nodes) == 1):
                verified = True
                sections.update(labels(node.get("articleSection")))
    og = labels(parser.meta["section"]) if ids and verified else set()
    if sections or og:
        evidence = "both" if sections and og else "jsonld" if sections else "opengraph"
        return {"jsonld":sorted(sections), "opengraph":sorted(og)}, evidence
    complete_head = "</head>" in markup.lower()
    return None, "no_field_observed" if verified and complete_head else "page_unverified_or_incomplete"


def run():
    store = build_store()
    refs, _ = read_source(store)
    old = optional_read(store, DEST)
    if old is None:
        by_host = defaultdict(list)
        for r in refs:
            by_host[urlsplit(r["url"]).hostname].append(r)
        deadline = time.monotonic() + 720
        def worker(rows):
            return enrich_host(rows, deadline, extract=extract)
        with ThreadPoolExecutor(max_workers=12) as pool:
            groups = pool.map(worker, sorted(by_host.values(), key=len, reverse=True))
            decisions = {i: {"section":v,"reason":s} for group in groups for i,v,s in group}
        if set(decisions) != {r["id"] for r in refs}:
            raise ValueError("incomplete audit")
        data = {"source": SOURCE_SHA, "decisions":decisions}
        create_verified(store, DEST, gzip.compress(json.dumps(data,sort_keys=True).encode(),mtime=0))
    data = json.loads(gzip.decompress(store.read(DEST)))
    if data["source"] != SOURCE_SHA or set(data["decisions"]) != {r["id"] for r in refs}:
        raise ValueError("edition mismatch")
    domains = defaultdict(Counter)
    split = defaultdict(Counter)
    reasons = Counter()
    totals = Counter()
    for r in refs:
        result = data["decisions"][r["id"]]
        reason = result["reason"]
        state = "declared" if result["section"] else "no_field_observed" if reason == "no_field_observed" else "unverified"
        domain = urlsplit(r["url"]).hostname.removeprefix("www.")
        for c in (totals, domains[domain], split["with_title" if r["title"] else "without_title"]):
            c[state] += 1
        reasons[reason] += 1
    report = dict(total=len(refs), totals=totals, titles=split, domains=domains, reasons=reasons)
    Path(os.environ["RUNNER_TEMP"],"afp-editoria-cobertura.json").write_text(json.dumps(report,sort_keys=True))
    print("AFP_SECTION_VERIFIED", json.dumps(report,sort_keys=True))

if __name__ == "__main__":
    run()
