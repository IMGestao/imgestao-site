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
    assert hashes == SILVER_HASHES and len(rows)==14203
    return rows,hashes
SILVER_HASHES = [
    "3a550d79cf36b8e72413ab7ac837d06c237c79ed05247db8ce5dff2a39031b8a",
    "5daaa6d04beb63324e735fc600aebf489354a076972bbaf77f07056eb8644dc1",
    "45e462453076d1c1e6387e8d09ac1ce83d262d192e56cef3d729de2ab509a538",
    "038486788f56a7d5ad00eb49e1e65d63117099e372fd20d12426771b1e861ad4",
    "0ca0c6ef34824c893d30f12d330221d7be9296d08170cc44b24bd870bb887043",
    "559e9a7fd63efa373ba227d89f3870bf758606aa3dee84046c2bb804d34f0073",
    "07295cad9beca28b80df392328dd6e6af5dee98f8d1dacae37fd25a31f6f5a8f",
]
PREVIOUS = {
    1: "e5cc50e1fcfc8807f42f2494c34ee5f7d9e9b98b922cfa4d764bf2ce128b9fe0",
    6: "b254e958590abb6c886bdc6ac75c0f811c2ce7c47ce5b674e1aa48c987f1d079",
    7: "b8e264db9073785e0e4855afe7466b1bf923f987e6ee7575a85fd199bccfec3e",
}
PREFIX = "gold/market/multi-agency/mmbert-week-v1/"
BLOCK_SIZE = 500
CHECKPOINT_SIZE = 250
PENDING_BLOCKS = {2: 5, 3: 5, 4: 6, 5: 5}
POLICY = "binary NLI candidate threshold .76 with contextual guards; not calibrated"
EVIDENCE = ("very_high","high","moderate","low","insufficient")
AGENCIES = {"ap","reuters","agencia_brasil","afp","efe","dpa"}

def packed(obj):
    return gzip.compress(json.dumps(obj,sort_keys=True,separators=(",",":")).encode(),mtime=0)

def unpacked(raw):
    return json.loads(gzip.decompress(raw))

def daily_key(day):
    return PREFIX + f"day-{day:02d}.json.gz"

def part_key(day, start):
    return PREFIX + f"checkpoints/day-{day:02d}/offset-{start:04d}.json.gz"

def subset_for(rows,day):
    return sorted((r for r in rows.values() if r["day"]==day),key=lambda r:r["url"])

def identity(r):
    return hashlib.sha256(r["url"].encode()).hexdigest()

def payload(day, hashes, rows, offset=None):
    model,rev=MODELS["mmbert"]
    obj=dict(schema=1,day=day,input_hashes=hashes,model=model,revision=rev,experimental=True,
             publishable=False,reference_labels_available=False,strategic_policy=POLICY,rows=rows)
    if offset is not None:
        obj.update(offset=offset,checkpoint_size=CHECKPOINT_SIZE)
    return obj

def validate(raw,day,hashes,expected,offset=None):
    obj=unpacked(raw)
    metadata=payload(day,hashes,[],offset)
    assert all(obj.get(k)==v for k,v in metadata.items() if k!="rows")
    out=obj["rows"]
    assert len(out)==len(expected)
    seen=set()
    for result,src in zip(out,expected,strict=True):
        assert result["id"]==identity(src) and result["url"]==src["url"]
        assert result["id"] not in seen
        seen.add(result["id"])
        assert result["agencies"]==src["agencies"] and set(result["agencies"]) <= AGENCIES
        assert result["category"] in TOPICS and result["evidence"] in EVIDENCE
        scores=result["category_scores"]
        assert len(scores)==17 and all(isinstance(s,(int,float)) and math.isfinite(s) and 0<=s<=1 for s in scores)
        assert set(result["strategic"])==set(STRATEGIC)
        for x in result["strategic"].values():
            assert x["status"] in ("candidate","review","not_candidate")
            assert isinstance(x["score"],(int,float)) and math.isfinite(x["score"]) and 0<=x["score"]<=1
    return out

def read_optional(store,key):
    try: return store.read(key)
    except Exception as exc:
        if getattr(exc,"response",{}).get("ResponseMetadata",{}).get("HTTPStatusCode")!=404: raise
        return None

def read_daily(store,day,hashes,subset):
    raw=read_optional(store,daily_key(day))
    if day in PREVIOUS:
        assert raw is not None and sha(raw)==PREVIOUS[day]
    if raw is not None: validate(raw,day,hashes,subset)
    return raw

