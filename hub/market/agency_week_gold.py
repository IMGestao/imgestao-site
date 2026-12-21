"""Private weekly mmBERT classification; deterministic URL ownership and daily checkpoints."""
import os, json, gzip, hashlib, math, time
from collections import Counter
from hub.market.iptc_benchmark import TOPICS, MODELS, choose
from hub.market.r2_market_cutover import build_store, assert_ready, create_verified, sha
import html, re, unicodedata
STRATEGIC = dict(zip((f"TOP-{i:03}" for i in range(1,20)),(
    "business strategy, corporate competitive positioning and choices about creating organizational value",
    "strategic planning of an organization, long-term objectives, priorities and roadmaps",
    "operational efficiency in organizations, waste reduction and optimizing business operations",
    "organizational or labour productivity, output relative to resources or workforce performance",
    "execution or implementation of organizational strategy, strategic initiatives and accountable outcomes",
    "management and prioritization of organizational project or investment portfolios",
    "corporate governance, organizational boards, oversight, accountability or decision rights",
    "data governance, stewardship, data quality, access and accountable data management",
    "structured identification, assessment and mitigation of organizational or enterprise risks",
    "leadership development, managing and motivating people, executive or organizational leadership; not sports standings or election leads",
    "business process management, process modelling, design and improvement of organizational workflows",
    "organizational regulatory compliance, compliance controls, integrity programs or regulatory obligations",
    "artificial intelligence systems, machine learning, generative AI, AI products, applications, development or impacts",
    "digital transformation of organizations, redesigning business operations and practices using digital technology",
    "autonomous AI agents, their development, behaviour, deployment or use to accomplish tasks",
    "automation of tasks, workflows, industrial processes or robotic systems doing work",
    "technological, product, business or organizational innovation, development or adoption of new solutions",
    "organizational change management, employee adoption and sustaining new organizational ways of working",
    "process mining using event logs, process discovery, conformance checking or analysis of actual workflows",
)))
AMBIGUOUS={"TOP-010","TOP-012","TOP-016"}
SPORT=("football","soccer","premier league","championship","championnat","campeonato","liga","ligue","bundesliga","serie a","football club","futebol","futbol","fútbol","rodada","goleia","vence","empata","match","league","tournament")
POLITICAL=("eleicao","eleicoes","eleccion","elecciones","election","elections","apuração de votos","apuracao de votos","votos","vote count","coalition talks","parliament","parlamento","party leadership","leadership contest","fatah","pm s office","presidencia","presidency","gabinete","party chief","head of state","political party","government coalition","governo","government","president of","presidente de","tehran","prime minister")
ORG_LEAD=("executive leadership","leadership development","leadership training","teach leadership","leadership skills","organizational leadership","organisational leadership","business leadership","lideranca empresarial","lideranca organizacional","formacao de lideres","gestao de pessoas","gestao de equipes","liderazgo empresarial","liderazgo organizacional","formation des dirigeants","leadership organisationnel","fuhrungskrafteentwicklung","leadership aziendale")
COMPLIANCE=("regulatory compliance","corporate compliance","compliance management","compliance program","compliance controls","cumprimento normativo","conformidade regulatoria","programa de integridade","controles internos","cumplimiento regulatorio","conformite reglementaire","regulatorische compliance","conformita normativa")
CORRUPTION=("anti corruption","anticorruption","anticorrupcao","anticorrupcion","anti corruption agency","corruption investigation","corruption probe","corruption drive")
AUTOMATION=("automation","automacao","automatizacion","automatisation","automatisierung","automazione","robotic process automation","industrial robots","industrial robotics","factory robots","robots automate","robotica industrial")
def clean(title):
    if not isinstance(title,str):return ""
    return " ".join(html.unescape(title).split())
def normalized(title):
    text="".join(c for c in unicodedata.normalize("NFKD",clean(title).casefold()) if not unicodedata.combining(c))
    return " "+re.sub(r"[^\w]+"," ",text).strip()+" "
def has(text,terms):
    return any(normalized(t) in text for t in terms)
def context_rule(title,topic):
    t=normalized(title)
    if topic=="TOP-010":
        if has(t,ORG_LEAD):return "specific"
        if has(t,SPORT):return "sports_standings_or_competition"
        if has(t,POLITICAL):return "political_position_or_election"
        return "ambiguous"
    if topic=="TOP-012":
        if has(t,COMPLIANCE):return "specific"
        if has(t,CORRUPTION) and has(t,POLITICAL):return "public_corruption_case_without_compliance_evidence"
        return "ambiguous"
    if topic=="TOP-016":
        return "specific" if has(t,AUTOMATION) else "ambiguous"
    return "neutral"

