"""Selective journalistic entity roles from JSON-LD and HTML meta tags.

Evidence is kept per claim. Byline, publisher and copyright are never conflated.
"""
import json
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

MAX_HTML_BYTES = 512 * 1024
MAX_JSONLD_CHARS = 128 * 1024
ROLE_KEYS = {
    "author": "author", "contributor": "contributor", "editor": "editor",
    "publisher": "publisher", "sourceOrganization": "source_organization",
    "copyrightHolder": "copyright_holder", "license": "license",
    "isBasedOn": "based_on",
}
META_KEYS = {
    "article:publisher": "publisher", "og:site_name": "site_name",
    "dc.publisher": "publisher", "dc.creator": "author",
    "dc.rights": "rights_notice", "copyright": "rights_notice",
    "citation_publisher": "publisher", "parsely-author": "author",
    "article:author": "author", "author": "author",
}

class MetadataParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.scripts, self.meta = [], []
        self._jsonld = False
        self._chunks = []
        self._size = 0
    def handle_starttag(self, tag, attrs):
        a = {str(k).lower(): v for k, v in attrs if k and v is not None}
        if tag == "meta":
            key = (a.get("property") or a.get("name") or a.get("http-equiv") or "").strip().lower()
            value = a.get("content", "").strip()
            if key in META_KEYS and value:
                self.meta.append((key, value[:2048]))
        if tag == "script" and a.get("type", "").lower().split(";")[0].strip() == "application/ld+json":
            self._jsonld, self._chunks, self._size = True, [], 0
    def handle_data(self, data):
        if self._jsonld and self._size < MAX_JSONLD_CHARS:
            piece = data[:MAX_JSONLD_CHARS-self._size]
            self._chunks.append(piece)
            self._size += len(piece)
    def handle_endtag(self, tag):
        if tag == "script" and self._jsonld:
            self.scripts.append("".join(self._chunks))
            self._jsonld, self._chunks = False, []

def values(value):
    if isinstance(value, str):
        return [value.strip()] if value.strip() else []
    if isinstance(value, list):
        return [name for item in value for name in values(item)]
    if isinstance(value, dict):
        return values(value.get("name") or value.get("legalName") or value.get("@id") or value.get("url") or "")
    return []

def walk(value, prefix=""):
    if isinstance(value, dict):
        for key, item in value.items():
            if key in ROLE_KEYS:
                for name in values(item):
                    yield {"role": ROLE_KEYS[key], "value": name[:2048], "evidence": "jsonld."+key}
            if isinstance(item, (dict, list)):
                yield from walk(item, prefix)
    elif isinstance(value, list):
        for item in value:
            yield from walk(item, prefix)

def extract_roles(markup):
    parser = MetadataParser()
    parser.feed(markup[:MAX_HTML_BYTES])
    claims = []
    for script in parser.scripts:
        try:
            payload = json.loads(script)
        except (ValueError, TypeError):
            continue
        claims.extend(walk(payload))
    for key, value in parser.meta:
        claims.append({"role": META_KEYS[key], "value": value, "evidence": "meta."+key})
    return list({(c["role"], c["value"], c["evidence"]): c for c in claims}.values())

def extract_jsonld(markup):
    return list(dict.fromkeys(c["value"] for c in extract_roles(markup)
                              if c["role"] == "copyright_holder" and c["evidence"].startswith("jsonld.")))

def normalize_holder(name):
    cleaned = re.sub(r"\s+", " ", name).strip().casefold()
    cleaned = re.sub(r"[^a-z0-9 ]", "", cleaned)
    return {"reuters": "Reuters", "thomson reuters": "Thomson Reuters"}.get(cleaned)

def enrich(url, markup, *, trafilatura_module=None):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.port not in (None, 443):
        raise ValueError("unsupported URL")
    claims = extract_roles(markup)
    holders = list(dict.fromkeys(c["value"] for c in claims if c["role"] == "copyright_holder"))
    extracted = {}
    if trafilatura_module is not None:
        metadata = trafilatura_module.extract_metadata(markup)
        if metadata:
            extracted = {k: getattr(metadata, k, None) for k in ("title", "author", "date", "sitename")}
    return {
        "url": url, "domain": parsed.hostname.lower(),
        "role_claims": claims,
        "copyright_holder_values": holders,
        "copyright_holder_normalized": list(dict.fromkeys(
            normalized for holder in holders if (normalized := normalize_holder(holder)))),
        "copyright_holder_status": "found" if holders else "absent",
        "metadata": extracted,
    }
