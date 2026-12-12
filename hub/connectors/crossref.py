"""Adaptador de páginas Crossref e comando de coleta restrita (biblioteca padrão)."""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

CATALOG = Path(__file__).with_name("crossref-sources.json")
TRANSIENT = {408, 429, 500, 502, 503, 504}


class CollectionError(Exception):
    """Motivo seguro para relatório operacional."""


class BudgetReached(CollectionError):
    pass


def build_query(source, start, end, mode, rows):
    if date.fromisoformat(start) > date.fromisoformat(end) or not 1 <= rows <= 1000:
        raise ValueError("Janela ou tamanho de página inválido")
    if not source["issns"] or not all(re.fullmatch(r"\d{4}-\d{3}[\dX]", i) for i in source["issns"]):
        raise ValueError("ISSNs inválidos")
    field = {"historical": "pub-date", "incremental": "index-date"}[mode]
    filters = ["type:journal-article", f"from-{field}:{start}", f"until-{field}:{end}"]
    filters.extend("issn:" + i for i in source["issns"])
    return {"filter": ",".join(filters), "rows": rows}


def retry_delay(header, attempt):
    if header:
        try:
            return max(0, int(header))
        except ValueError:
            try:
                return max(0, (parsedate_to_datetime(header) - datetime.now(timezone.utc)).total_seconds())
            except (TypeError, ValueError, OverflowError):
                pass
    return 2 ** attempt


class CrossrefClient:
    def __init__(self, budget, opener=urlopen, sleep=time.sleep):
        self.remaining = budget
        self.calls = 0
        self.opener = opener
        self.sleep = sleep

    def page(self, query, cursor):
        params = dict(query, cursor=cursor)
        if os.environ.get("CROSSREF_MAILTO"):
            params["mailto"] = os.environ["CROSSREF_MAILTO"]
        req = Request("https://api.crossref.org/works?" + urlencode(params),
                      headers={"User-Agent": "IMKnowledgeHub/1.0", "Accept": "application/json"})
        for attempt in range(1, 5):
            if self.remaining <= 0:
                raise BudgetReached("Orçamento de chamadas atingido")
            self.remaining -= 1
            self.calls += 1
            self.sleep(1.1)
            try:
                with self.opener(req, timeout=30) as response:
                    payload = json.load(response)
                if not isinstance(payload, dict) or payload.get("status") != "ok":
                    raise CollectionError("Envelope Crossref inválido")
                return payload.get("message")
            except HTTPError as exc:
                if exc.code not in TRANSIENT or attempt == 4:
                    raise CollectionError(f"HTTP {exc.code}") from None
                delay = retry_delay(exc.headers.get("Retry-After"), attempt)
            except (URLError, TimeoutError, ConnectionError):
                if attempt == 4:
                    raise CollectionError("Falha de transporte") from None
                delay = retry_delay(None, attempt)
            if delay > 120:
                raise CollectionError("Retry-After acima da janela de execução")
            if self.remaining:
                self.sleep(delay)


def run(db, query, client, source_id):
    # Uma base privada por consulta. BEGIN IMMEDIATE serializa escritores na mesma janela.
    db.executescript("""
        CREATE TABLE IF NOT EXISTS progress (
            id INTEGER PRIMARY KEY CHECK(id=1), signature TEXT NOT NULL, cursor TEXT,
            pages INTEGER NOT NULL, expected INTEGER, finished INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS records (
            doi TEXT PRIMARY KEY NOT NULL, page INTEGER NOT NULL, collected_at TEXT NOT NULL,
            payload TEXT NOT NULL, sha256 TEXT NOT NULL);
    """)
    signature = json.dumps(["crossref-v1", source_id, query], sort_keys=True)
    while True:
        db.execute("BEGIN IMMEDIATE")
        try:
            db.execute("INSERT OR IGNORE INTO progress VALUES(1,?,'*',0,NULL,0)", (signature,))
            saved, cursor, pages, expected, done = db.execute(
                "SELECT signature,cursor,pages,expected,finished FROM progress").fetchone()
            if signature != saved:
                raise CollectionError("Checkpoint pertence a outra consulta")
            if done:
                db.commit()
                return pages
            page = client.page(query, cursor)
            if not isinstance(page, dict) or not isinstance(page.get("items"), list):
                raise CollectionError("Página sem lista de itens")
            items, total = page["items"], page.get("total-results")
            if type(total) is not int or total < 0 or len(items) > query["rows"]:
                raise CollectionError("Contagem inválida")
            if expected is not None and total != expected:
                raise CollectionError("Total da API mudou durante a coleta")
            stamp = datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
            for item in items:
                doi = item.get("DOI") if isinstance(item, dict) else None
                if not isinstance(doi, str) or not re.fullmatch(r"10\.\d+/\S+", doi.strip(), re.I):
                    raise CollectionError("Item sem DOI válido")
                # Preserva metadados privados para a transformação posterior.
                raw = json.dumps(item, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                try:
                    db.execute("INSERT INTO records VALUES(?,?,?,?,?)",
                               (doi.strip().lower(), pages + 1, stamp, raw, hashlib.sha256(raw.encode()).hexdigest()))
                except sqlite3.IntegrityError:
                    raise CollectionError("DOI repetido na consulta") from None
            done = len(items) < query["rows"]
            next_cursor = page.get("next-cursor")
            if not done and (not isinstance(next_cursor, str) or not next_cursor):
                raise CollectionError("Cursor de continuação ausente")
            count = db.execute("SELECT count(*) FROM records").fetchone()[0]
            if count > total or (done and count != total):
                raise CollectionError("Quantidade de DOI diverge do total da API")
            db.execute("UPDATE progress SET cursor=?,pages=?,expected=?,finished=? WHERE id=1",
                       (None if done else next_cursor, pages + 1, total, done))
            db.commit()
        except BaseException:
            db.rollback()
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=CATALOG)
    for name in ("source", "start", "end", "database"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--mode", choices=["historical", "incremental"], default="historical")
    parser.add_argument("--rows", type=int, default=200)
    parser.add_argument("--max-calls", type=int, default=10)
    args = parser.parse_args()
    sources = [s for s in json.loads(args.catalog.read_text()) if s["id"] == args.source]
    if len(sources) != 1 or sources[0].get("enabled") is not True or args.max_calls < 1:
        parser.error("Fonte ausente, duplicada, desabilitada ou orçamento inválido")
    query = build_query(sources[0], args.start, args.end, args.mode, args.rows)
    os.umask(0o077)
    db = sqlite3.connect(args.database)
    client = CrossrefClient(args.max_calls)
    report = {"source": args.source, "mode": args.mode, "start": args.start, "end": args.end}
    try:
        report["pages"] = run(db, query, client, args.source)
        report["status"] = "complete"
        return 0
    except (CollectionError, ValueError, sqlite3.Error) as exc:
        report.update(status="partial" if isinstance(exc, BudgetReached) else "failed",
                      reason=str(exc) if isinstance(exc, CollectionError) else type(exc).__name__)
        return 2
    finally:
        report["calls"] = client.calls
        print(json.dumps(report, ensure_ascii=False))
        db.close()


if __name__ == "__main__":
    sys.exit(main())
