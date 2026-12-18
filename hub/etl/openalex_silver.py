"""Importa uma coleta OpenAlex Bronze completa para o modelo Silver v1."""
import argparse
from contextlib import closing
from datetime import date, datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hub/connectors"))
from openalex import CollectionError

WORK = re.compile(r"^W\d+$")
INSTITUTION = re.compile(r"^I\d+$")
AUTHOR = re.compile(r"^A\d+$")
DOI = re.compile(r"^10\.\d+/\S+$", re.I)
ROR = re.compile(r"^[0-9a-hjkmnp-tv-z]{9}$", re.I)


class IdentityConflict(ValueError):
    """Identificadores externos que exigem revisao antes da consolidacao."""


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def stable(*parts):
    return digest(json.dumps(parts, ensure_ascii=False, separators=(",", ":")).encode())


def utc(value):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("Instante de coleta sem fuso")
    return stamp.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def external_id(value, pattern, label):
    ident = (value or "").rstrip("/").rsplit("/", 1)[-1]
    if not pattern.fullmatch(ident):
        raise ValueError(f"Identificador {label} OpenAlex inválido")
    return ident


def normalized_doi(value):
    if not value:
        return None
    doi = value.strip()
    for prefix in ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "http://dx.doi.org/"):
        if doi.lower().startswith(prefix):
            doi = doi[len(prefix):]
            break
    doi = doi.lower()
    if not DOI.fullmatch(doi):
        raise ValueError("DOI OpenAlex inválido")
    return doi


def label(db, table, ident, name):
    if not name:
        return None
    name = " ".join(str(name).split())
    if not name:
        return None
    ident = ident or table + ":" + stable(name.casefold())
    db.execute(f"INSERT INTO {table}(id,name) VALUES (?,?) ON CONFLICT(id) DO NOTHING", (ident, name))
    stored = db.execute(f"SELECT name FROM {table} WHERE id=?", (ident,)).fetchone()
    if stored and stored[0] != name:
        # IDs externos são a identidade; manter o primeiro rótulo evita flutuação por tradução.
        return ident
    return ident


def load_catalog(path):
    catalog = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(catalog, list):
        raise ValueError("Catálogo institucional inválido")
    by_openalex, by_id = {}, {}
    for item in catalog:
        oid, rid = item.get("openalex_id"), item.get("ror")
        if item.get("id") in by_id:
            raise ValueError("ID interno institucional duplicado no catálogo")
        by_id[item["id"]] = item
        if oid:
            if not INSTITUTION.fullmatch(oid) or oid in by_openalex:
                raise ValueError("ID OpenAlex institucional inválido ou duplicado no catálogo")
            by_openalex[oid] = item
        if rid and not ROR.fullmatch(rid):
            raise ValueError("ID ROR inválido no catálogo")
    return by_openalex, by_id


def bronze(path):
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    conn.execute("BEGIN")
    return closing(conn)