def read_week(store):
    rows={}
    hashes=[]
    for day in range(1,8):
        raw=store.read(f"silver/market/multi-agency/202611{day:02d}-v1.json.gz")
        hashes.append(sha(raw))
        data=json.loads(gzip.decompress(raw))
        assert data["day"]==f"2026-11-{day:02d}"
        for r in data["rows"]:
            u=r["url"]
            if u not in rows: rows[u]=dict(r,day=day)
            else:
                old=rows[u]
                old["agencies"]=sorted(set(old["agencies"]+r["agencies"]))
                if len(r["title"])+len(r["description"])>len(old["title"])+len(old["description"]):
                    old.update(title=r["title"],description=r["description"])
    assert len(rows)==14203
    return rows,hashes
def main():
    import torch
    from huggingface_hub import snapshot_download
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    day=int(os.environ["WEEK_SHARD"])
    assert 1<=day<=7
    store=build_store(); assert_ready(store)
    rows,hashes=read_week(store)
    subset=sorted((r for r in rows.values() if r["day"]==day),key=lambda r:r["url"])
    key=f"gold/market/multi-agency/mmbert-week-v1/day-{day:02d}.json.gz"
    try: raw=store.read(key)
    except Exception as exc:
        if getattr(exc,"response",{}).get("ResponseMetadata",{}).get("HTTPStatusCode")!=404: raise
    else:
        obj=json.loads(gzip.decompress(raw))
        assert obj["input_hashes"]==hashes and obj["day"]==day and len(obj["rows"])==len(subset)
        print("WEEK_GOLD_EXISTING",day,len(subset),sha(raw),flush=True); return
    torch.set_num_threads(min(4,len(os.sched_getaffinity(0))))
    torch.set_num_interop_threads(1)
    model,rev=MODELS["mmbert"]
    path=snapshot_download(model,revision=rev,allow_patterns=["*.json","*.safetensors","*.model","*.txt"],ignore_patterns=["onnx/*","*.bin"])
    tok=AutoTokenizer.from_pretrained(path,local_files_only=True,trust_remote_code=False)
    net=AutoModelForSequenceClassification.from_pretrained(path,local_files_only=True,trust_remote_code=False,use_safetensors=True).eval()
    entail=net.config.label2id["entailment"]
    hypotheses=["This news article is about "+c+"." for c in TOPICS]+["This news article substantively concerns "+c+"." for c in STRATEGIC.values()]
    out=[]; counts=Counter(); themes=Counter(); evidence=Counter()
    start=time.monotonic()
    with torch.inference_mode():
        for r in subset:
            title=clean(r["title"]); desc=clean(r["description"])
            premise=title+(" "+desc if desc.casefold()!=title.casefold() else "")
            scores=[]
            for i in range(0,36,18):
                h=hypotheses[i:i+18]
                batch=tok([premise]*len(h),h,padding=True,truncation=True,max_length=512,return_tensors="pt")
                scores.extend(net(**batch).logits.softmax(-1)[:,entail].tolist())
            assert len(scores)==36 and all(math.isfinite(s) and 0<=s<=1 for s in scores)
            g=scores[:17]; category=choose(g,0,0)
            level=next((name for name,t,m in [("very_high",.8,.15),("high",.7,.1),("moderate",.6,.05),("low",.5,.05)] if choose(g,t,m)!="unclassified"),"insufficient")
            decisions={}
            for topic,s in zip(STRATEGIC,scores[17:],strict=True):
                rule=context_rule(premise,topic)
                status="candidate" if s>=.76 and rule in ("specific","neutral") else "review" if s>=.5 and rule in ("specific","neutral","ambiguous") else "not_candidate"
                decisions[topic]={"score":round(s,6),"status":status}
                if status=="candidate": themes[topic]+=1
            counts[category]+=1; evidence[level]+=1
            out.append(dict(id=hashlib.sha256(r["url"].encode()).hexdigest(),url=r["url"],agencies=r["agencies"],category=category,evidence=level,category_scores=[round(s,6) for s in g],strategic=decisions))
            if len(out)%250==0: print("WEEK_GOLD_PROGRESS",day,len(out),flush=True)
    assert len(out)==len(subset)==len({r["id"] for r in out})
    obj=dict(schema=1,day=day,input_hashes=hashes,model=model,revision=rev,experimental=True,publishable=False,reference_labels_available=False,strategic_policy="binary NLI candidate threshold .76 with contextual guards; not calibrated",rows=out)
    raw=gzip.compress(json.dumps(obj,sort_keys=True,separators=(",",":")).encode(),mtime=0)
    create_verified(store,key,raw)
    print("WEEK_GOLD_VERIFIED",json.dumps(dict(day=day,total=len(out),categories=counts,evidence=evidence,themes=themes,pairs=len(out)*36,seconds=round(time.monotonic()-start,2),sha256=sha(raw))),flush=True)
if __name__=="__main__":
    try: main()
    except Exception as exc:
        import traceback
        print("WEEK_GOLD_BLOCKED",type(exc).__name__,[(f.name,f.lineno) for f in traceback.extract_tb(exc.__traceback__) if f.filename.endswith("agency_week_gold.py")],flush=True)
        raise SystemExit(1) from None
