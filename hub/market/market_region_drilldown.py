"""Minimal weekly public-news navigation projection, explicitly requested for preview.
Raw Silver/Gold, article descriptions, scores, identifiers and credentials stay private.
The original private flags remain unchanged; this contract covers only public links and headlines.
"""
import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl, unquote
from hub.market import agency_week_cube as cube, publisher_regions as geo
from hub.market.agency_week_residual import safe_link
from hub.market.r2_market_cutover import assert_ready, build_store, sha

REGION_SHA = "533f2eb1e83a6b318728f462e790e0dce6ef228cd3b2e3711ab900d432f5fae9"
DATA_DIR = "market-region-drilldown"
# Permit conventional article IDs and attribution/tracking parameters; reject unknown/private
# parameters, authentication material, user emails and non-public hosts rather than exposing them.
QUERY_KEYS = {"id","p","page","article","articleid","article_id","story","storyid","story_id",
    "news","newsid","news_id","item","itemid","item_id","ref","src","source","output","lang",
    "language","v","type","category","cat","date","year","month","day","format","fbclid","gclid",
    "ocid","cid","rss","amp","s","t","m","n","q","aid","nid","no","post","postid","post_id"}
SENSITIVE = re.compile(r"(?:password|passwd|secret|token|signature|session|api[_-]?key|authorization|access[_-]?key|credential|reset[_-]?password)",re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")

def public_link(value):
    if safe_link(value) is None:
        return None
    try:
        p = urlsplit(value)
        host = p.hostname.rstrip(".").lower()
        decoded = unquote(unquote(p.path+"?"+p.query+"#"+p.fragment))
        if (re.search(r"\.(?:lan|home|corp|private|intranet|arpa)$",host) or
                host.startswith(("localhost.","intranet.","internal.","private.")) or
                p.fragment or EMAIL.search(decoded) or
                SENSITIVE.search(decoded) or any(ord(c)<32 or ord(c)==127 for c in decoded)):
            return None
        for key,val in parse_qsl(p.query,keep_blank_values=True):
            key = key.casefold()
            if (key not in QUERY_KEYS and not key.startswith("utm_")) or len(val)>256:
                return None
            if key=="q" and not re.fullmatch(r"[0-9]+",val):
                return None
            if val.startswith(("http://","https://","//")):
                return None
        return value
    except (TypeError,ValueError,AttributeError):
        return None

def public_title(value):
    title = cube.g.clean(value)
    # Use only an existing headline, never infer a headline from the URL or description.
    if not title or len(title)>300 or EMAIL.search(title) or any(ord(c)<32 or ord(c)==127 for c in title):
        return None
    return title

def project(store, external, destination):
    raw = store.read("silver/market/market-qualification-202611-v3.json.gz")
    if sha(raw)!=geo.CATALOG_SHA:
        raise ValueError("catalog hash")
    directory=geo.directory_index(cube.g.unpacked(raw)["candidates"])
    config=json.loads(Path(geo.__file__).with_name("publisher_regions.json").read_text(encoding="utf8"))
    verified={**config["verified"],**{h:v[0] for h,v in config["additional"].items()}}
    for host,countries in external.items():
        zones={geo.REGION.get(c,"XX") for c in countries}
        if host in directory:
            zones.add(directory[host])
        directory[host]=next(iter(zones)) if len(zones)==1 else "XX"
    raw=store.read(cube.KEY)
    if sha(raw)!=geo.CUBE_SHA:
        raise ValueError("cube hash")
    parent=cube.g.unpacked(raw)
    raw_regions=store.read(cube.g.PREFIX+"publisher-regions-v3.json.gz")
    if sha(raw_regions)!=REGION_SHA:
        raise ValueError("region hash")
    regions=cube.g.unpacked(raw_regions)
    indices={(d,tuple(a),cat,s):i for i,(d,a,cat,s,n) in enumerate(parent["cells"])}
    sources,_=cube.g.read_week(store)
    groups=defaultdict(list)
    matrix=[[0]*len(geo.CODES) for _ in parent["cells"]]
    evidence=Counter()
    def observe(key,url):
        zone,basis=geo.locate(url,verified,directory)
        i=indices[key]
        matrix[i][geo.CODES.index(zone)]+=1
        evidence[basis]+=1
        link=public_link(url)
        # A withheld URL still occupies its single reconciled record, without private title.
        groups[zone].append([i,link,public_title(sources[url].get("title")) if link else None])
    cells,summary=cube.reconcile_week(store,observe)
    if (summary["total"]!=14203 or len(indices)!=812 or regions["cubeSha256"]!=geo.CUBE_SHA or
            list(regions["codes"])!=list(geo.CODES) or matrix!=regions["rows"] or dict(evidence)!=regions["evidence"] or
            [[d,list(a),c,s,cells[d,a,c,s]] for d,a,c,s in sorted(cells)]!=parent["cells"]):
        raise ValueError("drilldown does not match the published cube")
    destination.mkdir(parents=True,exist_ok=True)
    manifest=dict(schema=1,cubeSha256=geo.CUBE_SHA,regionsSha256=REGION_SHA,total=14203,
                  period=parent["period"],regions={},projection="public_link_metadata_preview")
    for code in geo.CODES:
        rows=groups[code]
        rows.sort(key=lambda row:(row[0],row[1] or "",row[2] or ""))
        n=sum(r[1] is not None for r in rows)
        titles=sum(r[2] is not None for r in rows)
        if len({r[1] for r in rows if r[1]})!=n:
            raise ValueError("duplicate public links")
        data=dict(schema=1,region=code,cubeSha256=geo.CUBE_SHA,regionsSha256=REGION_SHA,records=rows)
        path=destination/(code+".json")
        path.write_text(json.dumps(data,ensure_ascii=False,separators=(",",":")),encoding="utf8")
        manifest["regions"][code]=dict(count=len(rows),links=n,titles=titles,sha256=sha(path.read_bytes()))
    if sum(v["count"] for v in manifest["regions"].values())!=14203:
        raise ValueError("projection total")
    (destination/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,separators=(",",":")),encoding="utf8")
    print("DRILLDOWN_RECONCILED",json.dumps(manifest,sort_keys=True),flush=True)
    return manifest

if __name__=="__main__":
    try:
        store=build_store()
        assert_ready(store)
        project(store,json.loads(geo.destination().read_text()),Path(os.environ["RUNNER_TEMP"])/DATA_DIR)
    except Exception as exc:
        print("DRILLDOWN_BLOCKED",type(exc).__name__,flush=True)
        raise SystemExit(1) from None
