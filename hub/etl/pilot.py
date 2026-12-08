"""Carrega uma janela Crossref completa e um snapshot RSS na base Silver v1."""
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
from urllib.parse import urlsplit
from xml.etree.ElementTree import ParseError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hub/connectors"))
from google_news import parse_feed
from crossref import CollectionError

HISTORICAL_SHA = "e1d100e2e6187c32be1434a3359882b136e8cfc466a561b1408f3607c7be980f"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def stable(*parts):
    return digest(json.dumps(parts, ensure_ascii=False, separators=(",", ":")).encode())


def utc(value):
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError("Instante de coleta sem fuso")
    return stamp.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def crossref_date(record):
    for key in ("published", "issued", "published-online", "published-print"):
        parts = record.get(key, {}).get("date-parts", [[]])[0]
        if parts:
            if len(parts) > 3 or any(type(v) is not int for v in parts):
                raise ValueError("Data Crossref inválida")
            value = date(*(parts + [1, 1])[:3])
            return value.isoformat()[:(4, 7, 10)[len(parts)-1]]
    return None


def bronze(path):
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    conn.execute("BEGIN")
    return closing(conn)


def register_run(db, provider, key, stamps, window=(None, None)):
    db.execute("INSERT INTO collection_sources VALUES (?,?) ON CONFLICT(id) DO NOTHING",
               (provider, {"crossref": "Crossref", "google-news": "Google News RSS"}[provider]))
    db.execute("""INSERT INTO collection_runs VALUES (?,?,?,?,?,?,'complete')
                  ON CONFLICT(id) DO NOTHING""",
               (key, provider, min(stamps), max(stamps), *window))


def label_id(db, table, name, known=None):
    if not name:
        return None
    name = " ".join(name.split())
    ident = known or table + ":" + stable(name.casefold())
    db.execute(f"INSERT INTO {table}(id,name) VALUES (?,?) ON CONFLICT(id) DO NOTHING", (ident, name))
    return ident


def save(db, row, observation, eligible=None, window_status=None):
    # A ordem de reprocessamento das edições não pode reverter a versão atual.
    stored = db.execute("SELECT updated_at FROM publications WHERE publication_id=?", (row[0],)).fetchone()
    if not stored or row[-1] > stored[0]:
        db.execute("""INSERT INTO publications(publication_id,doi,title,publication_date,publication_type,
            language,source_id,publisher_id,cited_by_count,canonical_url,updated_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(publication_id) DO UPDATE SET
            title=excluded.title,publication_date=excluded.publication_date,publication_type=excluded.publication_type,
            language=excluded.language,source_id=excluded.source_id,publisher_id=excluded.publisher_id,
            cited_by_count=excluded.cited_by_count,canonical_url=excluded.canonical_url,updated_at=excluded.updated_at""", row)
    db.execute("""INSERT INTO observations VALUES(?,?,?,?,?,?,?,?)
                  ON CONFLICT(run_id,external_id) DO NOTHING""", (*observation, eligible, window_status))
    return not stored or row[-1] > stored[0]


def replace_authors(db, pid, authors):
    db.execute("DELETE FROM publication_authors WHERE publication_id=?", (pid,))
    for pos, author in enumerate(authors, 1):
        name = author.get("name") or " ".join(filter(None,[author.get("given"), author.get("family")]))
        if not name:
            continue
        orcid = (author.get("ORCID") or "").rstrip("/").rsplit("/", 1)[-1] or None
        aid = "orcid:"+orcid if orcid else "byline:"+stable(pid, pos, name)
        db.execute("INSERT INTO authors VALUES(?,?,?) ON CONFLICT(id) DO NOTHING", (aid, name, orcid))
        db.execute("""INSERT INTO publication_authors VALUES(?,?,?)
                      ON CONFLICT(publication_id,author_id) DO NOTHING""", (pid, aid, pos))


def load_crossref(db, origin):
    check = origin.execute("SELECT signature,expected,finished FROM progress WHERE id=1").fetchone()
    if not check or check[2] != 1:
        raise ValueError("Checkpoint Crossref incompleto")
    version, source, query = json.loads(check[0])
    rows = origin.execute("SELECT doi,collected_at,payload,sha256 FROM records ORDER BY doi").fetchall()
    if version != "crossref-v1" or len(rows) != check[1] or not rows:
        raise ValueError("Lote Crossref vazio ou divergente")
    key = "crossref:" + stable(check[0], [(r[0], r[1], r[3]) for r in rows])
    window = [re.search("(?:^|,)" + side + r"-(?:pub|index)-date:([0-9-]+)", query["filter"])[1]
              for side in ("from", "until")]
    register_run(db, "crossref", key, [utc(r[1]) for r in rows], window)
    for doi, stamp, raw, sha in rows:
        item = json.loads(raw)
        if digest(raw.encode()) != sha or doi != item["DOI"].strip().lower():
            raise ValueError("Integridade da origem Crossref divergente")
        pid = "doi:" + doi
        stamp = utc(stamp)
        title = " ".join(item["title"][0].split())
        periodical = label_id(db, "sources", (item.get("container-title") or [None])[0], source)
        publisher = label_id(db, "publishers", item.get("publisher"))
        language = (item.get("language") or "").strip().lower() or None
        changed = save(db, (pid, doi, title, crossref_date(item), item.get("type"), language,
                            periodical, publisher, item.get("is-referenced-by-count"), "https://doi.org/"+doi, stamp),
                       (key, doi, pid, stamp, sha, "records/doi/"+doi))
        if changed:
            replace_authors(db, pid, item.get("author", []))
    return len(rows)


