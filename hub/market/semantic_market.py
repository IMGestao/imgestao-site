"""Independent general subject and strategic contextual assessment of news titles.

Lexical matches are immutable candidates. Model decisions are provisional,
not human approval. No remote inference, full text, agency or geography inference.
"""
import html
import math
import re
import unicodedata
from collections import Counter
from hub.market.topic_discovery import CATALOG

VERSION="market-contextual-nli-v1"
GENERAL = {
    "humanas/politica":"government, elections, diplomacy, public policy or political institutions",
    "humanas/economia":"business, companies, markets, economic activity, finance or employment",
    "humanas/sociedade":"society, culture, communities, social issues or human behaviour",
    "humanas/esportes":"sports games, athletes, teams, championships or athletic competition",
    "humanas/educacao":"education, teaching, schools, universities or learning",
    "humanas/filosofia":"philosophy, ethical reasoning or philosophical ideas",
    "exatas/tecnologia":"digital technologies, technology products, artificial intelligence or technological innovation",
    "exatas/engenharia":"engineering, industrial systems, manufacturing, robotics or infrastructure",
    "exatas/energia":"energy production, electricity, fuels or energy technology",
    "exatas/astronomia":"astronomy, space science or astrophysics",
    "exatas/fisica":"physics, physical phenomena or experimental physics",
    "exatas/matematica":"mathematics, statistics or mathematical research",
    "exatas/computacao":"computer science, computing algorithms, software systems or AI research",
    "biologicas/saude":"medicine, public health, diseases, hospitals or healthcare",
    "biologicas/biologia":"biology, organisms, ecology or biological science",
    "biologicas/ambiente":"environment, climate, conservation or natural resources",
    "biologicas/neurociencia":"neuroscience, brain research or nervous system science",
    "biologicas/oncologia":"cancer, tumours, oncology or cancer treatment",
    "biologicas/genomica":"genetics, genomes, genetic sequencing or genomics",
}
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
if set(GENERAL)!={n["id"] for n in CATALOG["nodes"] if n["parent"] is not None}:
    raise ValueError("general taxonomy changed; review semantic mapping")
POLICY={"strategic_entailment_min":0.76,"strategic_contradiction_min":0.80,"strategic_entailment_max_for_rejection":0.12,
        "general_entailment_min":0.55,"general_margin":0.10,"general_multilabel_min":0.60}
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
def score_ok(value):
    if not isinstance(value,dict) or set(value)!={"entailment","contradiction","neutral"}:
        raise ValueError("invalid NLI score")
    if any(type(v) not in (float,int) or not math.isfinite(v) or not 0<=v<=1 for v in value.values()) or abs(sum(value.values())-1)>0.002:
        raise ValueError("invalid NLI probabilities")
    return value
def strategic_decision(title,topic,score=None):
    if topic not in STRATEGIC:raise ValueError("invalid strategic theme")
    if not clean(title):return {"status":"insufficient_title","reason":"missing_title"}
    rule=context_rule(title,topic)
    if rule not in ("specific","ambiguous","neutral"):
        return {"status":"irrelevant_context","reason":rule}
    if score is None:return {"status":"needs_review","reason":"no_semantic_score"}
    s=score_ok(score)
    if s["entailment"]>=POLICY["strategic_entailment_min"]:
        if topic in AMBIGUOUS and rule!="specific":
            return {"status":"needs_review","reason":"ambiguous_without_specific_context"}
        return {"status":"adherent_candidate","reason":"semantic_entailment"}
    if s["contradiction"]>=POLICY["strategic_contradiction_min"] and s["entailment"]<=POLICY["strategic_entailment_max_for_rejection"] and rule!="specific":
        return {"status":"irrelevant_context","reason":"semantic_contradiction"}
    return {"status":"needs_review","reason":"semantic_uncertainty"}
def general_decision(scores):
    if scores is None:return {"status":"insufficient_title","primary":None,"topics":[]}
    if set(scores)!=set(GENERAL):raise ValueError("incomplete general scores")
    ranked=sorted(((k,score_ok(v)["entailment"]) for k,v in scores.items()),key=lambda x:(-x[1],x[0]))
    first,top=ranked[0]; gap=top-ranked[1][1]
    if top<POLICY["general_entailment_min"]:return {"status":"needs_review","primary":None,"topics":[]}
    alternatives=[k for k,v in ranked if v>=POLICY["general_multilabel_min"] and top-v<POLICY["general_margin"]]
    if gap<POLICY["general_margin"]:
        return {"status":"multidisciplinary_candidate" if len(alternatives)>1 else "needs_review",
                "primary":None,"topics":alternatives if len(alternatives)>1 else []}
    return {"status":"subject_candidate","primary":first,"topics":[first]}
