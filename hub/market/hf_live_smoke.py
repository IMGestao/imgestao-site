"""Actual local model smoke test using invented multilingual titles only."""
import json
import os
import time
from hub.market.hf_benchmark import MODEL, REVISION, LABELS, evaluate
from hub.market.news_corpus import TERMS

# Authored synthetic titles; no third-party metadata or editorial evidence.
EXAMPLES = [
 ("New artificial intelligence system predicts machine failures","en","inteligencia_artificial"),
 ("Empresa lança ferramenta de inteligência artificial generativa","pt","inteligencia_artificial"),
 ("Nuevo modelo de aprendizaje automático optimiza inventarios","es","inteligencia_artificial"),
 ("Ransomware attack disrupts hospital computer network","en","ciberseguranca"),
 ("Ataque cibernético compromete sistemas de uma instituição","pt","ciberseguranca"),
 ("Una vulnerabilidad permite un ataque informático","es","ciberseguranca"),
 ("Industrial robots automate the assembly line","en","automacao_robotica"),
 ("Robôs industriais automatizam a montagem de equipamentos","pt","automacao_robotica"),
 ("La fábrica incorpora robots para automatizar procesos","es","automacao_robotica"),
 ("City orchestra announces winter concert","en",None),
 ("Biblioteca municipal amplia horário de atendimento","pt",None),
 ("El museo inaugura una exposición de pintura","es",None),
]

def main():
    import torch
    from huggingface_hub import snapshot_download
    from transformers import pipeline
    torch.set_num_threads(2)
    t0=time.monotonic()
    path=snapshot_download(repo_id=MODEL,revision=REVISION,
        allow_patterns=["*.json","*.model","model.safetensors"],
        max_workers=2)
    t1=time.monotonic()
    os.environ["HF_HUB_OFFLINE"]="1"
    os.environ["TRANSFORMERS_OFFLINE"]="1"
    pipe=pipeline("zero-shot-classification",model=path,tokenizer=path,
        device=-1,trust_remote_code=False,model_kwargs={"use_safetensors":True,"local_files_only":True})
    t2=time.monotonic()
    rows=[dict(title=t,language=lang,label=label,metadata_authorized=True) for t,lang,label in EXAMPLES]
    report=evaluate(rows,lambda title: pipe(title,candidate_labels=list(LABELS),
        hypothesis_template="This news article is about {}.",multi_label=True))
    t3=time.monotonic()
    report.update(sample_kind="invented_titles_only",download_seconds=round(t1-t0,3),
        model_load_seconds=round(t2-t1,3),inference_seconds=round(t3-t2,3),
        titles_per_second=round(len(rows)/max(t3-t2,0.001),3))
    print("HF_SMOKE "+json.dumps(report,ensure_ascii=False))
if __name__=="__main__":
    main()