def load_history(db, path):
    raw = path.read_bytes()
    if digest(raw) != HISTORICAL_SHA:
        raise ValueError("Arquivo diferente da exportação Crossref v0.3.2 inventariada")
    rows = json.loads(raw.decode("utf-8-sig"))
    run_id = "crossref:archive:" + HISTORICAL_SHA
    stamps = [utc(r["DataColeta"]) for r in rows]
    register_run(db, "crossref", run_id, stamps, ("2025-11-29", "2026-11-28"))
    for index, (r, stamp) in enumerate(zip(rows, stamps)):
        doi = r["DOI"].strip().lower()
        pid = "doi:" + doi
        row = (pid, doi, " ".join(r["Titulo"].split()), r["Data"], r["Tipo"],
               r["Idioma"].strip().lower() or None, label_id(db, "sources", r["Periodico"], r["FonteID"]),
               label_id(db, "publishers", r["Editor"]), r["Citacoes"], "https://doi.org/" + doi, stamp)
        observation = (run_id, doi, pid, stamp, HISTORICAL_SHA, "/" + str(index))
        if save(db, row, observation, r["ElegivelIndicador"], r["SituacaoData"]):
            authors = [{"name": name.strip()} for name in r["Autores"].split(";") if name.strip()]
            replace_authors(db, pid, authors)
    return len(rows)


def load_rss(db, origin, run):
    criteria = "WHERE id=?" if run is not None else "ORDER BY id DESC LIMIT 1"
    info = origin.execute("SELECT id,url,collected_at,sha256 FROM rss_runs "+criteria,
                          () if run is None else (run,)).fetchone()
    if not info:
        raise ValueError("Execução RSS ausente")
    seq, url, stamp, sha = info
    stamp = utc(stamp)
    exists = origin.execute("SELECT 1 FROM sqlite_master WHERE name='rss_snapshots'").fetchone()
    snapshot = origin.execute("SELECT payload FROM rss_snapshots WHERE run_id=?", (seq,)).fetchone() if exists else None
    members = {r[0] for r in origin.execute("SELECT id FROM rss_seen WHERE run_id=?", (seq,))}
    if snapshot:
        if digest(snapshot[0]) != sha:
            raise ValueError("Hash divergente no snapshot RSS")
        rows, _ = parse_feed(snapshot[0])
    elif origin.execute("SELECT count(*) FROM rss_runs").fetchone()[0] == 1:
        rows = origin.execute("SELECT id,published,title,source,link FROM rss_records").fetchall()
    else:
        raise ValueError("Snapshot legado sem XML em base com várias coletas")
    if {r[0] for r in rows} != members:
        raise ValueError("Lista de itens diverge do snapshot RSS")
    key = "rss:" + stable(url, stamp, sha)
    register_run(db, "google-news", key, [stamp])
    for pid, published, title, source, link in rows:
        if urlsplit(link).scheme not in {"http","https"} or not urlsplit(link).hostname:
            raise ValueError("Link RSS inválido")
        pub_date = utc(published)[:10] if published else None
        save(db, (pid, None, " ".join(title.split()), pub_date, "news-article", None,
                  label_id(db, "sources", source), None, None, link, stamp),
             (key, pid, pid, stamp, sha, f"rss_seen/{seq}/{pid}"))
    return len(rows)


def pilot(crossref, rss, target, run=None, history=None):
    if target.resolve() in {crossref.resolve(), rss.resolve()}:
        raise ValueError("O destino deve ser distinto das origens")
    with bronze(crossref) as cr, bronze(rss) as news, closing(sqlite3.connect(target)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        if db.execute("PRAGMA user_version").fetchone()[0] == 0:
            if db.execute("SELECT 1 FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchone():
                raise ValueError("Destino ocupado por outro esquema")
            for file in ("001-initial.sql", "taxonomy-v1.sql"):
                db.executescript((ROOT/"docs/data-model"/file).read_text())
        if db.execute("PRAGMA user_version").fetchone()[0] != 1:
            raise ValueError("Versão incompatível")
        with db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM im_topics LIMIT 1").fetchone():
                raise ValueError("Taxonomia v1 ausente")
            before = db.execute("SELECT count(*) FROM publications").fetchone()[0]
            historical_count = load_history(db, history) if history is not None else 0
            cr_count = load_crossref(db, cr)
            rss_count = load_rss(db, news, run)
            if db.execute("PRAGMA foreign_key_check").fetchone():
                raise ValueError("Integridade relacional divergente")
            count = db.execute("SELECT count(*) FROM publications").fetchone()[0]
            observations = db.execute("SELECT count(*) FROM observations").fetchone()[0]
        return dict(status="complete", historical=historical_count, crossref=cr_count, rss=rss_count, total=count,
                    inserted=count-before, observations=observations)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("crossref","rss","silver"):
        cli.add_argument("--"+name, required=True, type=Path)
    cli.add_argument("--rss-run", type=int)
    cli.add_argument("--history", type=Path, help="Exportação v0.3.2 conferida da Crossref")
    args = cli.parse_args()
    os.umask(0o077)
    try:
        print(json.dumps(pilot(args.crossref,args.rss,args.silver,args.rss_run,args.history)))
    except (sqlite3.Error, OSError, ValueError, KeyError, IndexError, TypeError, ParseError, CollectionError) as exc:
        print(json.dumps(dict(status="failed", error=str(exc))))
        raise SystemExit(2)
