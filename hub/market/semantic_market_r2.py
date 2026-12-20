"""Bounded local NLI inference for reconciled AFP titles, no remote inference."""
import argparse
import gzip
import json
import os
import time
from pathlib import Path
from hub.market.semantic_market import VERSION,POLICY,GENERAL,STRATEGIC,assess,aggregate,benchmark
from hub.market.hf_benchmark import MODEL,REVISION
from hub.market.r2_market_cutover import build_store,create_verified,sha
from hub.market.afp_references_r2 import optional_read

SOURCE="gold/market/afp/display-references-v4.json"
SOURCE_SHA="507d057d275251f545df969df2c2c0ed4fceca300bceeec1d30456b3caf462e1"
OUT="silver/market/afp/contextual-nli-v1.json.gz"
BASELINE="silver/market/afp/contextual-rule-audit-v1.json.gz"
FIXTURE=Path(__file__).resolve().parent/"semantic-afp-review-v1.json"
MAX_TITLES=336
MAX_PAIRS=7500
MAX_SECONDS=1100

def download(path):
    from huggingface_hub import snapshot_download
    snapshot_download(MODEL,revision=REVISION,local_dir=str(path),
        allow_patterns=["config.json","model.safetensors","spm.model","tokenizer_config.json","special_tokens_map.json","added_tokens.json"])
    if not (path/"model.safetensors").is_file():raise ValueError("missing safetensors")

class LocalNLI:
    def __init__(self,model_path):
        os.environ["HF_HUB_OFFLINE"]="1"
        os.environ["TRANSFORMERS_OFFLINE"]="1"
        from transformers import AutoModelForSequenceClassification,AutoTokenizer
        import torch
        self.torch=torch
        torch.set_num_threads(min(4,os.cpu_count() or 2))
        torch.set_num_interop_threads(1)
        self.tokenizer=AutoTokenizer.from_pretrained(str(model_path),local_files_only=True,trust_remote_code=False)
        self.model=AutoModelForSequenceClassification.from_pretrained(str(model_path),local_files_only=True,trust_remote_code=False,use_safetensors=True)
        self.model.eval()
        self.labels={str(k).lower():int(v) for k,v in self.model.config.label2id.items()}
        if set(self.labels)!={"entailment","contradiction","neutral"}:raise ValueError("unexpected NLI labels")
        self.pairs=0
        self.deadline=time.monotonic()+MAX_SECONDS
    def predict(self,title,hypotheses,template):
        keys=list(hypotheses)
        if self.pairs+len(keys)>MAX_PAIRS or time.monotonic()>self.deadline:raise RuntimeError("inference budget exceeded")
        self.pairs+=len(keys)
        tokens=self.tokenizer([title]*len(keys),[template.format(hypotheses[k]) for k in keys],
                              truncation=True,max_length=160,padding=True,return_tensors="pt")
        with self.torch.inference_mode():
            values=self.torch.softmax(self.model(**tokens).logits,dim=-1).tolist()
        return {k:{label:s[index] for label,index in self.labels.items()} for k,s in zip(keys,values)}

def read_source(store):
    data=store.read(SOURCE)
    if sha(data)!=SOURCE_SHA:raise ValueError("source hash mismatch")
    payload=json.loads(data)
    refs=payload["references"]
    if payload["status"]!="ready" or payload["complete"] is not True or len(refs)!=499 or len({r["id"] for r in refs})!=499 or sum(bool(r.get("title")) for r in refs)!=MAX_TITLES:
        raise ValueError("source reconciliation")
    fixture=json.loads(FIXTURE.read_text(encoding="utf-8"))
    if fixture["edition_sha256"]!=SOURCE_SHA:raise ValueError("benchmark edition mismatch")
    return refs,fixture

def project(store,model_path,*,rules_only=False):
    refs,fixture=read_source(store)
    key=BASELINE if rules_only else OUT
    existing=optional_read(store,key)
    mode="context_rules_only" if rules_only else "local_multilingual_nli"
    if existing is not None:
        saved=json.loads(gzip.decompress(existing))
        if saved["report"]["source_sha256"]!=SOURCE_SHA or saved["report"]["method"]!=VERSION or saved["report"]["mode"]!=mode:
            raise ValueError("existing result mismatch")
        if aggregate(saved["records"])!=saved["report"]["aggregate"]:raise ValueError("existing aggregation mismatch")
        return saved["report"],len(existing),sha(existing)
    predictor=None if rules_only else LocalNLI(model_path)
    results=[]
    for i,r in enumerate(refs,1):
        results.append(assess(r,None if rules_only else predictor.predict))
        if i%100==0:print("MARKET_CONTEXTUAL_PROGRESS",i,"of",len(refs),flush=True)
    report={"method":VERSION,"mode":mode,"model":None if rules_only else MODEL,"model_revision":None if rules_only else REVISION,
            "source_sha256":SOURCE_SHA,"policy":POLICY,"aggregate":aggregate(results),"benchmark":benchmark(results,fixture),
            "inference_pairs":0 if rules_only else predictor.pairs,"source_observed_urls":102649,"source_candidate_references":499,
            "classified_full_corpus":False,"publishable":False,"human_validated":False,"bigquery_queries":0,"article_bodies_persisted":0,
            "limitations":["Original candidate topics only; no measurement of recall across unselected URLs.","163 missing titles are not rejected.",
                "AI-assisted preliminary reference judgments, not independent human gold.","Headline metadata only, no article body."]}
    # Per-reference IDs and categorical assignments only, no URLs, titles, or article content.
    compressed=gzip.compress(json.dumps({"report":report,"records":results},ensure_ascii=False,sort_keys=True,separators=(",",":")).encode(),mtime=0)
    create_verified(store,key,compressed)
    return report,len(compressed),sha(compressed)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir",type=Path,required=True)
    parser.add_argument("--download",action="store_true")
    parser.add_argument("--rules-only",action="store_true")
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    if args.download:
        download(args.model_dir)
        print("MARKET_NLI_MODEL_SNAPSHOT_READY",MODEL,REVISION,flush=True);return
    if not args.output:parser.error("output required")
    try:
        report,size,digest=project(build_store(),args.model_dir,rules_only=args.rules_only)
        args.output.write_text(json.dumps(report,ensure_ascii=False,sort_keys=True),encoding="utf-8")
        a,b=report["aggregate"],report["benchmark"]
        print("MARKET_CONTEXTUAL_VERIFIED",json.dumps({"mode":report["mode"],"references":a["references"],"general_status":a["general_status"],
           "strategic_reference_status":a["strategic_reference_status"],"strategic_candidate_incidence_status":a["strategic_candidate_incidence_status"],
           "reasons":a["decision_reasons"],"benchmark":b["strategic"],"benchmark_general":b["general"],"pairs":report["inference_pairs"],"bytes":size,"sha256":digest},ensure_ascii=True),flush=True)
    except Exception as exc:
        print("MARKET_CONTEXTUAL_BLOCKED",type(exc).__name__,flush=True)
        raise SystemExit(1) from None

if __name__=="__main__":
    main()
