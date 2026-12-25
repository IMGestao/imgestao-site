"""Private residual drill-down from the verified week, with no model or BigQuery."""
import json
import re
from collections import Counter
from urllib.parse import urlsplit, parse_qsl
from hub.market import agency_week_gold as g
from hub.market.r2_market_cutover import build_store, assert_ready, create_verified, sha

SUMMARY_SHA="9f69a268e47606d2e27077596a7b3ed65e538bcffee0bc06d2657e213d0be72e"
PREFIX=g.PREFIX+"residual-v1/"
STATUSES=("strategic_candidate","no_candidate","review","insufficient_metadata")

def status(result,source):
    if not (g.clean(source.get("title")) or g.clean(source.get("description"))):
        return "insufficient_metadata"
    values={x["status"] for x in result["strategic"].values()}
    if set(result["strategic"])!=set(g.STRATEGIC) or not values <= {"candidate","review","not_candidate"}:
        raise ValueError("strategic coverage")
    if "candidate" in values: return "strategic_candidate"
    if "review" in values: return "review"
    return "no_candidate"

def safe_link(value):
    try:
        if not isinstance(value,str) or len(value)>4096 or any(c.isspace() or ord(c)<32 or ord(c)==127 for c in value) or "\\" in value:
            return None
        p=urlsplit(value)
        if p.scheme not in ("http","https") or p.username or p.password or p.port not in (None,80,443):return None
        if not re.fullmatch(r"[a-z0-9.-]+\.[a-z][a-z0-9-]*",p.hostname or "",re.I):return None
        if re.search(r"\.(local|localhost|internal|test|invalid|example|onion)$",p.hostname,re.I):return None
        if any(re.search(r"password|passwd|secret|token|signature|session|api[_-]?key|authorization|access[_-]?key",k,re.I) for k,_ in parse_qsl(p.query)):return None
        return value
    except ValueError:return None

def partition(results,sources,day):
    counts=Counter(); categories=Counter(); records=[]; seen=set(); unlinked=0
    for result in results:
        source=sources[result["url"]]
        if source["day"]!=day or result["id"]!=g.identity(source) or result["id"] in seen:
            raise ValueError("identity mismatch")
        seen.add(result["id"])
        group=status(result,source)
        counts[group]+=1
        if group=="strategic_candidate":continue
        category=result["category"] if result["evidence"] in ("very_high","high","moderate") else "unclassified"
        categories[group+"|"+category]+=1
        url=safe_link(source["url"])
        unlinked+=url is None
        records.append(dict(id=result["id"],date=f"2026-11-{day:02d}",agencies=source["agencies"],
             title=g.clean(source.get("title"))[:1200] or None,url=url,status=group,
             category=category,category_evidence=result["evidence"]))
    if sum(counts.values())!=len(results) or len(records)!=len(results)-counts["strategic_candidate"]:
        raise ValueError("partition mismatch")
    return dict(counts={s:counts[s] for s in STATUSES},categories=dict(categories),unlinked=unlinked,records=records)

def project(store):
    sources,hashes=g.read_week(store)
    raw_summary=store.read(g.PREFIX+"weekly-summary.json.gz")
    if sha(raw_summary)!=SUMMARY_SHA:raise ValueError("summary hash mismatch")
    summary=g.unpacked(raw_summary)
    if summary["total"]!=len(sources) or summary["input_hashes"]!=hashes or summary["publishable"] is not False or len(summary["daily"])!=7:
        raise ValueError("summary contract")
    entries=[]; totals=Counter(); unlinked=0; seen=set(); objects=[]
    for day in range(1,8):
        subset=g.subset_for(sources,day)
        raw=store.read(g.daily_key(day))
        expected=summary["daily"][day-1]
        if expected["day"]!=day or sha(raw)!=expected["sha256"] or expected["total"]!=len(subset):
            raise ValueError("daily manifest mismatch")
        results=g.validate(raw,day,hashes,subset)
        if seen.intersection(r["id"] for r in results):raise ValueError("cross-day duplicate")
        seen.update(r["id"] for r in results)
        part=partition(results,sources,day)
        totals.update(part["counts"]);unlinked+=part["unlinked"]
        key=PREFIX+f"day-{day:02d}.json.gz"
        payload=g.packed(dict(schema=1,day=day,source_sha256=sha(raw),experimental=True,publishable=False,**part))
        objects.append((key,payload))
        entries.append(dict(key=key,day=day,sha256=sha(payload),bytes=len(payload),counts=part["counts"],references=len(part["records"]),unlinked=part["unlinked"]))
    if len(seen)!=len(sources) or sum(totals.values())!=len(sources):raise ValueError("week reconciliation")
    manifest=dict(schema=1,source_summary_sha256=SUMMARY_SHA,period=summary["period"],total=len(seen),
        counts={s:totals[s] for s in STATUSES},unlinked=unlinked,daily=entries,experimental=True,
        publishable=False,human_validated=False,date_basis="gal_index_date",bigquery_queries=0,inference_pairs=0)
    for key,raw in objects:create_verified(store,key,raw)
    payload=g.packed(manifest)
    create_verified(store,PREFIX+"manifest.json.gz",payload)
    print("WEEK_RESIDUAL_VERIFIED",json.dumps(dict(total=manifest["total"],counts=manifest["counts"],
          references=sum(e["references"] for e in entries),unlinked=unlinked,partitions=len(entries),
          bytes=sum(e["bytes"] for e in entries)+len(payload),sha256=sha(payload),
          bigquery_queries=0,inference_pairs=0,publishable=False)),flush=True)
    return manifest

if __name__=="__main__":
    try:
        store=build_store()
        assert_ready(store)
        project(store)
    except Exception as exc:
        print("WEEK_RESIDUAL_BLOCKED",type(exc).__name__,flush=True)
        raise SystemExit(1) from None
