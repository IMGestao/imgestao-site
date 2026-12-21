"""Paired title/description experiment on the completed six-agency query."""
import hashlib
import html
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

TMP = Path(os.environ["RUNNER_TEMP"])
INPUT = TMP / "paired-input.json"
def clean(s):
    return " ".join(html.unescape(s).split()) if isinstance(s,str) else ""

def prepare():
    from google.cloud import bigquery
    from hub.market.agency_field_inventory import CODES, JOB, daily, sql
    client = bigquery.Client(project=daily.PROJECT)
    job = client.get_job(JOB, location="US")
    if job.query != sql() or job.error_result or job.state != "DONE":
        raise ValueError("original inventory job mismatch")
    observations = defaultdict(set)
    for record in job.result(timeout=120,job_retry=None):
        for raw in record.gal:
            gal = json.loads(raw)
            title, description = clean(gal.get("title")), clean(gal.get("desc"))
            if title and description:
                observations[record.agency, record.url].add((title,description))
    counts = Counter(a for a,u in observations)
    if counts != {a:30 for a in CODES} or len({u for a,u in observations}) != 180:
        raise ValueError("paired cohort mismatch")
    rows = []
    for (agency,url), pairs in sorted(observations.items()):
        title,desc = min(pairs)
        rows.append(dict(agency=agency,id=hashlib.sha256(url.encode()).hexdigest(),title=title,desc=desc))
    INPUT.write_text(json.dumps(rows))
    INPUT.chmod(0o600)
    print("PAIRED_INPUT",len(rows),"equal_title_desc",sum(r["desc"].casefold()==r["title"].casefold() for r in rows),"multiple_metadata_pairs",sum(len(v)>1 for v in observations.values()),flush=True)

def classify(mode):
    # Import the pinned classifier checkout first, as configured by the workflow.
    from hub.market.semantic_market import STRATEGIC, assess
    from hub.market.semantic_market_r2 import LocalNLI
    engine = LocalNLI(TMP/"paired-model")
    out = []
    for row in json.loads(INPUT.read_text()):
        text = row["title"]
        if mode == "combined" and row["desc"].casefold() != text.casefold():
            text += " "+row["desc"]
        rec = dict(title=text,id=row["id"],month="2026-11",channel=row["agency"],topics=list(STRATEGIC))
        out.append(assess(rec,engine.predict))
    if engine.pairs != 6840: raise ValueError("inference reconciliation")
    (TMP/(mode+".json")).write_text(json.dumps(out))
    print("PAIRED_INFERENCE",mode,len(out),engine.pairs,flush=True)

def compare():
    from hub.market.semantic_market import aggregate
    rows = [json.loads((TMP/(k+".json")).read_text()) for k in ("title","combined")]
    def positive(row):
        return {k for k,v in row["strategic"].items() if v["status"]=="adherent_candidate"}
    def stats(items):
        ag=aggregate(items)
        return {k:ag[k] for k in ("general_status","general_subject_incidence","strategic_reference_status","strategic_candidate_incidence_status","strategic_by_theme","decision_reasons")}
    report = dict(title=stats(rows[0]),combined=stats(rows[1]))
    change=Counter()
    transitions=Counter()
    agencies=defaultdict(Counter)
    for a,b in zip(*rows,strict=True):
        if a["id"]!=b["id"] or a["channel"]!=b["channel"]:raise ValueError("paired identity mismatch")
        x,y=positive(a),positive(b)
        transitions[a["general"]["status"]+" to "+b["general"]["status"]]+=1
        for k in a["strategic"]:
            transitions["theme "+a["strategic"][k]["status"]+" to "+b["strategic"][k]["status"]]+=1
        values=dict(n=1,title_general=int(bool(a["general"]["topics"])),combined_general=int(bool(b["general"]["topics"])),
                    title_positive=int(bool(x)),combined_positive=int(bool(y)),new_positive=int(not x and bool(y)),
                    lost_positive=int(bool(x) and not y),added_themes=len(y-x),removed_themes=len(x-y),
                    general_changed=int(a["general"]!=b["general"]))
        change.update(values);agencies[a["channel"]].update(values)
    report.update(change=change,by_agency=agencies,transitions=transitions)
    (TMP/"paired-report.json").write_text(json.dumps(report,sort_keys=True))
    print("PAIRED_RESULTS",json.dumps(report,sort_keys=True),flush=True)

if __name__=="__main__":
    mode=sys.argv[1]
    if mode=="prepare":prepare()
    elif mode in ("title","combined"):classify(mode)
    elif mode=="report":compare()
    else:raise ValueError("unknown mode")
