"""Global source discovery; candidate title matches, not approved news or themes."""
import argparse
import datetime as dt
import hashlib
import json
import re
import unicodedata
from pathlib import Path

CAP = 5 * 1024**3
PROJECT = "im-knowledge-hub"
VERSION = "im-source-discovery-lexical-pt-en-es-v1"
IDS = tuple(f"TOP-{i:03}" for i in range(1, 20))
AXES = {"axis_1": IDS[:6], "axis_2": IDS[6:12], "axis_3": IDS[12:]}
# Additional exploratory phrases, not a validated multilingual classifier.
EXTRA = (
    ("business strategy","competitive strategy","competitive advantage","corporate strategy","estrategia empresarial","estrategia competitiva","ventaja competitiva","estrategia corporativa"),
    ("strategic planning","strategic plan","planificación estratégica","plan estratégico"),
    ("operational efficiency","operational excellence","eficiencia operativa","excelencia operacional"),
    ("productivity","team performance","productividad","rendimiento de equipos"),
    ("strategy execution","strategy implementation","ejecución estratégica","implementación de la estrategia"),
    ("portfolio management","project prioritization","project portfolio","gestión de cartera","gestión de portafolio","priorización de proyectos"),
    ("corporate governance","board of directors","gobierno corporativo","gobernanza corporativa","consejo de administración"),
    ("data governance","data quality","data privacy","gobernanza de datos","calidad de datos","privacidad de datos"),
    ("risk management","enterprise risk","gestión de riesgos","riesgos empresariales"),
    ("leadership","psychological safety","leadership development","liderazgo","seguridad psicológica"),
    ("business process management","process management","process redesign","gestión de procesos","rediseño de procesos"),
    ("regulatory compliance","compliance program","anti-corruption","cumplimiento normativo","programa de integridad","anticorrupción"),
    ("artificial intelligence","machine learning","generative ai","inteligencia artificial","aprendizaje automático","ia generativa"),
    ("digital transformation","process digitization","technology adoption","transformación digital","digitalización de procesos","adopción de tecnología"),
    ("agentic ai","ai agents","artificial intelligence agents","ia agéntica","agentes de ia"),
    ("automation","robotic process automation","automatización","automatización robótica de procesos"),
    ("innovation","innovations","innovación","innovaciones"),
    ("change management","organizational change","organizational transformation","gestión del cambio","cambio organizacional","transformación organizacional"),
    ("process mining","minería de procesos"),
)

def terms():
    official = json.loads((Path(__file__).resolve().parents[1] / "classification" / "terms-pt.json").read_text(encoding="utf-8"))
    if set(official) != set(IDS):
        raise ValueError("official taxonomy changed; review mapping")
    return {key: sorted(set(official[key]) | set(EXTRA[i])) for i, key in enumerate(IDS)}

def pattern(words):
    # BigQuery RE2; Unicode boundaries prevent matches inside longer words.
    return r"(?:^|[^\p{L}\p{N}])(?:" + "|".join(re.sub(r"([\\.^$|?*+(){}\[\]])", r"\\\1", unicodedata.normalize("NFKC", w).casefold()) for w in words) + r")(?:$|[^\p{L}\p{N}])"

def query_spec():
    vocabulary = terms()
    groups = {f"t{i:02}": vocabulary[key] for i, key in enumerate(IDS, 1)}
    groups.update({axis: sorted({w for key in keys for w in vocabulary[key]}) for axis, keys in AXES.items()})
    groups["any_topic"] = sorted({w for values in vocabulary.values() for w in values})
    patterns = {name: pattern(words) for name, words in groups.items()}
    counts = ",\n       ".join(f"COUNT(DISTINCT IF(REGEXP_CONTAINS(normalized_title, @{name}), url, NULL)) AS {name}" for name in patterns)
    sql = f"""
WITH indexed AS (
 SELECT NULLIF(LOWER(RTRIM(TRIM(domain), '.')), '') AS host,
        url, NORMALIZE_AND_CASEFOLD(COALESCE(title,''), NFKC) AS normalized_title
 FROM `gdelt-bq.gdeltv2.gal`
 WHERE date >= TIMESTAMP(@day) AND date < TIMESTAMP(DATE_ADD(@day, INTERVAL 1 DAY))
   AND url IS NOT NULL AND TRIM(url) != ''
)
SELECT host, COUNT(*) AS indexed_rows, COUNT(DISTINCT url) AS distinct_urls,
       COUNT(DISTINCT IF(TRIM(normalized_title) != '', url, NULL)) AS with_title,
       {counts}
FROM indexed
GROUP BY host
"""
    return sql, patterns

