"""Reconcile the original AFP annual extraction entirely in private R2.

No BigQuery, network fetching of articles, or raw records in logs/artifacts.
The display edition contains only individual public-link metadata, never quarantine.
"""
import datetime as dt
import hashlib
import ipaddress
import os
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from hub.market import afp_links
from hub.market.afp_annual_pilot import SCOPES, month_keys
from hub.market.afp_display import TARGET
from hub.market.r2_market_cutover import build_store, create_verified, sha

EDITION_SHA = "ef66a1530970a327412ba48e51412e58c0ae36f40b1820bad20690320ea4956f"
QUARANTINE = "silver/market/afp/quarantine-v1/2025-12-2026-12.json"
PARTIAL = "silver/market/afp/references-partial-v1/"
GOLD = "gold/market/afp/references-v1/"
DISPLAY = "gold/market/afp/display-references-v2.json"
MONTHS = [str(m)[:7] for m in month_keys()]

def optional_read(store, key):
    try:
        return store.read(key)
    except Exception as exc:
        if getattr(exc, "response", {}).get("ResponseMetadata", {}).get("HTTPStatusCode") == 404:
            return None
        raise

def list_object(raw):
    value = json.loads(raw)
    if not isinstance(value, list) or len(value) > 499 or not all(isinstance(r, dict) for r in value):
        raise ValueError("invalid object")
    return value

def host_name(value):
    if not isinstance(value, str) or len(value) > 253:
        return None
    host = value.rstrip(".").lower()
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?", host) or "." not in host:
        return None
    if any(not label or len(label) > 63 or label.startswith("-") or label.endswith("-") for label in host.split(".")):
        return None
    try:
        ipaddress.ip_address(host)
        return None
    except ValueError:
        pass
    if host.split(".")[-1] in ("local", "localhost", "internal", "test", "invalid", "example", "onion"):
        return None
    if not re.search(r"[a-z]", host.split(".")[-1]):
        return None
    return host

def check_url(raw, observed_host):
    if not isinstance(raw, str) or not 0 < len(raw) <= 4096:
        return "invalid_url"
    if any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in raw) or chr(92) in raw:
        return "url_whitespace_or_control"
    try:
        parts = urlsplit(raw)
        if parts.scheme.lower() not in ("http", "https"):
            return "unsupported_or_missing_scheme"
        if parts.username is not None or parts.password is not None or parts.port not in (None, 80, 443):
            return "credentials_or_port"
        if "%" in parts.netloc:
            return "invalid_authority"
        host = host_name(parts.hostname)
        observed = host_name(observed_host)
        if not host or not observed:
            return "invalid_host"
        # A leading www is an unambiguous host convention; never rewrite the URL.
        if host.removeprefix("www.") != observed.removeprefix("www."):
            return "host_mismatch"
        if any(re.search(r"(password|passwd|secret|token|signature|session|api[_-]?key|authorization|access[_-]?key)", k, re.I)
               for k, _ in parse_qsl(parts.query, keep_blank_values=True)):
            return "sensitive_query_parameter"
    except (ValueError, TypeError):
        return "malformed_url"
    return None

def verified_metadata(row):
    date = row.get("date")
    if not isinstance(date, str) or str(dt.date.fromisoformat(date)) != date or date[:7] not in MONTHS:
        raise ValueError("invalid date")
    channel = row.get("channel")
    indices = row.get("topics")
    if type(channel) is not int or channel not in (0, 1) or not isinstance(indices, list) or not indices or any(
        type(i) is not int or not 0 <= i < 19 for i in indices
    ) or len(set(indices)) != len(indices):
        raise ValueError("invalid dimensions")
    url, host = row.get("url"), row.get("host")
    problem = check_url(url, host)
    if problem:
        return None, problem
    # Quarantine intentionally lacks titles. A link-only record does not invent one.
    title = row.get("title")
    if not isinstance(title, str) or not title.strip() or len(title) > 1200:
        title = None
    ident = hashlib.sha256((host + "|" + url).encode()).hexdigest()[:24]
    return {"id": ident, "url": url, "month": date[:7], "date": date, "channel": channel,
            "title": title, "topics": ["TOP-%03d" % (i + 1) for i in sorted(indices)]}, None

