"""Coleta restrita de snapshots do Google News RSS para o Knowledge Hub."""
import argparse
import hashlib
import json
import os
import sqlite3
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

from crossref import CollectionError, TRANSIENT, retry_delay

CATALOG = Path(__file__).with_name("google-news-sources.json")
EDITIONS = {"pt": ("pt-BR", "BR", "BR:pt-419"), "en": ("en-US", "US", "US:en")}
MAX_BYTES = 4 * 1024 * 1024


def feed_url(source):
    language, country, edition = EDITIONS[source["edition"]]
    params = {"q": source["query"], "hl": language, "gl": country, "ceid": edition}
    return "https://news.google.com/rss/search?" + urlencode(params, quote_via=quote, safe=":")


def fetch(url, budget, report):
    req = Request(url, headers={"User-Agent": "IMKnowledgeHub/1.0", "Accept": "application/rss+xml"})
    for attempt in range(1, budget + 1):
        report["calls"] += 1
        try:
            with urlopen(req, timeout=20) as response:
                return response.read(MAX_BYTES + 1)
        except HTTPError as exc:
            if exc.code not in TRANSIENT or attempt == budget:
                raise CollectionError(f"HTTP {exc.code}") from None
            delay = retry_delay(exc.headers.get("Retry-After"), attempt)
        except (URLError, TimeoutError, ConnectionError):
            if attempt == budget:
                raise CollectionError("Falha de transporte") from None
            delay = retry_delay(None, attempt)
        if delay > 120:
            raise CollectionError("Reagendar conforme Retry-After")
        time.sleep(delay)


def parse_feed(raw):
    if len(raw) > MAX_BYTES:
        raise CollectionError("Resposta acima do limite")
    # Google News publica UTF-8. Decodificar antes da checagem de DTD.
    xml = raw.decode("utf-8-sig")
    if "\x00" in xml or "<!DOCTYPE" in xml.upper():
        raise CollectionError("XML não permitido")
    root = ET.fromstring(xml)
    channel = root.find("channel")
    if root.tag != "rss" or channel is None:
        raise CollectionError("Resposta sem canal RSS")
    records = {}
    discarded = 0
    for item in channel.findall("item"):
        link = (item.findtext("link") or "").strip()
        source = (item.findtext("source") or "").strip()
        title = (item.findtext("title") or "").strip()
        if source:
            title = title.removesuffix(" - " + source).strip()
        parts = urlsplit(link)
        if not title or not parts.hostname or parts.scheme not in {"http", "https"}:
            discarded += 1
            continue
        # O token no caminho também identifica o artigo quando o GUID está ausente.
        key = (item.findtext("guid") or "").strip()
        if not key and parts.hostname == "news.google.com" and parts.path.startswith("/rss/articles/"):
            key = parts.path.rsplit("/", 1)[-1]
        identifier = "gnews:" + hashlib.sha256((key or link).encode()).hexdigest()
        published = None
        try:
            stamp = parsedate_to_datetime(item.findtext("pubDate") or "")
            if stamp.tzinfo is not None:
                published = stamp.astimezone(timezone.utc).isoformat(timespec="seconds")
        except (TypeError, ValueError, OverflowError):
            pass
        records.setdefault(identifier, (identifier, published, title, source, link))
    return list(records.values()), discarded


def collect(db, url, raw):
    records, discarded = parse_feed(raw)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS rss_runs (
            id INTEGER PRIMARY KEY, url TEXT NOT NULL, collected_at TEXT NOT NULL, sha256 TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS rss_snapshots (
            run_id INTEGER PRIMARY KEY REFERENCES rss_runs, payload BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS rss_records (
            id TEXT PRIMARY KEY, published TEXT, title TEXT NOT NULL, source TEXT, link TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS rss_seen (
            run_id INTEGER REFERENCES rss_runs, id TEXT REFERENCES rss_records, is_new INTEGER NOT NULL,
            PRIMARY KEY(run_id,id));
        CREATE VIEW IF NOT EXISTS rss_latest AS SELECT * FROM rss_records
            ORDER BY published IS NULL, published DESC, id;
    """)
    stamp = datetime.now(timezone.utc).isoformat()
    with db:
        run = db.execute("INSERT INTO rss_runs(url,collected_at,sha256) VALUES(?,?,?)",
                         (url, stamp, hashlib.sha256(raw).hexdigest())).lastrowid
        db.execute("INSERT INTO rss_snapshots VALUES(?,?)", (run, raw))
        new = 0
        for row in records:
            added = db.execute("INSERT OR IGNORE INTO rss_records VALUES(?,?,?,?,?)", row).rowcount
            if not added:
                db.execute("UPDATE rss_records SET published=coalesce(?,published), title=?, source=?, link=? WHERE id=?",
                           (*row[1:], row[0]))
            db.execute("INSERT INTO rss_seen VALUES(?,?,?)", (run, row[0], added))
            new += added
    return {"run": run, "unique": len(records), "new": new, "repeated": len(records)-new,
            "discarded": discarded, "undated": sum(row[1] is None for row in records)}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--source", required=True)
    cli.add_argument("--catalog", type=Path, default=CATALOG)
    cli.add_argument("--database", required=True)
    cli.add_argument("--max-calls", type=int, choices=range(1, 5), default=2)
    args = cli.parse_args()
    os.umask(0o077)
    report = {"source": args.source, "calls": 0, "mode": "snapshot", "status": "failed"}
    try:
        sources = [s for s in json.loads(args.catalog.read_text()) if s["id"] == args.source]
        if len(sources) != 1 or sources[0]["enabled"] is not True:
            raise CollectionError("Fonte ausente, duplicada ou desabilitada")
        url = feed_url(sources[0])
        raw = fetch(url, args.max_calls, report)
        db = sqlite3.connect(args.database)
        try:
            db.execute("PRAGMA foreign_keys=ON")
            report.update(collect(db, url, raw), status="complete")
        finally:
            db.close()
    except (CollectionError, ValueError, KeyError, ET.ParseError, sqlite3.Error, OSError) as exc:
        report["reason"] = str(exc) if isinstance(exc, CollectionError) else type(exc).__name__
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report["status"] == "complete" else 2


if __name__ == "__main__":
    raise SystemExit(main())
