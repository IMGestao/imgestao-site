"""Private URL join. Only anonymous regional counts leave the runner."""
import json
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit

from hub.market import agency_week_cube as cube
from hub.market.market_qualification import host_key
from hub.market.public_publisher_index import destination
from hub.market.r2_market_cutover import assert_ready, build_store, create_verified, sha

CATALOG_SHA="3cb37395c7248b1294be8635a28ebf7af183afb1bdda745132b9b8e02367fc17"
CUBE_SHA="cfbbee2dc58e7cc13192bfdf3046c6d32021be01a1c2f56372ac895f5bd14c93"
GROUPS={
    "NA":"CA US MX GL BM PM",
    "CA":"BZ GT HN SV NI CR PA AG AI AW BB BL BQ BS CU CW DM DO GD GP HT JM KN KY LC MF MQ MS PR SX TC TT VC VG VI",
    "SA":"AR BO BR CL CO EC FK GF GY PE PY SR UY VE",
    "EU":"AD AL AT AX BA BE BG BY CH CZ DE DK EE ES FI FO FR GB GG GI GR HR HU IE IM IS IT JE LI LT LU LV MC MD ME MK MT NL NO PL PT RO RS RU SE SI SJ SK SM UA VA XK",
    "AF":"AO BF BI BJ BW CD CF CG CI CM CV DJ DZ EG EH ER ET GA GH GM GN GQ GW KE KM LR LS LY MA MG ML MR MU MW MZ NA NE NG RE RW SC SD SH SL SN SO SS ST SZ TD TG TN TZ UG YT ZA ZM ZW",
    "AS":"AE AF AM AZ BD BH BN BT CN CY GE HK ID IL IN IQ IR JO JP KG KH KP KR KW KZ LA LB LK MM MN MO MV MY NP OM PH PK PS QA SA SG SY TH TJ TL TM TR TW UZ VN YE",
    "OC":"AS AU CK FJ FM GU KI MH MP NC NF NR NU NZ PF PG PN PW SB TK TO TV UM VU WF WS",
    "AN":"AQ"
}
CODES=tuple(GROUPS)+("XX",)
REGION={iso:k for k,items in GROUPS.items() for iso in items.split()}

def hostname(url):
    try:
        parsed=urlsplit(url)
        if parsed.scheme in ("http","https") and not parsed.username:
            return host_key(parsed.hostname)
    except ValueError:
        pass
    return None

def directory_index(rows):
    import pycountry
    names={"uk":"GB","south korea":"KR","russia":"RU","vietnam":"VN","taiwan":"TW",
           "turkey":"TR","united states of america":"US","czech republic":"CZ"}
    for country in pycountry.countries:
        for attr in ("alpha_2","alpha_3","name","official_name","common_name"):
            if val:=getattr(country,attr,None):
                names[val.casefold()]=country.alpha_2
    index=defaultdict(set)
    for row in rows:
        if row["qualification_status"] not in ("editorial_direct_evidence","editorial_directory_evidence"):
            continue
        key=host_key(row["host"])
        if not key:
            continue
        hints=list(row["mediacloud_country_hints_alpha3"])
        for e in row.get("additional_directory_evidence",[]):
            if e.get("root_match") and (h:=e.get("country_code_hint") or e.get("country_hint")):
                hints.append(h)
        for hint in hints:
            index[key].add(REGION.get(names.get(hint.strip().casefold()),"XX"))
    return {host:next(iter(zones)) if len(zones)==1 else "XX" for host,zones in index.items()}

def locate(url, verified, directory):
    domain=hostname(url)
    if domain in verified:
        return verified[domain],"verified"
    zone=directory.get(domain,"XX")
    return zone,("directory" if zone!="XX" else "unknown")

def project(store):
    raw=store.read("silver/market/market-qualification-202611-v3.json.gz")
    if sha(raw)!=CATALOG_SHA:
        raise ValueError("catalog")
    directory=directory_index(cube.g.unpacked(raw)["candidates"])
    config=json.loads(Path(__file__).with_name("publisher_regions.json").read_text(encoding="utf8"))
    verified={**config["verified"],**{host:item[0] for host,item in config["additional"].items()}}
    external=json.loads(destination().read_text())
    for host,countries in external.items():
        zones={REGION.get(iso,"XX") for iso in countries}
        if host in directory:
            zones.add(directory[host])
        directory[host]=next(iter(zones)) if len(zones)==1 else "XX"
    raw=store.read(cube.KEY)
    if sha(raw)!=CUBE_SHA:
        raise ValueError("parent")
    parent=cube.g.unpacked(raw)
    groups=defaultdict(Counter)
    evidence=Counter()
    def observe(key,url):
        zone,basis=locate(url,verified,directory)
        groups[key][zone]+=1
        evidence[basis]+=1
    cells,summary=cube.reconcile_week(store,observe)
    ordered=sorted(cells)
    if [[d,list(a),t,s,cells[d,a,t,s]] for d,a,t,s in ordered]!=parent["cells"]:
        raise ValueError("order")
    matrix=[[groups[k][z] for z in CODES] for k in ordered]
    if any(sum(row)!=cells[k] for row,k in zip(matrix,ordered)) or sum(evidence.values())!=summary["total"]:
        raise ValueError("coverage")
    result=dict(schema=1,cubeSha256=CUBE_SHA,codes=CODES,rows=matrix,evidence=dict(evidence))
    packed=cube.g.packed(result)
    create_verified(store,cube.g.PREFIX+"publisher-regions-v2.json.gz",packed)
    print("REGION_TOTALS",json.dumps(dict(zip(CODES,map(sum,zip(*matrix)))),sort_keys=True),sha(packed))
    print("REGION_META",json.dumps({k:v for k,v in result.items() if k!="rows"}))
    for i in range(0,len(matrix),80):
        print("REGION_ROWS",i,json.dumps(matrix[i:i+80],separators=(",",":")))

if __name__=="__main__":
    try:
        store=build_store()
        assert_ready(store)
        project(store)
    except Exception as exc:
        print("REGION_BLOCKED",type(exc).__name__)
        raise SystemExit(1) from None
