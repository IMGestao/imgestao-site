"""Shared market-news ingestion contract: preserve references before aggregation.

No BigQuery calls or external dependencies. Consumers may classify records later.
"""
import hashlib
import json
from collections import Counter
from urllib.parse import urlsplit

VERSION = 1

def normalize(record):
    """Return one durable reference or an explicit quarantine entry."""
    source = str(record.get("source_id") or "").strip()
    url = str(record.get("url") or "").strip()
    publisher = str(record.get("publisher") or record.get("host") or "").strip().lower().rstrip(".")
    title = " ".join(str(record.get("title") or "").split())
    observed = str(record.get("observed_at") or record.get("date") or "")
    if not source or not publisher or not observed:
        reason = "missing_identity"
    else:
        try:
            parsed = urlsplit(url)
            if (parsed.scheme not in ("http", "https") or not parsed.hostname
                or parsed.username is not None or parsed.password is not None
                or parsed.port not in (None, 80, 443) or len(url) > 4096
                or any(ord(c) < 32 or ord(c) == 127 for c in url) or "\\" in url):
                reason = "invalid_url"
            else:
                reason = None
        except ValueError:
            reason = "invalid_url"
    identity = hashlib.sha256(json.dumps([source, publisher, url],ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
    result = {
        "schema_version": VERSION, "record_id": identity, "source_id": source,
        "publisher": publisher, "url": url, "title": title,
        "author": str(record.get("author") or ""), "published_at": record.get("published_at"),
        "observed_at": observed, "language": record.get("language"),
        "general_topics": list(record.get("general_topics") or []),
        "strategic_topics": list(record.get("strategic_topics") or []),
        "classification_version": record.get("classification_version"),
        "validation_status": "quarantine" if reason else "verified",
    }
    if reason:
        result["quarantine_reason"] = reason
    return result

def process(records):
    """Deduplicate technical repeats, retain different publishers and quarantine."""
    seen, valid, quarantine = set(), [], []
    counts = Counter()
    for raw in records:
        record = normalize(raw)
        counts["input"] += 1
        if record["record_id"] in seen:
            counts["technical_duplicates"] += 1
            continue
        seen.add(record["record_id"])
        (valid if record["validation_status"] == "verified" else quarantine).append(record)
    counts["verified"] = len(valid)
    counts["quarantined"] = len(quarantine)
    assert counts["input"] == counts["verified"] + counts["quarantined"] + counts["technical_duplicates"]
    return valid, quarantine, dict(counts)