def summarize(rows):
    rows = [dict(row) for row in rows]
    names = [f"t{i:02}" for i in range(1, 20)]
    metrics = ["indexed_rows","distinct_urls","with_title","any_topic", *AXES, *names]
    hosts = set()
    ranked = []
    for row in rows:
        if row["host"] in hosts:
            raise ValueError("duplicate host")
        hosts.add(row["host"])
        if not all(type(row[k]) is int and row[k] >= 0 for k in metrics):
            raise ValueError("invalid counts")
        if not row["indexed_rows"] >= row["distinct_urls"] >= row["with_title"] >= row["any_topic"]:
            raise ValueError("invalid denominators")
        if any(row[k] > row["any_topic"] for k in [*AXES, *names]):
            raise ValueError("invalid thematic incidence")
        if any(row[axis] < max(row[names[IDS.index(k)]] for k in keys) or
               row[axis] > sum(row[names[IDS.index(k)]] for k in keys)
               for axis, keys in AXES.items()):
            raise ValueError("invalid axis union")
        if row["any_topic"] > sum(row[k] for k in AXES):
            raise ValueError("invalid global union")
        if row["host"] and row["any_topic"]:
            ranked.append({"host":row["host"],"status":"candidate_unreviewed",
                "distinct_urls":row["distinct_urls"],"indexed_rows":row["indexed_rows"],
                "with_title":row["with_title"],"candidate_urls":row["any_topic"],
                "candidate_share":row["any_topic"]/row["distinct_urls"],
                "axes":{axis:row[axis] for axis in AXES},
                "themes":dict(zip(IDS,(row[n] for n in names)))})
    ranked.sort(key=lambda r:(-r["candidate_urls"],-r["candidate_share"],r["host"]))
    return {"method":VERSION,"publishable":False,"catalog_approved":False,
        "hosts_with_valid_urls":sum(bool(r["host"]) for r in rows),
        "hosts_with_candidates":len(ranked),
        "totals":{k:sum(r[k] for r in rows) for k in metrics},
        "unnamed_host_totals":{k:sum(r[k] for r in rows if not r["host"]) for k in metrics},
        "candidates":ranked}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--day",type=dt.date.fromisoformat,default=dt.date(2026,11,1))
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--execute",action="store_true")
    parser.add_argument("--approved-remaining-bytes",type=int,default=0)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output already exists")
    if args.execute and not 0 < args.approved_remaining_bytes <= CAP:
        parser.error("explicit remaining approved pilot budget required, up to 5 GiB")
    from google.cloud import bigquery
    client = bigquery.Client(project=PROJECT)
    sql, patterns = query_spec()
    params = [bigquery.ScalarQueryParameter("day","DATE",args.day)] + [
        bigquery.ScalarQueryParameter(name,"STRING",value) for name,value in patterns.items()]
    dry = client.query(sql,job_config=bigquery.QueryJobConfig(dry_run=True,use_query_cache=False,query_parameters=params))
    estimate = dry.total_bytes_processed
    limit = args.approved_remaining_bytes if args.execute else CAP
    if type(estimate) is not int or not 0 <= estimate <= limit:
        raise SystemExit("Blocked: estimate exceeds approved budget or invalid")
    report = {"method":VERSION,"day_utc":str(args.day),"date_basis":"GAL mixed publication/detection",
        "estimated_bytes":estimate,"status":"dry_run_only","publishable":False,
        "vocabulary_sha256":hashlib.sha256(json.dumps(terms(),sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
        "language_scope":"exploratory PT/EN/ES terms; other languages underdetected"}
    if args.execute:
        job = client.query(sql,job_id=f"im_source_discovery_{args.day:%Y%m%d}_v1",
            job_config=bigquery.QueryJobConfig(query_parameters=params,maximum_bytes_billed=limit,
                job_timeout_ms=120000,use_query_cache=True),job_retry=None)
        try:
            report.update(summarize(job.result(timeout=150,job_retry=None)))
        except Exception:
            job.cancel()
            raise
        report.update(status="executed",job_id=job.job_id,location=job.location,
            processed_bytes=job.total_bytes_processed,billed_bytes=job.total_bytes_billed,
            cache_hit=job.cache_hit)
    with args.output.open("x",encoding="utf-8") as file:
        json.dump(report,file,ensure_ascii=False,indent=2)
    print(json.dumps({k:v for k,v in report.items() if k!="candidates"},ensure_ascii=True))

if __name__ == "__main__":
    main()
