"""Aggregate-only weekly exploration cube. Reuses verified Silver and Gold; no BQ or model."""
import gzip
import json
from collections import Counter
from hub.market import agency_week_gold as g
from hub.market import agency_week_residual as residual
from hub.market import afp_annual_pilot as annual
from hub.market.r2_market_cutover import build_store, assert_ready, create_verified, sha

KEY = g.PREFIX + "exploration-cube-v1.json.gz"

def cell_key(result, source, day):
    agencies = tuple(sorted(set(result["agencies"])))
    if not agencies or set(agencies) - g.AGENCIES or list(agencies) != sorted(source["agencies"]):
        raise ValueError("agency membership")
    if result["category"] not in g.TOPICS or not 1 <= day <= 7:
        raise ValueError("category or day")
    return day, agencies, result["category"], residual.status(result, source)

def aggregate_margins(cells):
    days, agencies, categories, statuses = Counter(), Counter(), Counter(), Counter()
    for (day, members, category, status), count in cells.items():
        if type(count) is not int or count <= 0 or day not in range(1,8) or not members or set(members)-g.AGENCIES or category not in g.TOPICS or status not in residual.STATUSES:
            raise ValueError("invalid cube cell")
        days[day] += count
        categories[category] += count
        statuses[status] += count
        for agency in members:
            agencies[agency] += count
    return dict(total=sum(days.values()),days=dict(days),agencies=dict(agencies),
                categories=dict(categories),statuses={k:statuses[k] for k in residual.STATUSES})

def audit_annual(store):
    # The original annual query returns only monthly aggregate rows, not the URL keys needed for an exact union.
    raw=store.read(annual.KEY)
    doc=json.loads(gzip.decompress(raw))
    rows=doc["monthly"]
    scopes=doc["totals"]
    n=sum(v["distinct_urls"] for v in scopes.values())
    if len(rows)!=24 or n!=102649 or sum(v["distinct_urls"] for v in rows)!=n or doc.get("publishable") is not False:
        raise ValueError("annual coverage contract")
    return dict(period=[doc["start_utc"],doc["end_exclusive_utc"]],count=n,sha256=sha(raw),
                grain="monthly_scope_aggregates",union_with_week=None,full_url_keys_available_in_object=False)

def reconcile_week(store, observe=None):
    sources,hashes=g.read_week(store)
    raw_summary=store.read(g.PREFIX+"weekly-summary.json.gz")
    if sha(raw_summary)!=residual.SUMMARY_SHA:
        raise ValueError("summary hash")
    summary=g.unpacked(raw_summary)
    if summary["input_hashes"]!=hashes or summary["total"]!=len(sources) or summary["publishable"] is not False:
        raise ValueError("summary integrity")
    residual_report=g.unpacked(store.read(residual.PREFIX+"manifest.json.gz"))
    if residual_report["source_summary_sha256"]!=residual.SUMMARY_SHA or residual_report["total"]!=len(sources) or residual_report["publishable"] is not False:
        raise ValueError("residual integrity")
    cells=Counter()
    seen=set()
    for day in range(1,8):
        expected=summary["daily"][day-1]
        raw=store.read(g.daily_key(day))
        subset=g.subset_for(sources,day)
        if expected["day"]!=day or sha(raw)!=expected["sha256"] or expected["total"]!=len(subset):
            raise ValueError("daily manifest")
        for result in g.validate(raw,day,hashes,subset):
            if result["id"] in seen:
                raise ValueError("duplicate news")
            seen.add(result["id"])
            key=cell_key(result,sources[result["url"]],day)
            cells[key] += 1
            if observe is not None:
                observe(key,result["url"])
    margins=aggregate_margins(cells)
    if len(seen)!=len(sources) or margins["total"]!=summary["total"] or margins["agencies"]!=summary["agencies"] or margins["categories"]!=summary["categories"] or margins["statuses"]!=residual_report["counts"] or margins["days"]!={r["day"]:r["total"] for r in summary["daily"]}:
        raise ValueError("cube margins")
    return cells,summary

def project(store):
    cells,summary=reconcile_week(store)
    annual_audit=audit_annual(store)
    # Store no URL, title, ID, description, source content or model score.
    cube=dict(schema=1,period=summary["period"],total=summary['total'],source_summary_sha256=residual.SUMMARY_SHA,
              dimensions=["day","agency_memberships","category","status","count"],
              cells=[[day,list(agencies),cat,status,count] for (day,agencies,cat,status),count in sorted(cells.items())],
              annual_aggregate_audit=annual_audit,reference_publication_approved=False,experimental=True,
              bigquery_queries=0,inference_pairs=0)
    raw=g.packed(cube)
    create_verified(store,KEY,raw)
    # Sanitized aggregates only, as required for validation and subsequent frontend integration.
    print("WEEK_CUBE_AGGREGATE_JSON",json.dumps(cube,separators=(",",":")),flush=True)
    print("WEEK_CUBE_VERIFIED",json.dumps(dict(total=summary['total'],cells=len(cells),sha256=sha(raw),bytes=len(raw),
          annual_count=annual_audit["count"],union_verified=False,bigquery_queries=0,inference_pairs=0)),flush=True)
    return cube

if __name__=="__main__":
    try:
        store=build_store()
        assert_ready(store)
        project(store)
    except Exception as exc:
        print("WEEK_CUBE_BLOCKED",type(exc).__name__,flush=True)
        raise SystemExit(1) from None
