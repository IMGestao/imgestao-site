"""Review the exact previously persisted queue; compare a frozen shadow policy."""
import argparse
from collections import Counter
import json
from pathlib import Path
from hub.market import contextual_review as c
from hub.market import contextual_review_policy as policy
from hub.market import agency_week_gold as g

LABELS=Path(__file__).with_name("contextual_review_round2_labels.json")
FIRST_SHA="7b4ae161246193650a9308928c8df331098ea437d655b48ac55b1ad4d220f84c"

def queue_bytes(packet, first, report, population):
    queue=c.next_queue(population,first,report)
    raw=g.packed(dict(schema=1,sampleSha256=packet["sampleSha256"],reviewSha256=report["reviewSha256"],
        status="awaiting_review",reviewerType="not_reviewed",records=queue))
    return queue,raw

def round_records(queue, population, first, expected=120):
    index={r["id"]:r for r in population}
    used={g.normalized(r["title"]) for r in first}
    ids={r["id"] for r in first}
    if len(queue)!=expected or len({r["id"] for r in queue})!=len(queue):
        raise ValueError("queue size or identity")
    rows=[]
    for i,item in enumerate(queue,1):
        source=index.get(item["id"])
        if (not source or source["id"] in ids or g.normalized(source["title"]) in used
                or source["day"]!=item["day"] or source["agencies"]!=item["agencies"]):
            raise ValueError("queue provenance or overlap")
        used.add(g.normalized(source["title"]))
        ids.add(source["id"])
        rows.append(dict(source,case=f"R2-{i:03d}",split=c.split("headline:"+g.normalized(source["title"]))))
    return rows

def shadow(rows):
    return [dict(r,strategic=policy.decide(r["title"],r["strategic"])[0]) for r in rows]

def summary(rows):
    return dict(records=len(rows),candidateNews=sum(any(v["status"]=="candidate" for v in r["strategic"].values()) for r in rows),
        candidateAssignments=sum(v["status"]=="candidate" for r in rows for v in r["strategic"].values()))

def first_report(packet, first, labels):
    report=c.project(packet,first,labels)
    candidates=[r for r in report["cases"] if r["modelStatus"]=="strategic_candidate"]
    report["previousCandidates"]=dict(total=len(candidates),
        decisions=dict(Counter(r["review"]["strategicDecision"] for r in candidates)),
        exactThemeAgreement=sum(set(r["proposedThemes"])==set(r["review"]["themes"]) for r in candidates if r["review"]["strategicDecision"]!="inconclusive"))
    return report

