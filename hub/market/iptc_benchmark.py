"""Experimental paired root-topic benchmark; aggregate output only."""
import hashlib
import json
import math
import os
import time
from collections import Counter
from pathlib import Path

TOPICS = ("arts, culture, entertainment and media", "crime, law and justice",
"disaster, accident and emergency incident", "economy, business and finance",
"education", "environment", "health", "human interest", "labour",
"lifestyle and leisure", "politics", "religion", "science and technology",
"society", "sport", "conflict, war and peace", "weather")
MODELS = {
"mmbert": ("Horizon-Labs/multilingual-zeroshot-small", "28655c812783e97b1221970d037aea1d1addd980"),
"mdeberta": ("MoritzLaurer/mDeBERTa-v3-base-mnli-xnli", "e81df37a43831f49262ce562447d2dc4ca6cd54a")}
EXPECTED = "3d97ee885605b2551645412067434c6ea9260d82cc22b998bc687325c5546b7b"

def choose(scores, threshold=.80, margin=.15):
    if len(scores)!=17 or any(not math.isfinite(s) or not 0<=s<=1 for s in scores):
        raise ValueError("invalid scores")
    order=sorted(range(17),key=lambda i:scores[i],reverse=True)
    a,b=order[:2]
    return TOPICS[a] if scores[a]>=threshold and scores[a]-scores[b]>=margin else "unclassified"

