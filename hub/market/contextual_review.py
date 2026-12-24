"""Versioned contextual review using existing snapshots; no collection or inference."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
import os
from pathlib import Path
from hub.market import agency_week_gold as g
from hub.market.agency_week_residual import status, SUMMARY_SHA
from hub.market.market_region_drilldown import public_link, public_title
from hub.market.r2_market_cutover import build_store, assert_ready, create_verified, sha

VERSION = "contextual-review-v1"
DIRECTORY = "public/observatorio/market/review-v1"
DECISIONS = Path(__file__).with_name("contextual_review_labels.json")
PREFIX = "gold/market/contextual-review-v1/"
CANDIDATE_PREFIX = "gold/market/agency-candidates/validation-v1/runs/51436879276/"
LIMIT = 140

def compact(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()

def rank(value):
    return hashlib.sha256((VERSION + ":" + value).encode()).hexdigest()

def split(identity):
    return "holdout" if int(rank("split:" + identity)[:8], 16) % 3 == 0 else "development"

def eligible(source, published):
    url, title = source["url"], public_title(source.get("title"))
    return bool(title and public_link(url) and published.get(url) == title)

def choose_sample(records):
    """Census candidates; hashed strata for review, negatives and IPTC uncertainty."""
    chosen = {}
    def add(row, reason):
        identity = row["id"]
        chosen.setdefault(identity, dict(row, selection=[]))["selection"].append(reason)
    def pick(pool, count, reason):
        for row in sorted(pool, key=lambda r: rank(reason + r["id"]))[:count]:
            add(row, reason)
    for row in records:
        if row["group"] == "strategic_candidate":
            add(row, "all_eligible_strategic_candidates")
    for agency in sorted(g.AGENCIES):
        for group in ("review", "no_candidate"):
            pick([r for r in records if agency in r["agencies"] and r["group"] == group],
                 2, "agency:" + agency + ":" + group)
    for category in g.TOPICS:
        pool = [r for r in records if r["category"] == category]
        pick([r for r in pool if r["evidence"] in ("very_high", "high")], 1, "iptc:high:" + category)
        pick([r for r in pool if r["evidence"] not in ("very_high", "high")], 1, "iptc:uncertain:" + category)
    for topic in g.STRATEGIC:
        pool = [r for r in records if r["group"] != "strategic_candidate"]
        if pool:
            best = sorted(pool, key=lambda r: (-r["strategic"][topic]["score"], rank(topic+r["id"])))[0]
            add(best, "missed_topic_probe:" + topic)
    if len(chosen) > LIMIT:
        raise ValueError("sample limit")
    return sorted(chosen.values(), key=lambda r: rank("order:" + r["id"]))

def public_universe(site):
    found = {}
    # Annual references are also already authorized public metadata.
    directory = site / "public/observatorio/market/calendar-2026"
    manifest = json.loads((directory / "manifest.json").read_bytes())
    for entry in manifest["files"].values():
        for chunk in entry["chunks"]:
            raw = (directory / chunk["file"]).read_bytes()
            if sha(raw) != chunk["sha256"]:
                raise ValueError("public metadata hash")
            values = json.loads(gzip.decompress(raw))
            if len(values) != chunk["count"]:
                raise ValueError("public metadata count")
            for row in values:
                if row[0] and row[1]:
                    found[row[0]] = row[1]
    directory = site / "public/observatorio/market/weekly-202611"
    weekly = json.loads((directory/"manifest.json").read_bytes())
    if weekly["total"] != 14203:
        raise ValueError("weekly public total")
    for code, entry in weekly["regions"].items():
        raw = (directory/(code+".json")).read_bytes()
        if sha(raw) != entry["sha256"]:
            raise ValueError("weekly public hash")
        data = json.loads(raw)
        for _, url, title in data["records"]:
            if url and title:
                found[url] = title
    return found, manifest

def prepare(store, published):
    sources, hashes = g.read_week(store)
    raw = store.read(g.PREFIX + "weekly-summary.json.gz")
    if sha(raw) != SUMMARY_SHA:
        raise ValueError("weekly source hash")
    summary = g.unpacked(raw)
    records = []
    population = Counter()
    excluded = Counter()
    for day in range(1, 8):
        subset = g.subset_for(sources, day)
        raw = store.read(g.daily_key(day))
        if sha(raw) != summary["daily"][day-1]["sha256"]:
            raise ValueError("daily source hash")
        for result in g.validate(raw, day, hashes, subset):
            source = sources[result["url"]]
            group = status(result, source)
            population[group] += 1
            if not eligible(source, published):
                excluded[group] += 1
                continue
            records.append(dict(result, title=public_title(source["title"]), day=day,
                                group=group, cohort="weekly", date=f"2026-11-{day:02d}"))
    if sum(population.values()) != 14203:
        raise ValueError("population reconciliation")
    chosen = choose_sample(records)
    candidates = json.loads(gzip.decompress(store.read(CANDIDATE_PREFIX+"report.json.gz")))["technical_ready"]
    for agency in sorted({a for r in candidates for a in r["agencies"]}):
        pool = [r for r in candidates if agency in r["agencies"] and eligible(r, published)]
        for row in sorted(pool, key=lambda r: rank(agency+r["url"]))[:2]:
            if any(r["url"] == row["url"] for r in chosen):
                continue
            chosen.append(dict(id=sha(row["url"].encode()), url=row["url"], title=public_title(row["title"]),
                agencies=row["agencies"], date=(row.get("published_at") or row.get("observed_at"))[:10],
                cohort="new_agencies", group="not_classified", category=None, strategic={},
                evidence=None, selection=["new_agency:"+agency]))
    if len(chosen)>LIMIT or len({r["id"] for r in chosen})!=len(chosen):
        raise ValueError("bounded unique sample")
    chosen.sort(key=lambda r: rank("order:"+r["id"]))
    for i, row in enumerate(chosen, 1):
        row.update(case=f"C{i:03d}", split=split(row["id"]))
    sample_digest = sha(compact(chosen))
    packet = dict(schema=1, version=VERSION, sampleSha256=sample_digest,
        evidenceScope="published_headlines_only", reviewerType="ai_assisted_preliminary",
        humanValidated=False, period=["2026-11-01","2026-11-07"],
        sampleMethod="candidate census plus purposive hashed strata; not population representative",
        population=dict(population), excluded=dict(excluded),
        cases=[dict(case=r["case"],title=r["title"],url=r["url"],agencies=r["agencies"],
                    date=r["date"],cohort=r["cohort"],language="not_available") for r in chosen])
    return packet, chosen, records

def validate_labels(packet, labels):
    if labels.get("sampleSha256") != packet["sampleSha256"] or labels.get("reviewerType") != "ai_assisted_preliminary":
        raise ValueError("review provenance")
    rows = labels["decisions"]
    if len(rows)!=len(packet["cases"]) or len({r["case"] for r in rows})!=len(rows):
        raise ValueError("complete unique decisions")
    index={r["case"]:r for r in packet["cases"]}
    for row in rows:
        if set(row) != {"case","iptc","themes","strategicDecision","reason","evidence"}:
            raise ValueError("decision fields")
        case=index.get(row["case"])
        if not case or row["iptc"] not in (*g.TOPICS,None):
            raise ValueError("IPTC decision")
        if not isinstance(row["themes"],list) or len(set(row["themes"]))!=len(row["themes"]) or not set(row["themes"])<=set(g.STRATEGIC):
            raise ValueError("theme decision")
        if row["strategicDecision"] not in ("confirmed","rejected","inconclusive"):
            raise ValueError("review status")
        if bool(row["themes"]) != (row["strategicDecision"]=="confirmed"):
            raise ValueError("status/theme mismatch")
        if not isinstance(row["reason"],str) or not 12<=len(row["reason"])<=600:
            raise ValueError("decision rationale")
        if not isinstance(row["evidence"],str) or not row["evidence"] or row["evidence"].casefold() not in case["title"].casefold():
            raise ValueError("headline evidence")
    return {row["case"]:row for row in rows}

def metrics(records, decisions):
    groups={}
    def evaluate(selected):
        confusion=Counter()
        rejection=Counter()
        deferred=Counter()
        iptc=Counter()
        for row in selected:
            label=decisions[row["case"]]
            if label["iptc"] is not None:
                iptc["reviewed"]+=1
                iptc["agreed"]+=row["category"]==label["iptc"]
            for topic in g.STRATEGIC:
                state=row["strategic"][topic]["status"]
                prediction=state=="candidate"
                if label["strategicDecision"]=="inconclusive":
                    confusion["abstained"]+=1
                    continue
                truth=topic in label["themes"]
                confusion["tp" if prediction and truth else "fp" if prediction else "fn" if truth else "tn"]+=1
                if state=="not_candidate":
                    rejection["false" if truth else "true"]+=1
                if state=="review":
                    deferred["positive" if truth else "negative"]+=1
        def ratio(a,b):
            return round(a/b,6) if b else None
        return dict(records=len(selected),confusion=dict(confusion),
            precision=ratio(confusion["tp"],confusion["tp"]+confusion["fp"]),
            recall=ratio(confusion["tp"],confusion["tp"]+confusion["fn"]),
            rejectionPrecision=ratio(rejection["true"],sum(rejection.values())),
            explicitRejections=dict(rejection),modelDeferred=dict(deferred),
            decisionCoverage=ratio(sum(confusion[k] for k in ("tp","fp","fn","tn")),19*len(selected)),
            iptc=dict(iptc),interpretation="agreement_with_assisted_review_on_selected_headlines_not_population_accuracy")
    for subset in ("development","holdout"):
        selected=[r for r in records if r["split"]==subset and r["cohort"]=="weekly"]
        groups[subset]=evaluate(selected)
    weekly=[r for r in records if r["cohort"]=="weekly"]
    groups["byAgency"]={a:evaluate([r for r in weekly if a in r["agencies"]]) for a in sorted(g.AGENCIES)}
    by_topic={}
    for topic in g.STRATEGIC:
        counts=Counter()
        for row in weekly:
            label=decisions[row["case"]]
            if label["strategicDecision"]=="inconclusive":
                counts["abstained"]+=1
                continue
            prediction=row["strategic"][topic]["status"]=="candidate"
            truth=topic in label["themes"]
            counts["tp" if prediction and truth else "fp" if prediction else "fn" if truth else "tn"]+=1
        by_topic[topic]=dict(counts)
    groups["byTheme"]=by_topic
    groups["languageStatus"]="source_language_not_available_no_language_accuracy_claim"
    return groups

def project(packet, records, labels):
    decisions=validate_labels(packet, labels)
    comparisons=metrics(records, decisions)
    out=[]
    for row in records:
        decision=decisions[row["case"]]
        proposed=[t for t,v in row["strategic"].items() if v["status"]=="candidate"]
        out.append(dict(next(c for c in packet["cases"] if c["case"]==row["case"]),
            split=row["split"], modelStatus=row["group"], proposedIptc=row["category"],
            proposedThemes=proposed, review=decision))
    counts=dict(Counter(d["strategicDecision"] for d in decisions.values()))
    return dict(packet, cases=out, status="assisted_review_complete_human_validation_pending",
        counts=counts, metrics=comparisons, reviewSha256=sha(compact(labels)), evaluatorVersion="metrics-v2", humanValidated=False, indicatorsChanged=False,
        adoptionGate=dict(approved=False, reason="independent_human_reference_required",
            precisionTarget=.90, recallTarget=.80, rejectionPrecisionTarget=.90),
        nextSteps=["independent_human_adjudication","recalibrate_on_development_only",
                   "evaluate_locked_policy_on_holdout","publish_only_after_explicit_acceptance"])

def next_queue(records, reviewed, report, limit=120):
    seen={r["id"] for r in reviewed}
    used_titles={g.normalized(r["title"]) for r in reviewed}
    errors={t:m.get("fp",0)+m.get("fn",0) for t,m in report["metrics"]["byTheme"].items()}
    candidates=[r for r in records if r["id"] not in seen and g.normalized(r["title"]) not in used_titles]
    def priority(row):
        return sum(errors[t]*v["score"] for t,v in row["strategic"].items()) + (row["group"]=="review")
    pools={a:sorted([r for r in candidates if a in r["agencies"]],
                   key=lambda r:(-priority(r),rank("next:"+r["id"]))) for a in sorted(g.AGENCIES)}
    selected=[]
    while len(selected)<limit and any(pools.values()):
        for agency,pool in pools.items():
            while pool and (pool[0]["id"] in seen or g.normalized(pool[0]["title"]) in used_titles):
                pool.pop(0)
            if pool and len(selected)<limit:
                row=pool.pop(0)
                seen.add(row["id"])
                used_titles.add(g.normalized(row["title"]))
                selected.append(dict(id=row["id"],day=row["day"],agencies=row["agencies"],
                    category=row["category"],priorityReason="errors_observed_in_assisted_sample",
                    label=None))
    return selected


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--site",type=Path,required=True)
    args=p.parse_args()
    store=build_store()
    assert_ready(store)
    published, manifest=public_universe(args.site)
    packet, records, population_records=prepare(store,published)
    private=compact(dict(packet=packet,records=records,publicManifestSha256=sha(compact(manifest))))
    create_verified(store,PREFIX+packet["sampleSha256"]+"/packet.json.gz",g.packed(json.loads(private)))
    directory=args.site/DIRECTORY
    directory.mkdir(parents=True,exist_ok=True)
    if DECISIONS.exists():
        labels=json.loads(DECISIONS.read_bytes())
        output=project(packet,records,labels)
        queue=next_queue(population_records,records,output)
        queue_raw=g.packed(dict(schema=1,sampleSha256=packet["sampleSha256"],reviewSha256=output["reviewSha256"],
            status="awaiting_review",reviewerType="not_reviewed",records=queue))
        queue_key=PREFIX+packet["sampleSha256"]+"/next-queues/"+sha(queue_raw)+".json.gz"
        create_verified(store,queue_key,queue_raw)
        overlay=g.packed(dict(schema=1,sampleSha256=packet["sampleSha256"],reviewSha256=output["reviewSha256"],
            validationLevel="ai_assisted_preliminary",humanValidated=False,publishableAsValidated=False,
            rows=[dict(id=r["id"],case=r["case"],split=r["split"],review=labels["decisions"][i])
                  for i,r in enumerate(records)]))
        if any(r["case"]!=label["case"] for r,label in zip(records,labels["decisions"],strict=True)):
            raise ValueError("overlay order")
        create_verified(store,PREFIX+packet["sampleSha256"]+"/overlays/"+sha(overlay)+".json.gz",overlay)
        prior=[r for r in output["cases"] if r["modelStatus"]=="strategic_candidate"]
        output["previousCandidates"]=dict(total=len(prior),decisions=dict(Counter(r["review"]["strategicDecision"] for r in prior)),
            exactThemeAgreement=sum(set(r["proposedThemes"])==set(r["review"]["themes"]) for r in prior if r["review"]["strategicDecision"]!="inconclusive"))
        output["nextQueue"]=dict(records=len(queue),status="awaiting_review",
            agencyMemberships=dict(Counter(a for r in queue for a in r["agencies"])),
            duplicatesOfReviewedHeadlines=0)
        output["holdoutLimitation"]="URL split; same event or headline may occur across partitions; not independent human validation"
        create_verified(store,PREFIX+packet["sampleSha256"]+"/reviews/"+sha(compact(output))+".json.gz",g.packed(output))
    else:
        output=dict(packet,status="review_pending",indicatorsChanged=False)
    (directory/"review.json").write_bytes(compact(output))
    print("CONTEXTUAL_REVIEW_VERIFIED",json.dumps(dict(sample=len(records),weekly=sum(r["cohort"]=="weekly" for r in records),
        new_agencies=sum(r["cohort"]=="new_agencies" for r in records),population=packet["population"],
        excluded=packet["excluded"],sample_sha256=packet["sampleSha256"],status=output["status"],
        counts=output.get("counts"),metrics=output.get("metrics"),bigquery_queries=0,inference_pairs=0,
        human_validated=False,indicators_changed=False)),flush=True)

if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        import traceback
        print("CONTEXTUAL_REVIEW_BLOCKED",type(exc).__name__,
              [(f.name,f.lineno) for f in traceback.extract_tb(exc.__traceback__) if f.filename.endswith("contextual_review.py")],flush=True)
        raise SystemExit(1) from None
