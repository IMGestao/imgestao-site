"""Only public directory queries. Does not read R2 or send any candidate host."""
import json
import os
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlencode
from hub.market.market_qualification import ENDPOINTS, GROUPS, website_key
from hub.market.market_qualification_v2 import read_url
from hub.market.r2_market_cutover import sha

ROOTS=" ".join("wd:"+q for q in GROUPS["news"])
BROADCAST="wd:Q1616075 wd:Q14350 wd:Q2001305 wd:Q15265344"
QUERY="""PREFIX wd: <http://www.wikidata.org/entity/>
PREFIX wdt: <http://www.wikidata.org/prop/direct/>
SELECT DISTINCT ?site ?iso WHERE {
 VALUES ?root { %s }
 ?outlet wdt:P31/wdt:P279* ?root ; wdt:P856 ?site ; (wdt:P17|wdt:P495|wdt:P159/wdt:P17) ?country .
 ?country wdt:P297 ?iso .
} LIMIT 50001"""

def destination():
    return Path(os.environ["RUNNER_TEMP"])/"publisher-country-v2.json"

def fetch(roots):
    for base in reversed(ENDPOINTS):
        try:
            body=read_url(base+"?"+urlencode({"query":QUERY % roots,"format":"json"}))
            rows=json.loads(body)["results"]["bindings"]
            if not 500<len(rows)<50001:
                raise ValueError("unexpected publisher metadata volume")
            index=defaultdict(set)
            for row in rows:
                key,root=website_key(row["site"]["value"])
                country=row["iso"]["value"]
                if key and root and re.fullmatch("[A-Z]{2}",country):
                    index[key].add(country)
            if len(index)<500:
                raise ValueError("insufficient root identities")
            print("PUBLIC_PUBLISHER_INDEX",base,len(rows),len(index),sha(body))
            return index
        except Exception as exc:
            print("PUBLIC_INDEX_UNAVAILABLE",base,type(exc).__name__,getattr(exc,"code",None))
    raise SystemExit("No usable public publisher index")

if __name__=="__main__":
    news=fetch(ROOTS)
    for host,countries in fetch(BROADCAST).items():
        news[host].update(countries)
    destination().write_text(json.dumps({k:sorted(v) for k,v in news.items()}))