def checkpoint_offsets(size,block):
    assert 0 <= block and block*BLOCK_SIZE < size
    return range(block*BLOCK_SIZE,min((block+1)*BLOCK_SIZE,size),CHECKPOINT_SIZE)

def load_model():
    import torch
    from huggingface_hub import snapshot_download
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    torch.set_num_threads(min(4,len(os.sched_getaffinity(0))))
    torch.set_num_interop_threads(1)
    model,rev=MODELS["mmbert"]
    path=snapshot_download(model,revision=rev,allow_patterns=["*.json","*.safetensors","*.model","*.txt"],ignore_patterns=["onnx/*","*.bin"])
    tok=AutoTokenizer.from_pretrained(path,local_files_only=True,trust_remote_code=False)
    net=AutoModelForSequenceClassification.from_pretrained(path,local_files_only=True,trust_remote_code=False,use_safetensors=True).eval()
    entail=net.config.label2id["entailment"]
    hypotheses=["This news article is about "+c+"." for c in TOPICS]+["This news article substantively concerns "+c+"." for c in STRATEGIC.values()]
    return torch,tok,net,entail,hypotheses

def classify(subset,day,engine):
    torch,tok,net,entail,hypotheses=engine
    out=[]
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
            out.append(dict(id=hashlib.sha256(r["url"].encode()).hexdigest(),url=r["url"],agencies=r["agencies"],category=category,evidence=level,category_scores=[round(s,6) for s in g],strategic=decisions))
            if len(out)%100==0: print("WEEK_GOLD_PROGRESS",day,len(out),flush=True)
    return out

def run_block(store,rows,hashes,day,block):
    assert day in PENDING_BLOCKS and 0<=block<PENDING_BLOCKS[day]
    subset=subset_for(rows,day)
    assert math.ceil(len(subset)/BLOCK_SIZE)==PENDING_BLOCKS[day]
    if read_daily(store,day,hashes,subset) is not None:
        print("WEEK_GOLD_DAY_REUSED",day,len(subset),flush=True); return
    engine=None
    for offset in checkpoint_offsets(len(subset),block):
        expected=subset[offset:offset+CHECKPOINT_SIZE]
        key=part_key(day,offset)
        old=read_optional(store,key)
        if old is not None:
            validate(old,day,hashes,expected,offset)
            print("WEEK_GOLD_CHECKPOINT_REUSED",day,offset,len(expected),sha(old),flush=True)
            continue
        if engine is None: engine=load_model()
        result=classify(expected,day,engine)
        raw=packed(payload(day,hashes,result,offset))
        validate(raw,day,hashes,expected,offset)
        create_verified(store,key,raw)
        print("WEEK_GOLD_CHECKPOINT_VERIFIED",day,offset,len(result),sha(raw),flush=True)

def gather_day(store,rows,hashes,day):
    subset=subset_for(rows,day)
    raw=read_daily(store,day,hashes,subset)
    if raw is None:
        assert day in PENDING_BLOCKS
        out=[]
        for offset in range(0,len(subset),CHECKPOINT_SIZE):
            part=store.read(part_key(day,offset))
            out.extend(validate(part,day,hashes,subset[offset:offset+CHECKPOINT_SIZE],offset))
        raw=packed(payload(day,hashes,out))
        validate(raw,day,hashes,subset)
        create_verified(store,daily_key(day),raw)
    result=validate(raw,day,hashes,subset)
    print("WEEK_GOLD_DAY_VERIFIED",day,len(result),sha(raw),flush=True)
    return result,sha(raw)

def sensitivity(result,src,counts,samples,day):
    title=clean(src["title"]); desc=clean(src["description"])
    premise=title+(" "+desc if desc.casefold()!=title.casefold() else "")
    for topic,decision in result["strategic"].items():
        score=decision["score"]; rule=context_rule(premise,topic)
        c=counts[topic]
        c[decision["status"]]+=1
        c["guard_"+rule]+=1
        for threshold in (.30,.40,.50,.60,.70,.76,.80):
            if score>=threshold:
                c[f"raw_ge_{threshold:.2f}"]+=1
                if rule in ("specific","neutral"): c[f"context_ge_{threshold:.2f}"]+=1
        # Deterministic stratified review pool, not ground truth; no text or URL duplicated.
        band="candidate" if decision["status"]=="candidate" else (
            "near_threshold" if score>=.60 else "medium" if score>=.40 else "low")
        rank=hashlib.sha256((topic+result["id"]).encode()).hexdigest()
        pool=samples.setdefault((topic,band),[])
        pool.append((rank,dict(id=result["id"],day=day,topic=topic,band=band,score=score,
                               model_status=decision["status"],context_rule=rule,reference_label=None)))
        pool.sort(key=lambda x:x[0])
        del pool[6:]