def recover(store, matrix):
    data = store.read(TARGET)
    if sha(data) != EDITION_SHA or json.loads(data) != matrix:
        raise ValueError("edition mismatch")
    expected = matrix["rows"]
    accepted, quarantine = [], []
    sources = []
    for month in MONTHS:
        # Prefer an original complete Gold object, otherwise use the persisted partial.
        raw = optional_read(store, GOLD + month + ".json")
        kind = "gold" if raw is not None else "partial"
        if raw is None:
            raw = optional_read(store, PARTIAL + month + ".json")
        if raw is None:
            raise ValueError("missing monthly source")
        items = list_object(raw)
        if any(row.get("date", "")[:7] != month for row in items):
            raise ValueError("month mismatch")
        accepted.extend(items)
        sources.append({"month": month, "kind": kind, "count": len(items), "sha256": sha(raw)})
    raw = optional_read(store, QUARANTINE)
    if raw is not None:
        quarantine = list_object(raw)
    # The original extraction must still reconcile exactly, including the rejected URLs.
    afp_links.reconcile_with_quarantine(accepted, quarantine, expected)
    original_reasons = Counter()
    restored = []
    for row in quarantine:
        url = row.get("url")
        if not isinstance(url, str) or row.get("id") != hashlib.sha256(url.encode()).hexdigest():
            raise ValueError("quarantine integrity")
        original_reasons[row.get("reason") if row.get("reason") in ("url", "headline", "metadata") else "other"] += 1
        restored.append(dict(row, channel=SCOPES.index(row["scope"]), title=None))
    display, rejected, recovered, recovered_quarantine = [], Counter(), 0, 0
    seen_urls = set()
    for row in accepted + restored:
        item, problem = verified_metadata(row)
        if problem:
            rejected[problem] += 1
            continue
        # Keep legitimate separate publishers; do not duplicate an identical link
        # on the same observed date/channel if upstream host aliases were split.
        marker = (item["url"], item["month"], item["channel"])
        if marker in seen_urls:
            rejected["duplicate_display_url"] += 1
            continue
        seen_urls.add(marker)
        display.append(item)
        if row in restored:
            recovered_quarantine += 1
        else:
            recovered += 1
    display.sort(key=lambda x: (x["date"], x["id"]), reverse=True)
    total = sum(r[3] for r in expected)
    report = {"expected": total, "original_valid": len(accepted), "original_quarantine": len(quarantine),
              "original_rejection_reasons": dict(original_reasons), "recovered_original": recovered,
              "recovered_quarantine": recovered_quarantine, "display_links": len(display),
              "without_title": sum(r["title"] is None for r in display), "remaining": total-len(display),
              "remaining_reasons": dict(rejected), "source_months": len(sources),
              "source_reconciled": True, "complete": len(display) == total,
              "bigquery_queries": 0, "semantic_validation": False, "article_reachability_verified": False}
    payload = {"version": 1, "status": "ready" if report["complete"] else "partial",
               "complete": report["complete"], "references": display}
    return payload, report

def main():
    try:
        matrix = json.loads(Path("src/features/observatorio/afp-display.json").read_text(encoding="utf-8"))
        store = build_store()
        payload, report = recover(store, matrix)
        if not payload["references"]:
            raise ValueError("no safe display links")
        content = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()
        # Private, immutable object; original quarantine and aggregate remain unchanged.
        create_verified(store, DISPLAY, content)
        print("AFP_DISPLAY_REFERENCES_VERIFIED", json.dumps(report, sort_keys=True), flush=True)
        print("AFP_DISPLAY_OBJECT", len(content), sha(content), flush=True)
        # Only the deliberately projected public-link metadata intended for the UI.
        Path(os.environ["RUNNER_TEMP"],"afp-display-references.json").write_bytes(store.read(DISPLAY))
    except Exception as exc:
        # Neither private URLs nor provider error text may appear in public logs.
        print("AFP_DISPLAY_RECOVERY_BLOCKED", type(exc).__name__, flush=True)
        if isinstance(exc, ModuleNotFoundError) and exc.name in {"boto3","botocore","s3transfer","jmespath","urllib3","dateutil"}:
            print("AFP_MISSING_DEPENDENCY", exc.name, flush=True)
        if isinstance(exc, ValueError) and str(exc) in {"edition mismatch","missing monthly source","month mismatch","invalid object","quarantine integrity","invalid date","invalid dimensions","no safe display links","total","duplicates","monthly","axes","quarantine_scope"}:
            print("AFP_RECOVERY_REASON",str(exc),flush=True)
        raise SystemExit(1) from None

if __name__ == "__main__":
    main()
