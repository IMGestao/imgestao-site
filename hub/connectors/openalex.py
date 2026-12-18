"""Coleta de trabalhos OpenAlex por instituição, janela e orçamento limitados."""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from crossref import CollectionError, TRANSIENT, retry_delay

CATALOG = Path(__file__).resolve().parents[1] / "catalog" / "institutions.json"
ID = re.compile(r"^I\d+$")
WORK = re.compile(r"^W\d+$")
DOI = re.compile(r"^10\.\d+/\S+$", re.I)
FIELDS = "id,doi,title,publication_date,type,authorships,primary_location,open_access,biblio,cited_by_count,language,keywords,topics,ids"


class BudgetReached(CollectionError):
    pass


class CursorKeyRequired(CollectionError):
    pass


class UnidentifiableWork(CollectionError):
    """Registro preservado em quarentena quando ID ou título não é utilizável."""
    pass


# ISO 3166-1 alpha-2 codes; country is catalog metadata, not a query filter.
COUNTRY_CODES = frozenset((
    "AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI "
    "BJ BL BM BN BO BQ BR BS BT BV BW BY BZ CA CC CD CF CG CH CI CK CL CM CN "
    "CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK "
    "FM FO FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM "
    "HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO JP KE KG KH KI KM KN "
    "KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK "
    "ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP "
    "NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW "
    "SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF "
    "TG TH TJ TK TL TM TN TO TR TT TV TW TZ UA UG UM US UY UZ VA VC VE VG VI "
    "VN VU WF WS YE YT ZA ZM ZW"
).split())


def validate_institution(institution):
    openalex_id = institution.get("openalex_id")
    if not isinstance(openalex_id, str) or not ID.fullmatch(openalex_id):
        raise ValueError("ID OpenAlex da instituição ausente ou inválido")
    country = institution.get("country")
    if not isinstance(country, str) or country not in COUNTRY_CODES:
        raise ValueError("Código de país ISO 3166-1 alpha-2 ausente ou inválido")
    return openalex_id


def build_query(institution, start, end, rows):
    date.fromisoformat(start)
    date.fromisoformat(end)
    if start > end or not 1 <= rows <= 200:
        raise ValueError("Janela ou tamanho de página inválido")
    openalex_id = validate_institution(institution)
    filters = [f"authorships.institutions.lineage:{openalex_id}",
               f"from_publication_date:{start}", f"to_publication_date:{end}"]
    return {"filter": ",".join(filters), "per-page": rows, "select": FIELDS,
            "sort": "publication_date:desc"}


class OpenAlexClient:
    def __init__(self, budget, api_key=None, opener=urlopen, sleep=time.sleep):
        if type(budget) is not int or budget < 1:
            raise ValueError("Orçamento de chamadas inválido")
        self.remaining = budget
        self.calls = 0
        self.api_key = api_key
        self.opener = opener
        self.sleep = sleep

    def page(self, query, cursor):
        params = dict(query, cursor=cursor)
        req = Request("https://api.openalex.org/works?" + urlencode(params),
                      headers={"User-Agent": "IMKnowledgeHub/0.2", "Accept": "application/json"})
        if self.api_key:
            req.add_header("Authorization", "Bearer " + self.api_key)
        for attempt in range(1, 5):
            if self.remaining <= 0:
                raise BudgetReached("Orçamento de chamadas atingido")
            self.remaining -= 1
            self.calls += 1
            try:
                with self.opener(req, timeout=30) as response:
                    payload = json.load(response)
                if not isinstance(payload, dict) or not isinstance(payload.get("meta"), dict) \
                        or not isinstance(payload.get("results"), list):
                    raise CollectionError("Envelope OpenAlex inválido")
                return payload
            except HTTPError as exc:
                if exc.code not in TRANSIENT or attempt == 4:
                    raise CollectionError(f"HTTP {exc.code}") from None
                delay = retry_delay(exc.headers.get("Retry-After"), attempt)
            except (URLError, TimeoutError, ConnectionError):
                if attempt == 4:
                    raise CollectionError("Falha de transporte") from None
                delay = retry_delay(None, attempt)
            if delay > 120:
                raise CollectionError("Reagendar conforme Retry-After")
            if self.remaining:
                self.sleep(delay)


