"""Selective HTML metadata enrichment for previously discovered journalistic URLs.

Does not crawl links, retain article HTML or infer copyright ownership from authors.
"""
import html
import json
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

MAX_HTML_BYTES = 512 * 1024
MAX_JSONLD_CHARS = 128 * 1024
ALLOWED_SCHEMES = ("https",)

class MetadataParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.scripts = []
        self._jsonld = False
        self._chunks = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script" and a.get("type", "").lower().split(";")[0].strip() == "application/ld+json":
            self._jsonld = True
            self._chunks = []
    def handle_data(self, data):
        if self._jsonld and sum(map(len, self._chunks)) < MAX_JSONLD_CHARS:
            self._chunks.append(data)
    def handle_endtag(self, tag):
        if tag == "script" and self._jsonld:
            self.scripts.append("".join(self._chunks)[:MAX_JSONLD_CHARS])
            self._jsonld = False
            self._chunks = []

def holder_name(value):
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        return str(value.get("name") or value.get("legalName") or "").strip()
    if isinstance(value, list):
        return next((name for item in value if (name := holder_name(item))), "")
    return ""

def walk(value):
    if isinstance(value, dict):
        if "copyrightHolder" in value:
            yield holder_name(value["copyrightHolder"])
        for item in value.values():
            yield from walk(item)
    elif isinstance(value, list):
        for item in value:
            yield from walk(item)

def extract_jsonld(markup):
    parser = MetadataParser()
    parser.feed(markup[:MAX_HTML_BYTES])
    holders = []
    for script in parser.scripts:
        try:
            payload = json.loads(script)
        except (ValueError, TypeError):
            continue
        holders.extend(h for h in walk(payload) if h)
    return list(dict.fromkeys(holders))

def normalize_holder(name):
    cleaned = re.sub(r"\\s+", " ", name).strip().casefold()
    cleaned = re.sub(r"[^a-z0-9 ]", "", cleaned)
    return "Reuters" if cleaned == "reuters" else "Thomson Reuters" if cleaned == "thomson reuters" else None

def enrich(url, markup, *, trafilatura_module=None):
    parsed = urlsplit(url)
    if parsed.scheme not in ALLOWED_SCHEMES or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("unsupported URL")
    holders = extract_jsonld(markup)
    extracted = {}
    if trafilatura_module is not None:
        # Metadata only; never persist the extracted article text.
        metadata = trafilatura_module.extract_metadata(markup)
        if metadata:
            extracted = {k: getattr(metadata, k, None) for k in ("title", "author", "date", "sitename")}
    return {
        "url": url,
        "domain": parsed.hostname.lower(),
        "copyright_holder_values": holders,
        "copyright_holder_normalized": list(dict.fromkeys(
            normalized for holder in holders if (normalized := normalize_holder(holder)))),
        "copyright_holder_status": "found" if holders else "absent",
        "metadata": extracted,
    }