def aggregate(first_output, second, first, rows, first_labels, labels, population):
    decisions={**c.validate_labels(dict(cases=first_output["cases"],sampleSha256=first_output["sampleSha256"]),first_labels),
               **c.validate_labels(second,labels)}
    cases=[dict(r,round=1) for r in first_output["cases"]]+[dict(r,round=2) for r in second["cases"]]
    if len(cases)!=236 or len({r["case"] for r in cases})!=236 or len({r["url"] for r in cases})!=236:
        raise ValueError("combined review identity")
    all_records=first+rows
    report=dict(first_output,cases=cases,counts=dict(Counter(r["review"]["strategicDecision"] for r in cases)),
        metrics=c.metrics(all_records,decisions),
        sampleSha256=c.sha(c.compact([first_output["sampleSha256"],second["sampleSha256"]])),
        sourceSampleHashes=[first_output["sampleSha256"],second["sampleSha256"]],
        reviewSha256=c.sha(c.compact([first_output["reviewSha256"],second["reviewSha256"]])),
        rounds=[dict(round=1,total=len(first),counts=first_output["counts"],sampleSha256=first_output["sampleSha256"]),
                dict(round=2,total=len(rows),counts=second["counts"],sampleSha256=second["sampleSha256"])],
        shadowExperiment=second["shadowExperiment"],
        holdoutLimitation="Purposive samples; title evidence only; AI-assisted reference; no human or population accuracy claim")
    queue=c.next_queue(population,all_records,report)
    report["nextQueue"]=dict(records=len(queue),status="awaiting_review",
        agencyMemberships=dict(Counter(a for r in queue for a in r["agencies"])),duplicatesOfReviewedHeadlines=0)
    return report,queue

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--site",type=Path,required=True)
    args=parser.parse_args()
    store=c.build_store()
    c.assert_ready(store)
    published,manifest=c.public_universe(args.site)
    packet,first,population=c.prepare(store,published)
    if packet["sampleSha256"]!=FIRST_SHA:
        raise ValueError("first round changed")
    first_labels=json.loads(c.DECISIONS.read_bytes())
    first_output=first_report(packet,first,first_labels)
    queue,raw=queue_bytes(packet,first,first_output,population)
    key=c.PREFIX+FIRST_SHA+"/next-queues/"+c.sha(raw)+".json.gz"
    if store.read(key)!=raw:
        raise ValueError("frozen queue mismatch")
    rows=round_records(queue,population,first)
    digest=c.sha(c.compact(rows))
    policy_sha=c.sha(Path(policy.__file__).read_bytes())
    tested=shadow(rows)
    blinded=dict(schema=1,version=c.VERSION,round=2,sampleSha256=digest,parentSampleSha256=FIRST_SHA,
        evidenceScope="published_headlines_only",reviewerType="ai_assisted_preliminary",humanValidated=False,
        policyVersion=policy.VERSION,policySha256=policy_sha,indicatorsChanged=False,
        sampleMethod="exact prior queue; twenty records per weekly agency; no repeated reviewed headline",
        cases=[dict(case=r["case"],title=r["title"],url=r["url"],agencies=r["agencies"],
                    date=r["date"],cohort=r["cohort"],language="not_available") for r in rows])
    base=c.PREFIX+digest+"/round2/"
    c.create_verified(store,base+"packet.json.gz",g.packed(dict(packet=blinded,records=rows,
        shadow=tested,policySha256=policy_sha,queueSha256=c.sha(raw))))
    # Shadow processing is cheap deterministic rules only; existing scores are not new confidence.
    all_shadow=shadow(population)
    c.create_verified(store,base+"shadow/"+policy_sha+".json.gz",
        g.packed(dict(policyVersion=policy.VERSION,policySha256=policy_sha,humanValidated=False,
            sourceSummarySha256=c.SUMMARY_SHA,
            rows=[dict(id=r["id"],candidates=[t for t,v in r["strategic"].items() if v["status"]=="candidate"])
                  for r in all_shadow])))
    directory=args.site/c.DIRECTORY
    directory.mkdir(parents=True,exist_ok=True)
    if LABELS.exists():
        labels=json.loads(LABELS.read_bytes())
        second=c.project(blinded,rows,labels)
        index=c.validate_labels(blinded,labels)
        for public,calculated in zip(second["cases"],tested,strict=True):
            public["experimentalThemes"]=[t for t,v in calculated["strategic"].items() if v["status"]=="candidate"]
        second["shadowExperiment"]=dict(version=policy.VERSION,policySha256=policy_sha,
            status="experimental_not_adopted",reference="ai_assisted_headline_review_not_human_gold",
            baseline=summary(rows),contextual=summary(tested),
            baselineMetrics=c.metrics(rows,index),contextualMetrics=c.metrics(tested,index),
            processedExistingMetadata=len(population),populationShadow=summary(all_shadow),
            populationAccuracyAvailable=False)
        combined,next_queue=aggregate(first_output,second,first,rows,first_labels,labels,population)
        next_raw=g.packed(dict(schema=1,status="awaiting_review",sourceReviewSha256=combined["reviewSha256"],records=next_queue))
        c.create_verified(store,base+"next-queues/"+c.sha(next_raw)+".json.gz",next_raw)
        overlay=g.packed(dict(validationLevel="ai_assisted_preliminary",humanValidated=False,publishableAsValidated=False,
            sampleSha256=digest,rows=[dict(id=r["id"],case=r["case"],review=index[r["case"]]) for r in rows]))
        c.create_verified(store,base+"overlays/"+c.sha(overlay)+".json.gz",overlay)
        c.create_verified(store,base+"review/"+c.sha(c.compact(combined))+".json.gz",g.packed(combined))
        (directory/"review.json").write_bytes(c.compact(combined))
        output=second
    else:
        output=dict(blinded,status="review_pending")
    (directory/"round2.json").write_bytes(c.compact(output))
    print("CONTEXTUAL_ROUND2_VERIFIED",json.dumps(dict(sample=len(rows),sample_sha256=digest,
        policy_sha256=policy_sha,status=output["status"],counts=output.get("counts"),
        baseline=summary(rows),shadow=summary(tested),processed_existing=len(population),
        combined=236 if LABELS.exists() else 116,bigquery_queries=0,inference_pairs=0,
        human_validated=False,indicators_changed=False)),flush=True)

if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        import traceback
        print("CONTEXTUAL_ROUND2_BLOCKED",type(exc).__name__,
            [(f.name,f.lineno) for f in traceback.extract_tb(exc.__traceback__) if f.filename.endswith("contextual_review_round2.py")],flush=True)
        raise SystemExit(1) from None