def normalize_work(work, start, end):
    if not isinstance(work, dict):
        raise CollectionError("Registro OpenAlex inválido")
    external_value = work.get("id")
    title_value = work.get("title")
    external = external_value.rstrip("/").rsplit("/", 1)[-1] if isinstance(external_value, str) else ""
    title = " ".join(title_value.split()) if isinstance(title_value, str) else ""
    published = work.get("publication_date")
    try:
        date.fromisoformat(published)
    except (TypeError, ValueError):
        raise CollectionError("Data de publicação OpenAlex inválida") from None
    if not start <= published <= end:
        raise CollectionError("Publicação fora da janela solicitada")
    if not WORK.fullmatch(external) or not title:
        raise UnidentifiableWork("ID OpenAlex inválido" if not WORK.fullmatch(external) else "Título ausente ou inválido")
    doi = (work.get("doi") or "").strip()
    if doi:
        doi = doi.removeprefix("https://doi.org/").removeprefix("http://doi.org/").lower()
        if not DOI.fullmatch(doi):
            raise CollectionError("DOI OpenAlex inválido")
    raw = json.dumps(work, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return external, doi or None, published, raw, hashlib.sha256(raw.encode()).hexdigest()


def run(db, query, client, source_id, institution_id, start, end):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS openalex_progress (
            id INTEGER PRIMARY KEY CHECK(id=1), signature TEXT NOT NULL, cursor TEXT,
            pages INTEGER NOT NULL, expected INTEGER, finished INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS openalex_records (
            openalex_id TEXT PRIMARY KEY NOT NULL, doi TEXT, publication_date TEXT NOT NULL,
            collected_at TEXT NOT NULL, payload TEXT NOT NULL, sha256 TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS openalex_revisions (
            openalex_id TEXT NOT NULL, doi TEXT, publication_date TEXT NOT NULL,
            collected_at TEXT NOT NULL, payload TEXT NOT NULL, sha256 TEXT NOT NULL,
            PRIMARY KEY(openalex_id,sha256));
        CREATE TABLE IF NOT EXISTS openalex_quarantine (
            page INTEGER NOT NULL, position INTEGER NOT NULL,
            publication_date TEXT NOT NULL, collected_at TEXT NOT NULL,
            reason TEXT NOT NULL, payload TEXT NOT NULL, sha256 TEXT NOT NULL,
            PRIMARY KEY(page,position));
    """)
    def summary(pages, status, reason=None):
        result = {"pages": pages, "records": db.execute("SELECT count(*) FROM openalex_records").fetchone()[0],
                  "status": status}
        quarantined = db.execute("SELECT count(*) FROM openalex_quarantine").fetchone()[0]
        if quarantined:
            result["quarantined"] = quarantined
        if reason:
            result["reason"] = reason
        return result
    signature = json.dumps(["openalex-v1", source_id, institution_id, start, end, query], sort_keys=True)
    while True:
        db.execute("BEGIN IMMEDIATE")
        try:
            db.execute("INSERT OR IGNORE INTO openalex_progress VALUES(1,?,'*',0,NULL,0)", (signature,))
            saved, cursor, pages, expected, done = db.execute(
                "SELECT signature,cursor,pages,expected,finished FROM openalex_progress WHERE id=1").fetchone()
            if saved != signature:
                raise CollectionError("Checkpoint pertence a outra consulta")
            if done:
                db.commit()
                return summary(pages, "complete")
            if cursor != "*" and not client.api_key:
                raise CursorKeyRequired("A chave gratuita OpenAlex é necessária para continuar a paginação")
            payload = client.page(query, cursor)
            page = payload["results"]
            total = payload["meta"].get("count")
            if type(total) is not int or total < 0 or len(page) > query["per-page"]:
                raise CollectionError("Contagem ou tamanho da página inválido")
            # A contagem de resultados da OpenAlex pode mudar entre rodadas.
            # Atualizamos expected para o total observado nesta página e validamos
            # a consistência novamente ao chegar ao fim do cursor.
            stamp = datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
            for position, work in enumerate(page):
                try:
                    record = normalize_work(work, start, end)
                except UnidentifiableWork as exc:
                    raw = json.dumps(work, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                    db.execute("INSERT INTO openalex_quarantine VALUES(?,?,?,?,?,?,?)",
                               (pages + 1, position, work["publication_date"], stamp, str(exc), raw,
                                hashlib.sha256(raw.encode()).hexdigest()))
                    continue
                # Uma consulta retomada pode repetir obras quando o indice da API muda.
                # Preservar a versao anterior permite reconciliar a atualizacao da Bronze.
                db.execute("""INSERT OR IGNORE INTO openalex_revisions
                    SELECT * FROM openalex_records WHERE openalex_id=? AND sha256<>?""",
                    (record[0], record[4]))
                db.execute("""INSERT INTO openalex_records VALUES(?,?,?,?,?,?)
                    ON CONFLICT(openalex_id) DO UPDATE SET doi=excluded.doi,
                    publication_date=excluded.publication_date, collected_at=excluded.collected_at,
                    payload=excluded.payload, sha256=excluded.sha256
                    WHERE openalex_records.sha256<>excluded.sha256""",
                    (*record[:3], stamp, *record[3:]))
            next_cursor = payload.get("meta", {}).get("next_cursor")
            count = db.execute("SELECT count(*) FROM openalex_records").fetchone()[0]
            finished = not next_cursor
            # O total da API pode variar enquanto o cursor continua retornando
            # páginas. A exaustão do cursor é o sinal de término da leitura;
            # preservar o checkpoint evita perder páginas válidas por essa deriva.
            if next_cursor and next_cursor == cursor:
                raise CollectionError("Cursor OpenAlex não avançou")
            db.execute("UPDATE openalex_progress SET cursor=?,pages=?,expected=?,finished=? WHERE id=1",
                       (None if finished else next_cursor, pages + 1, total, finished))
            db.commit()
        except BaseException:
            db.rollback()
            raise
        if finished:
            return summary(pages + 1, "complete")
        if client.remaining <= 0 or not client.api_key:
            return summary(pages + 1, "partial",
                           "Chave OpenAlex necessária para continuar a paginação" if not client.api_key
                           else "Orçamento de chamadas atingido")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--source", required=True)
    cli.add_argument("--catalog", type=Path, default=CATALOG)
    cli.add_argument("--database", required=True)
    cli.add_argument("--start", required=True)
    cli.add_argument("--end", required=True)
    cli.add_argument("--rows", type=int, default=100)
    cli.add_argument("--max-calls", type=int, default=1)
    args = cli.parse_args()
    os.umask(0o077)
    report = {"source": args.source, "mode": "historical", "start": args.start,
              "end": args.end, "calls": 0, "records": 0, "status": "failed"}
    try:
        matches = [row for row in json.loads(args.catalog.read_text()) if row.get("id") == args.source]
        if len(matches) != 1 or matches[0].get("enabled") is not True:
            raise CollectionError("Instituição ausente, duplicada ou desabilitada")
        inst = matches[0]
        query = build_query(inst, args.start, args.end, args.rows)
        client = OpenAlexClient(args.max_calls, os.environ.get("OPENALEX_API_KEY"))
        with sqlite3.connect(args.database) as db:
            result = run(db, query, client, args.source, inst["openalex_id"], args.start, args.end)
        report.update(result)
        return_code = 0 if result["status"] == "complete" else 2
    except (CollectionError, ValueError, KeyError, OSError, sqlite3.Error) as exc:
        report.update(status="partial" if isinstance(exc, (BudgetReached, CursorKeyRequired)) else "failed",
                      reason=str(exc) if isinstance(exc, CollectionError) else type(exc).__name__)
        return_code = 2
    finally:
        if "client" in locals():
            report["calls"] = client.calls
        print(json.dumps(report, ensure_ascii=False))
    return return_code


if __name__ == "__main__":
    raise SystemExit(main())