def consolidate(store,rows,hashes):
    cats=Counter(); evidence=Counter(); agencies=Counter(); by_agency={a:Counter() for a in sorted(AGENCIES)}
    strategic={t:Counter() for t in STRATEGIC}; samples={}; seen=set(); daily=[]
    for day in range(1,8):
        result,digest=gather_day(store,rows,hashes,day)
        dc=Counter(); de=Counter()
        for r in result:
            assert r["id"] not in seen
            seen.add(r["id"])
            cats[r["category"]]+=1; dc[r["category"]]+=1
            evidence[r["evidence"]]+=1; de[r["evidence"]]+=1
            for a in r["agencies"]:
                agencies[a]+=1; by_agency[a][r["category"]]+=1
            sensitivity(r,rows[r["url"]],strategic,samples,day)
        daily.append(dict(day=day,total=len(result),sha256=digest,categories=dc,evidence=de))
    assert len(seen)==len(rows)==14203 and sum(cats.values())==sum(evidence.values())==len(seen)
    assert all(sum(c[s] for s in ("candidate","review","not_candidate"))==len(seen) for c in strategic.values())
    model,rev=MODELS["mmbert"]
    report=dict(schema=1,period=["2026-11-01","2026-11-07"],total=len(seen),pairs=len(seen)*36,
                model=model,revision=rev,input_hashes=hashes,daily=daily,categories=cats,evidence=evidence,
                agencies=agencies,agency_categories=by_agency,strategic=strategic,strategic_policy=POLICY,
                experimental=True,publishable=False,reference_labels_available=False,
                notes=["Agency memberships may overlap; total is unique URLs.",
                       "Threshold sensitivity uses rounded stored scores, not calibrated probabilities or accuracy.",
                       "Reference labels are required before changing policy."])
    review=dict(schema=1,period=report["period"],input_hashes=hashes,model=model,revision=rev,
                sample_method="up to six deterministic hashed IDs per theme and score band; not representative",
                reference_labels_available=False,publishable=False,
                rows=[x[1] for _,pool in sorted(samples.items()) for x in pool])
    raw=packed(report); review_raw=packed(review)
    create_verified(store,PREFIX+"weekly-summary.json.gz",raw)
    create_verified(store,PREFIX+"strategic-review-sample.json.gz",review_raw)
    print("WEEK_GOLD_CONSOLIDATED",json.dumps(dict(total=len(seen),pairs=len(seen)*36,
          categories=cats,evidence=evidence,agencies=agencies,
          candidates={t:c["candidate"] for t,c in strategic.items()},
          review_rows=len(review["rows"]),summary_sha256=sha(raw),sample_sha256=sha(review_raw))),flush=True)

def preflight(store,rows,hashes):
    sizes={}
    for day in range(1,8):
        subset=subset_for(rows,day)
        sizes[day]=len(subset)
        if day in PREVIOUS:
            raw=read_daily(store,day,hashes,subset)
            print("WEEK_GOLD_PREVIOUS_VERIFIED",day,len(subset),sha(raw),flush=True)
        else:
            assert math.ceil(len(subset)/BLOCK_SIZE)==PENDING_BLOCKS[day]
    assert sum(sizes[d] for d in PREVIOUS)==4778
    assert sum(sizes[d] for d in PENDING_BLOCKS)==9425
    print("WEEK_GOLD_RESUME_PREFLIGHT",json.dumps(sizes),flush=True)

def main():
    store=build_store(); assert_ready(store)
    rows,hashes=read_week(store)
    if os.environ.get("WEEK_PREFLIGHT")=="yes": preflight(store,rows,hashes)
    elif os.environ.get("WEEK_CONSOLIDATE")=="yes": consolidate(store,rows,hashes)
    else: run_block(store,rows,hashes,int(os.environ["WEEK_SHARD"]),int(os.environ["WEEK_BLOCK"]))

if __name__=="__main__":
    try: main()
    except Exception as exc:
        import traceback
        print("WEEK_GOLD_BLOCKED",type(exc).__name__,[(f.name,f.lineno) for f in traceback.extract_tb(exc.__traceback__) if f.filename.endswith("agency_week_gold.py")],flush=True)
        raise SystemExit(1) from None
