"""Deterministic first-pass topic discovery for AFP metadata (no paid API).

Input: JSONL with url, title, optional lang, date, channel.
Output: aggregate-only JSON; multi-label areas and primary area kept separate.
This is a lexical baseline, NOT validated semantic classification.
"""
import argparse
from collections import Counter
import hashlib
import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit

VOCAB = {
 "humanas": {
  "politica": ("election", "elections", "vote", "parliament", "president", "eleicao", "eleições", "elecciones", "gouvernement", "government"),
  "economia": ("economy", "economic", "inflation", "trade", "finance", "economia", "inflacao", "comercio", "mercado", "économie"),
  "sociedade": ("education", "school", "migration", "culture", "educacao", "escola", "educacion", "cultura", "immigration"),
  "esportes": ("football", "soccer", "olympic", "tennis", "futebol", "futbol", "sport", "sports"),
 },
 "exatas": {
  "tecnologia": ("artificial intelligence", "inteligencia artificial", "intelligence artificielle", "machine learning", "software", "cybersecurity", "tecnologia", "technology"),
  "engenharia": ("engineering", "engineer", "satellite", "rocket", "spacecraft", "engenharia", "ingenieria"),
  "energia": ("renewable energy", "solar power", "wind power", "nuclear energy", "energia solar", "energia nuclear", "énergie"),
 },
 "biologicas": {
  "saude": ("hospital", "vaccine", "disease", "medicine", "health", "saude", "salud", "vacina", "vaccin", "maladie"),
  "biologia": ("genetics", "genome", "biology", "biodiversity", "wildlife", "genetica", "biologia", "biodiversidade"),
  "ambiente": ("ecosystem", "deforestation", "species", "ecology", "ecossistema", "desmatamento", "écosystème"),
 },
}
AREAS=tuple(VOCAB)
def norm(value):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", value.casefold()) if not unicodedata.combining(c)).split())
def classify(title):
    text=" "+re.sub(r"[^\w ]", " ",norm(title))+" "
    hits={area:sorted(topic for topic,words in groups.items() if any(" "+norm(w)+" " in text for w in words)) for area,groups in VOCAB.items()}
    matched=[area for area in AREAS if hits[area]]
    return {"primary":matched[0] if len(matched)==1 else ("multidisciplinar" if matched else "nao_classificado"),
            "areas":matched,"topics":[area+"/"+topic for area in AREAS for topic in hits[area]],"method":"lexical_v1"}
def run(input_path):
    primary=Counter();areas=Counter();topics=Counter();langs=Counter();months=Counter()
    seen=set();total=0;missing_title=0;invalid=0
    with Path(input_path).open(encoding="utf-8") as stream:
        for line in stream:
            if not line.strip():continue
            record=json.loads(line)
            url=record.get("url","")
            host=urlsplit(url).hostname
            if not host or urlsplit(url).scheme not in ("http","https"):
                invalid+=1;continue
            identity=(record.get("channel",""),host.casefold(),url.strip())
            if identity in seen:continue
            seen.add(identity);total+=1
            title=record.get("title") or ""
            if not title.strip():missing_title+=1
            result=classify(title)
            primary[result["primary"]]+=1
            areas.update(result["areas"]);topics.update(result["topics"])
            langs[record.get("lang") or "nao_informado"]+=1
            months[str(record.get("date") or "desconhecido")[:7]]+=1
    assert sum(primary.values())==total
    return {"version":1,"status":"exploratory_not_validated","method":"lexical_v1",
      "source":"AFP observed URL metadata","denominator":"unique channel+host+URL",
      "total":total,"invalid_urls":invalid,"missing_title":missing_title,
      "primary_areas":dict(sorted(primary.items())),"area_incidence":dict(sorted(areas.items())),
      "topics":dict(sorted(topics.items())),"languages_declared":dict(sorted(langs.items())),
      "months":dict(sorted(months.items())),
      "limitations":["Keyword classification; no semantic validation","Multilabel area incidences may exceed total",
        "Primary multidisciplinary when multiple areas; unclassified otherwise",
        "No full-text or external article retrieval","Language is declared metadata, not inferred"]}
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--input",required=True,help="Private AFP JSONL metadata file")
    parser.add_argument("--output",required=True,help="Aggregate JSON report")
    args=parser.parse_args()
    report=run(args.input)
    Path(args.output).write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("MARKET_TOPIC_DISCOVERY",report["total"],report["primary_areas"])
if __name__=="__main__":main()
