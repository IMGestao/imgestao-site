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

def choose(scores):
    if len(scores)!=17 or any(not math.isfinite(s) or not 0<=s<=1 for s in scores):
        raise ValueError("invalid scores")
    order=sorted(range(17),key=lambda i:scores[i],reverse=True)
    a,b=order[:2]
    return TOPICS[a] if scores[a]>=.80 and scores[a]-scores[b]>=.15 else "unclassified"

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
    assignments={}
    for key,(model,rev) in MODELS.items():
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
            with torch.inference_mode():
                for r in rows:
                    premise=r["title"]
                    if mode=="combined" and r["desc"].casefold()!=premise.casefold(): premise+=" "+r["desc"]
                    scores=[]
                    for i in range(0,17,batch_size):
                        topics=TOPICS[i:i+batch_size]
                        batch=tok([premise]*len(topics),["This news article is about "+c+"." for c in topics],padding=True,truncation=True,max_length=512,return_tensors="pt")
                        scores.extend(net(**batch).logits.softmax(-1)[:,entail].tolist())
                    label=choose(scores)
                    assigned.append(label)
                    counts[label]+=1
                    agencies[r["agency"]][label]+=1
            assert sum(counts.values())==180 and all(sum(c.values())==30 for c in agencies.values())
            name=key+"_"+mode
            assignments[name]=assigned
            report["scenarios"][name]=dict(model=model,revision=rev,counts={k:counts[k] for k in (*TOPICS,"unclassified")},by_agency=agencies,pairs=3060,seconds=round(time.monotonic()-start,2))
            print("IPTC_SCENARIO_COMPLETE",name,180,3060,report["scenarios"][name]["seconds"],flush=True)
        del net,tok
    for a,b in (("mmbert_title","mmbert_combined"),("mdeberta_title","mdeberta_combined"),("mmbert_combined","mdeberta_combined"),("mmbert_title","mdeberta_title")):
        report["comparisons"][a+"__"+b]=dict(agreement=sum(x==y for x,y in zip(assignments[a],assignments[b],strict=True)),transitions=dict(Counter(x+" -> "+y for x,y in zip(assignments[a],assignments[b],strict=True))))
    assert sum(s["pairs"] for s in report["scenarios"].values())==12240
    (tmp/"iptc-benchmark.json").write_text(json.dumps(report,sort_keys=True))
    print("IPTC_BENCHMARK_COMPLETE",720,12240,flush=True)

if __name__=="__main__":
    main()