def verify_bronze(origin):
    progress = origin.execute(
        "SELECT signature,expected,finished FROM openalex_progress WHERE id=1").fetchone()
    if not progress or progress[2] != 1:
        raise ValueError("Checkpoint OpenAlex incompleto")
    signature = json.loads(progress[0])
    if not isinstance(signature, list) or len(signature) != 6 or signature[0] != "openalex-v1":
        raise ValueError("Assinatura OpenAlex inválida")
    _, source_id, institution_id, start, end, query = signature
    if not all(isinstance(x, str) for x in (source_id, institution_id, start, end)) or not isinstance(query, dict):
        raise ValueError("Metadados da consulta OpenAlex inválidos")
    try:
        from datetime import date
        start, end = date.fromisoformat(start).isoformat(), date.fromisoformat(end).isoformat()
    except ValueError:
        raise ValueError("Janela da consulta OpenAlex inválida") from None
    filters = query.get("filter", "")
    if (f"authorships.institutions.lineage:{institution_id}" not in filters or
            f"from_publication_date:{start}" not in filters or
            f"to_publication_date:{end}" not in filters or
            query.get("sort") != "publication_date:desc"):
        raise ValueError("Consulta OpenAlex diverge da instituição, janela ou ordenação declaradas")
    # Checkpoints com revisoes preservam a ordem de chegada da API, que pode
    # mudar entre rodadas. A leitura canonica ordena os registros atuais por data.
    revised = origin.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='openalex_revisions'").fetchone()
    order = "publication_date DESC,openalex_id" if revised else "rowid"
    rows = origin.execute(
        "SELECT openalex_id,doi,publication_date,collected_at,payload,sha256 "
        "FROM openalex_records ORDER BY " + order).fetchall()
    # OpenAlex can update the result total while cursor pagination is in progress.
    # Cursor exhaustion (finished=1) establishes completeness; expected is retained as
    # source metadata, not treated as a stable record-count invariant.
    if type(progress[1]) is not int or progress[1] < 0:
        raise ValueError("Total OpenAlex inválido no checkpoint")
    stamps, previous_date = [], None
    verified = []
    for oa_id, doi, published, stamp, raw, sha in rows:
        oa_id = external_id(oa_id, WORK, "work")
        stamp = utc(stamp)
        if digest(raw.encode()) != sha:
            raise ValueError(f"Hash OpenAlex divergente em {oa_id}")
        item = json.loads(raw)
        payload_id = external_id(item.get("id"), WORK, "work")
        payload_doi = normalized_doi(item.get("doi"))
        if payload_id != oa_id or payload_doi != doi or item.get("publication_date") != published:
            raise ValueError(f"Chaves da Bronze divergem do payload em {oa_id}")
        date.fromisoformat(published)
        if not start <= published <= end:
            raise ValueError(f"Publicação fora da janela em {oa_id}")
        if previous_date is not None and published > previous_date:
            raise ValueError("Registros OpenAlex fora da ordem decrescente por data")
        previous_date = published
        title = " ".join((item.get("title") or "").split())
        if not title:
            raise ValueError(f"Título OpenAlex ausente em {oa_id}")
        stamps.append(stamp)
        verified.append((oa_id, doi, published, stamp, raw, sha, item))
    if not stamps:
        stamps = [datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")]
    key = "openalex:" + stable(progress[0], [(r[0], r[3], r[5]) for r in verified])
    return source_id, institution_id, start, end, key, stamps, verified


def verify_quarantine(origin, start, end):
    if not origin.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='openalex_quarantine'").fetchone():
        return 0
    count = 0
    for published, stamp, reason, raw, sha in origin.execute(
            "SELECT publication_date,collected_at,reason,payload,sha256 FROM openalex_quarantine"):
        utc(stamp)
        if digest(raw.encode()) != sha:
            raise ValueError("Hash do registro em quarentena divergente")
        item = json.loads(raw)
        if item.get("publication_date") != published or not start <= published <= end:
            raise ValueError("Registro em quarentena fora da janela")
        if reason not in ("ID OpenAlex inválido", "Título ausente ou inválido"):
            raise ValueError("Motivo da quarentena inválido")
        count += 1
    return count


def _find_publication(db, doi, oa_id):
    by_doi = db.execute("SELECT publication_id,doi,openalex_id FROM publications WHERE doi=?", (doi,)).fetchone() if doi else None
    by_openalex = db.execute("SELECT publication_id,doi,openalex_id FROM publications WHERE openalex_id=?", (oa_id,)).fetchone()
    if by_doi and by_openalex and by_doi[0] != by_openalex[0]:
        raise IdentityConflict(f"Identidade ambígua entre DOI e OpenAlex {oa_id}; revisão necessária")
    return by_doi or by_openalex


def _ensure_institution(db, institution, catalog):
    if not isinstance(institution, dict):
        return None
    oa_id = external_id(institution.get("id"), INSTITUTION, "institution")
    name = institution.get("display_name") or oa_id
    known = catalog.get(oa_id)
    ror_url = institution.get("ror") or (known or {}).get("ror")
    ror = (ror_url or "").rstrip("/").rsplit("/", 1)[-1] or None
    if ror and not ROR.fullmatch(ror):
        raise ValueError(f"ROR OpenAlex inválido em {oa_id}")
    ident = (known or {}).get("id") or "openalex:" + oa_id
    row = db.execute("SELECT id,name,ror FROM institutions WHERE id=? OR ror=?", (ident, ror)).fetchone() if ror else \
        db.execute("SELECT id,name,ror FROM institutions WHERE id=?", (ident,)).fetchone()
    if row:
        if row[2] and ror and row[2] != ror:
            raise ValueError(f"ROR conflitante para instituição {oa_id}")
        return row[0]
    db.execute("INSERT INTO institutions(id,name,ror) VALUES(?,?,?)", (ident, name, ror))
    return ident


def _set_authors(db, publication_id, authorships):
    if db.execute("SELECT 1 FROM publication_authors WHERE publication_id=? LIMIT 1", (publication_id,)).fetchone():
        return
    pos = 0
    for authorship in authorships:
        author = (authorship or {}).get("author") or {}
        name = " ".join((author.get("display_name") or "").split())
        if not name:
            continue
        pos += 1
        orcid_url = author.get("orcid") or ""
        orcid = orcid_url.rstrip("/").rsplit("/", 1)[-1] or None
        if orcid and not re.fullmatch(r"\d{4}-\d{4}-\d{4}-\d{3}[0-9X]", orcid, re.I):
            raise ValueError("ORCID OpenAlex inválido")
        external = author.get("id") or ""
        aid = None
        if orcid:
            known = db.execute("SELECT id FROM authors WHERE orcid=?", (orcid,)).fetchone()
            aid = known[0] if known else "orcid:" + orcid
        if not aid:
            aid = ("openalex:" + external_id(external, AUTHOR, "author") if external else
                   "name:" + stable(name.casefold()))
        db.execute("INSERT INTO authors(id,name,orcid) VALUES(?,?,?) ON CONFLICT(id) DO NOTHING", (aid, name, orcid))
        db.execute("INSERT INTO publication_authors VALUES(?,?,?) ON CONFLICT(publication_id,author_id) DO NOTHING",
                   (publication_id, aid, pos))


def _set_institutions(db, publication_id, authorships, catalog):
    for authorship in authorships:
        for inst in (authorship or {}).get("institutions") or []:
            ident = _ensure_institution(db, inst, catalog)
            if ident:
                db.execute("INSERT INTO publication_institutions VALUES(?,?) ON CONFLICT DO NOTHING",
                           (publication_id, ident))


def _set_countries(db, publication_id, authorships):
    codes = set()
    for authorship in authorships:
        codes.update((code or "").upper() for code in (authorship or {}).get("countries") or [])
    for code in sorted(codes):
        if not re.fullmatch(r"[A-Z]{2}", code):
            raise ValueError("Código de país OpenAlex inválido")
        db.execute("INSERT INTO countries(code) VALUES(?) ON CONFLICT DO NOTHING", (code,))
        db.execute("INSERT INTO publication_countries VALUES(?,?) ON CONFLICT DO NOTHING", (publication_id, code))


def _set_terms(db, publication_id, item):
    for kind in ("topic", "keyword"):
        values = item.get("topics" if kind == "topic" else "keywords") or []
        for value in values:
            ident = (value or {}).get("id")
            name = (value or {}).get("display_name")
            if not name:
                continue
            external = ident.rstrip("/").rsplit("/", 1)[-1] if ident else None
            term_id = "openalex:" + external if external else "openalex:" + stable(kind, name.casefold())
            db.execute("INSERT INTO terms(id,kind,vocabulary,label) VALUES(?,?,?,?) ON CONFLICT(id) DO NOTHING",
                       (term_id, kind, "OpenAlex", " ".join(name.split())))
            db.execute("INSERT INTO publication_terms VALUES(?,?) ON CONFLICT DO NOTHING", (publication_id, term_id))


def _merge_record(db, run_id, record, catalog):
    oa_id, doi, published, stamp, raw, sha, item = record
    existing = _find_publication(db, doi, oa_id)
    pid = existing[0] if existing else ("doi:" + doi if doi else "openalex:" + oa_id)
    if existing:
        existing_doi, existing_oa = existing[1], existing[2]
        if existing_doi and doi and existing_doi != doi or existing_oa and existing_oa != oa_id:
            raise IdentityConflict(f"Identificadores conflitantes para {pid}")
        # Um identificador externo só pode ser preenchido se a unicidade continuar inequívoca.
        doi = existing_doi or doi
        oa_id_value = existing_oa or oa_id
        old = db.execute("SELECT doi,openalex_id,title,publication_date,publication_type,language,source_id,publisher_id," 
                         "cited_by_count,open_access,canonical_url FROM publications WHERE publication_id=?", (pid,)).fetchone()
    else:
        oa_id_value = oa_id
        old = (None,) * 11
    location = item.get("primary_location") or {}
    source = location.get("source") or {}
    source_id = label(db, "sources", "openalex:" + source.get("id", "").rstrip("/").rsplit("/", 1)[-1]
                      if source.get("id") else None, source.get("display_name"))
    host = source.get("host_organization")
    publisher_id = label(db, "publishers", "openalex:" + host.rstrip("/").rsplit("/", 1)[-1]
                         if isinstance(host, str) and host else None, source.get("host_organization_name"))
    oa = item.get("open_access") or {}
    values = (doi, oa_id_value, " ".join((item.get("title") or "").split()), published,
              item.get("type"), item.get("language"), source_id, publisher_id,
              item.get("cited_by_count"), (1 if oa.get("is_oa") is True else 0 if oa.get("is_oa") is False else None),
              ("https://doi.org/" + doi) if doi else item.get("id"))
    merged = tuple(new if prior is None else prior for prior, new in zip(old, values))
    # OpenAlex pode preencher lacunas de outra fonte; não substitui valores já preservados na Silver.
    db.execute("""INSERT INTO publications(publication_id,doi,openalex_id,title,publication_date,publication_type,
        language,source_id,publisher_id,cited_by_count,open_access,canonical_url,updated_at)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(publication_id) DO UPDATE SET
        doi=excluded.doi,openalex_id=excluded.openalex_id,title=excluded.title,
        publication_date=excluded.publication_date,publication_type=excluded.publication_type,
        language=excluded.language,source_id=excluded.source_id,publisher_id=excluded.publisher_id,
        cited_by_count=excluded.cited_by_count,open_access=excluded.open_access,canonical_url=excluded.canonical_url,
        updated_at=CASE WHEN excluded.updated_at>publications.updated_at THEN excluded.updated_at ELSE publications.updated_at END""",
        (pid, *merged, stamp))
    locator = "records/openalex/" + oa_id
    db.execute("INSERT INTO observations VALUES(?,?,?,?,?,?,NULL,NULL) ON CONFLICT(run_id,external_id) DO NOTHING",
               (run_id, oa_id, pid, stamp, sha, locator))
    _set_authors(db, pid, item.get("authorships") or [])
    _set_institutions(db, pid, item.get("authorships") or [], catalog)
    _set_countries(db, pid, item.get("authorships") or [])
    _set_terms(db, pid, item)


def import_openalex(origin_path, silver_path, catalog_path=None, quarantine_conflicts=False):
    origin_path, silver_path = Path(origin_path), Path(silver_path)
    if origin_path.resolve() == silver_path.resolve():
        raise ValueError("O destino Silver deve ser distinto da origem Bronze")
    catalog_path = Path(catalog_path) if catalog_path else ROOT / "hub/catalog/institutions.json"
    catalog_by_openalex, catalog_by_id = load_catalog(catalog_path)
    with bronze(origin_path) as origin, closing(sqlite3.connect(silver_path)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        if db.execute("PRAGMA user_version").fetchone()[0] != 1:
            raise ValueError("Silver deve estar inicializada no esquema v1")
        with db:
            db.execute("BEGIN IMMEDIATE")
            source_id, institution_id, start, end, run_id, stamps, records = verify_bronze(origin)
            quarantined = verify_quarantine(origin, start, end)
            institution = catalog_by_id.get(source_id)
            if not institution or institution.get("openalex_id") != institution_id:
                raise ValueError("Instituição da coleta não corresponde ao catálogo versionado")
            db.execute("INSERT INTO collection_sources VALUES('openalex','OpenAlex') ON CONFLICT(id) DO NOTHING")
            db.execute("INSERT INTO collection_runs VALUES(?,?,?,?,?,?,'complete') ON CONFLICT(id) DO NOTHING",
                       (run_id, "openalex", min(stamps), max(stamps), start, end))
            if quarantine_conflicts:
                db.execute("""CREATE TABLE IF NOT EXISTS openalex_identity_conflicts (
                    run_id TEXT NOT NULL REFERENCES collection_runs(id),
                    external_id TEXT NOT NULL, doi TEXT, reason TEXT NOT NULL,
                    payload TEXT NOT NULL, sha256 TEXT NOT NULL,
                    PRIMARY KEY(run_id,external_id))""")
                db.execute("DELETE FROM openalex_identity_conflicts WHERE run_id=?", (run_id,))
            before = db.execute("SELECT count(*) FROM publications").fetchone()[0]
            conflicts = 0
            for record in records:
                db.execute("SAVEPOINT openalex_record")
                try:
                    _merge_record(db, run_id, record, catalog_by_openalex)
                except IdentityConflict as exc:
                    db.execute("ROLLBACK TO openalex_record")
                    if not quarantine_conflicts:
                        raise
                    db.execute("INSERT INTO openalex_identity_conflicts VALUES(?,?,?,?,?,?)",
                               (run_id, record[0], record[1], str(exc), record[4], record[5]))
                    conflicts += 1
                finally:
                    db.execute("RELEASE openalex_record")
            if db.execute("PRAGMA foreign_key_check").fetchone():
                raise ValueError("Integridade relacional Silver divergente")
            report = {"status": "complete", "source": source_id, "institution": institution_id,
                      "records": len(records), "inserted": db.execute("SELECT count(*) FROM publications").fetchone()[0]-before,
                      "run_id": run_id}
            if quarantined:
                report["quarantined"] = quarantined
            if conflicts:
                report["identity_conflicts"] = conflicts
            return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--openalex-bronze", required=True, type=Path)
    cli.add_argument("--silver", required=True, type=Path)
    cli.add_argument("--catalog", type=Path)
    args = cli.parse_args()
    os.umask(0o077)
    try:
        print(json.dumps(import_openalex(args.openalex_bronze, args.silver, args.catalog), ensure_ascii=False))
    except (sqlite3.Error, OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False))
        raise SystemExit(2)


if __name__ == "__main__":
    main()
