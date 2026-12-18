"""Exporta apenas contagens públicas da edição piloto F06."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[2]


def edition(silver, predictions):
    with sqlite3.connect(silver.resolve().as_uri() + "?mode=ro", uri=True) as db:
        db.execute("BEGIN")
        ids = {r[0] for r in db.execute("SELECT publication_id FROM publications")}
        topics = {r[0]: {"crossref": 0, "google-news": 0} for r in db.execute("SELECT id FROM im_topics")}
        start, end = db.execute("SELECT min(window_start),max(window_end) FROM collection_runs WHERE source_id='crossref'").fetchone()
        news_dates = db.execute("SELECT DISTINCT substr(finished_at,1,10) FROM collection_runs WHERE source_id='google-news'").fetchall()
    if len(news_dates) != 1 or not start or not end or len(topics) != 19:
        raise ValueError("Cobertura incompatível com a edição piloto")
    seen = set()
    sources = Counter()
    suggested = 0
    for line in predictions.read_text().splitlines():
        record = json.loads(line)
        pid, source = record["id"], record["fonte"]
        if pid in seen or record["versao"] != "im-f06-v1" or source not in {"crossref","google-news"}:
            raise ValueError("Identidade, versão ou fonte incompatível")
        seen.add(pid)
        sources[source] += 1
        suggested += bool(record["evidencias"])
        for topic in record["evidencias"]:
            topics[topic][source] += 1
    if seen != ids:
        raise ValueError("Publicações diferentes da base Silver")
    return dict(version="im-f06-v1", sources=sources, suggested=suggested, start=start, end=end,
                newsDate=news_dates[0][0], topics=topics)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("silver","predictions"):
        cli.add_argument(name,type=Path)
    args = cli.parse_args()
    print(json.dumps(edition(args.silver,args.predictions),ensure_ascii=False,indent=2))