def assess(record,predict=None):
    title=clean(record.get("title"))
    original=record["topics"]
    if not isinstance(original,list) or not original or len(set(original))!=len(original) or any(t not in STRATEGIC for t in original):
        raise ValueError("invalid original topics")
    if not title:
        general=general_decision(None)
        decisions={t:strategic_decision("",t) for t in original}
    elif predict is None:
        general={"status":"needs_review","primary":None,"topics":[]}
        decisions={t:strategic_decision(title,t) for t in original}
    else:
        # General subject is inferred independently from original candidate themes.
        g=predict(title,GENERAL,"This news headline is mainly about {}.")
        s=predict(title,{t:STRATEGIC[t] for t in original},"This news headline substantively concerns {}.")
        if set(s)!=set(original):raise ValueError("incomplete strategic scores")
        general=general_decision(g)
        decisions={t:strategic_decision(title,t,s[t]) for t in original}
    return {"id":record["id"],"month":record["month"],"channel":record["channel"],"general":general,"strategic":decisions}

def aggregate(results):
    general=Counter(); areas=Counter(); subjects=Counter(); decisions=Counter(); by_theme={k:Counter() for k in STRATEGIC}
    by_month={}; reasons=Counter(); ref_status=Counter()
    for r in results:
        g=r["general"]; general[g["status"]]+=1;subjects.update(g["topics"]);areas.update(set(t.split("/")[0] for t in g["topics"]))
        d=r["strategic"]; statuses={v["status"] for v in d.values()}
        status=("adherent_candidate" if "adherent_candidate" in statuses else "needs_review" if "needs_review" in statuses else
                "insufficient_title" if "insufficient_title" in statuses else "irrelevant_context")
        ref_status[status]+=1
        month=by_month.setdefault(r["month"],Counter());month[status]+=1
        for topic,v in d.items():
            decisions[v["status"]]+=1;by_theme[topic][v["status"]]+=1;reasons[v["reason"]]+=1
    if sum(general.values())!=len(results) or sum(ref_status.values())!=len(results):raise ValueError("count mismatch")
    return {"references":len(results),"general_status":dict(general),"general_area_incidence":dict(areas),"general_subject_incidence":dict(subjects),
            "strategic_reference_status":dict(ref_status),"strategic_candidate_incidence_status":dict(decisions),
            "strategic_by_theme":{k:dict(v) for k,v in by_theme.items()},"reference_status_by_month":{k:dict(v) for k,v in by_month.items()},
            "decision_reasons":dict(reasons)}

def benchmark(results,fixture):
    """Provisional labels, fixed before inference; abstentions do not count as correct."""
    lookup={r["id"]:r for r in results}; counts=Counter(); g=Counter(); theme={k:Counter() for k in STRATEGIC}
    ids=set()
    # Conservative binary evaluation only for independently judged original matches.
    for row in fixture["rows"]:
        ident=row["id"]
        if ident in ids or ident not in lookup:raise ValueError("invalid benchmark id")
        ids.add(ident);r=lookup[ident]
        if set(row["original_topics"])!=set(r["strategic"]):raise ValueError("benchmark topic mismatch")
        accepted=set(row["general_acceptable"])
        if not accepted or not accepted<=set(GENERAL):raise ValueError("invalid general benchmark")
        g["total"]+=1
        if not r["general"]["topics"]:g["abstained"]+=1
        elif accepted.intersection(r["general"]["topics"]):g["matched"]+=1
        else:g["mismatch"]+=1
        for t,truth in row["original_topics"].items():
            if truth not in ("yes","no","uncertain"):raise ValueError("invalid judgment")
            counts["total"]+=1;theme[t]["total"]+=1
            if truth=="uncertain":
                counts["uncertain_label"]+=1;theme[t]["uncertain_label"]+=1;continue
            decision=r["strategic"][t]["status"]
            for c in (counts,theme[t]):
                c["determinate"]+=1
                c["relevant" if truth=="yes" else "irrelevant"]+=1
                if decision=="adherent_candidate":c["tp" if truth=="yes" else "fp"]+=1
                elif decision=="irrelevant_context":c["fn" if truth=="yes" else "tn"]+=1
                else:c["abstained_positive" if truth=="yes" else "abstained_negative"]+=1
    def metrics(c):
        tp,fp,fn,tn=[c[k] for k in ("tp","fp","fn","tn")]
        div=lambda n,d:n/d if d else None
        return dict(c,precision=div(tp,tp+fp),recall_including_abstentions=div(tp,tp+fn+c["abstained_positive"]),
                    rejection_precision=div(tn,tn+fn),coverage=div(tp+fp+fn+tn,c["determinate"]),
                    lexical_baseline_precision=div(c["relevant"],c["determinate"]),
                    lexical_baseline_recall_within_candidates=1.0 if c["relevant"] else None)
    return {"sample_references":len(ids),"label_status":fixture["status"],"strategic":metrics(counts),"by_theme":{t:metrics(c) for t,c in theme.items() if c["total"]},
            "general":dict(g,matching_rate_including_abstentions=g["matched"]/g["total"] if g["total"] else None)}