def main():
    import torch
    from huggingface_hub import snapshot_download
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    tmp=Path(os.environ["RUNNER_TEMP"])
    raw=(tmp/"paired-input.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=EXPECTED: raise ValueError("cohort hash mismatch")
    rows=json.loads(raw)
    assert len(rows)==len({r["id"] for r in rows})==180
    assert sorted(Counter(r["agency"] for r in rows).values())==[30]*6
    available = len(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else (os.cpu_count() or 1)
    threads = min(4, available)
    torch.set_num_threads(threads)
    torch.set_num_interop_threads(1)
    batch_size = 17
    print('IPTC_CPU_CONFIG', threads, available, batch_size, flush=True)
    report=dict(sample_sha256=EXPECTED, sample_size=180, taxonomy="IPTC Media Topics root labels (experimental English projection)", threshold=.8, margin=.15, publishable=False, reference_labels_available=False, cpu_threads=threads, available_cpus=available, batch_size=batch_size, scenarios={}, comparisons={})
    calibration = os.environ.get('IPTC_CALIBRATION') == '1'
    policies = {'baseline':(.80,.15),'conservative':(.70,.10),'moderate':(.60,.05),'exploratory':(.50,.05),'top1':(0,0)}
    report['calibration'] = {}
    assignments={}
    for key,(model,rev) in MODELS.items():
        if calibration and key != 'mmbert': continue
        path=snapshot_download(model,revision=rev,allow_patterns=["*.json","*.safetensors","*.model","*.txt"],ignore_patterns=["onnx/*","*.bin"])
        tok=AutoTokenizer.from_pretrained(path,local_files_only=True,trust_remote_code=False)
        net=AutoModelForSequenceClassification.from_pretrained(path,local_files_only=True,trust_remote_code=False,use_safetensors=True).eval()
        labels={str(k).lower():v for k,v in net.config.label2id.items()}
        entail=labels["entailment"]
        for mode in ("title","combined"):
            start=time.monotonic()
            counts=Counter()
            agencies={a:Counter() for a in sorted({r["agency"] for r in rows})}
            assigned=[]
            vectors=[]
            with torch.inference_mode():
                for r in rows:
                    premise=r["title"]
                    if mode=="combined" and r["desc"].casefold()!=premise.casefold(): premise+=" "+r["desc"]
                    scores=[]
                    for i in range(0,17,batch_size):
                        topics=TOPICS[i:i+batch_size]
                        batch=tok([premise]*len(topics),["This news article is about "+c+"." for c in topics],padding=True,truncation=True,max_length=512,return_tensors="pt")
                        scores.extend(net(**batch).logits.softmax(-1)[:,entail].tolist())
                    vectors.append(scores)
                    label=choose(scores)
                    assigned.append(label)
                    counts[label]+=1
                    agencies[r["agency"]][label]+=1
            assert sum(counts.values())==180 and all(sum(c.values())==30 for c in agencies.values())
            name=key+"_"+mode
            assignments[name]=assigned
            if calibration:
                results={}
                for policy,(threshold,margin) in policies.items():
                    labels_policy=[choose(s,threshold,margin) for s in vectors]
                    counts_policy=Counter(labels_policy)
                    by_agency={a:Counter() for a in agencies}
                    for row,label in zip(rows,labels_policy,strict=True): by_agency[row["agency"]][label]+=1
                    assert sum(counts_policy.values())==180 and all(sum(v.values())==30 for v in by_agency.values())
                    results[policy]=dict(threshold=threshold,margin=margin,counts=counts_policy,by_agency=by_agency,coverage=(180-counts_policy["unclassified"])/180,changed_from_baseline=sum(a!=b for a,b in zip(assigned,labels_policy,strict=True)))
                    assignments[name+"_"+policy]=labels_policy
                report["calibration"][name]=results
                report.setdefault("score_diagnostics",{})[name]=dict(top_score_histogram=Counter(str(min(9,int(max(s)*10))) for s in vectors),margin_histogram=Counter(str(min(9,int((sorted(s)[-1]-sorted(s)[-2])*10))) for s in vectors))
            report["scenarios"][name]=dict(model=model,revision=rev,counts={k:counts[k] for k in (*TOPICS,"unclassified")},by_agency=agencies,pairs=3060,seconds=round(time.monotonic()-start,2))
            print("IPTC_SCENARIO_COMPLETE",name,180,3060,report["scenarios"][name]["seconds"],flush=True)
        del net,tok
    for a,b in (("mmbert_title","mmbert_combined"),("mdeberta_title","mdeberta_combined"),("mmbert_combined","mdeberta_combined"),("mmbert_title","mdeberta_title")):
        if a not in assignments or b not in assignments: continue
        report["comparisons"][a+"__"+b]=dict(agreement=sum(x==y for x,y in zip(assignments[a],assignments[b],strict=True)),transitions=dict(Counter(x+" -> "+y for x,y in zip(assignments[a],assignments[b],strict=True))))
    if calibration:
        for policy in policies:
            a,b=assignments["mmbert_title_"+policy],assignments["mmbert_combined_"+policy]
            report["comparisons"][policy]=dict(agreement=sum(x==y for x,y in zip(a,b,strict=True)),transitions=Counter(x+" -> "+y for x,y in zip(a,b,strict=True)))
        report["selection_status"]="exploratory_only_no_independent_reference"
    assert sum(s["pairs"] for s in report["scenarios"].values())==(6120 if calibration else 12240)
    if calibration:
        levels=("baseline","conservative","moderate","exploratory","top1")
        source=report["calibration"]["mmbert_combined"]
        cells=[]
        for agency in sorted(source["top1"]["by_agency"]):
            for topic in TOPICS:
                previous=0
                for level in levels:
                    count=source[level]["by_agency"][agency].get(topic,0)
                    assert count>=previous
                    if count>previous:
                        cells.append(dict(agency=agency,category=topic,evidence=level,count=count-previous))
                    previous=count
        assert sum(c["count"] for c in cells)==180
        assert all(sum(c["count"] for c in cells if c["agency"]==a)==30 for a in source["top1"]["by_agency"])
        gold=dict(schema=1,sample_sha256=EXPECTED,period="2026-11-01",total=180,model=MODELS["mmbert"][0],revision=MODELS["mmbert"][1],experimental=True,reference_labels_available=False,taxonomy=report["taxonomy"],cells=cells)
        (tmp/"iptc-gold.json").write_text(json.dumps(gold,sort_keys=True,separators=(",",":")))
    (tmp/"iptc-benchmark.json").write_text(json.dumps(report,sort_keys=True))
    print("IPTC_BENCHMARK_COMPLETE",360 if calibration else 720,6120 if calibration else 12240,flush=True)

if __name__=="__main__":
    main()
