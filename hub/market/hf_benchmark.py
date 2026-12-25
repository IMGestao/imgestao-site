"""Local zero-shot candidate benchmark; never approves a corpus or publishes results."""
import argparse
from collections import defaultdict
import json
import math
import os
from pathlib import Path
from hub.market.news_corpus import TERMS

MODEL = "MoritzLaurer/mDeBERTa-v3-base-mnli-xnli"
REVISION = "e81df37a43831f49262ce562447d2dc4ca6cd54a"
LABELS = {
    "artificial intelligence and machine learning": "inteligencia_artificial",
    "cybersecurity and cyber attacks": "ciberseguranca",
    "robotics and industrial or process automation": "automacao_robotica",
}
THRESHOLD = 0.80
MARGIN = 0.15
MAX_ROWS = 150

def classify(result):
    labels, scores = result["labels"], result["scores"]
    if len(labels) != len(LABELS) or set(labels) != set(LABELS) or len(scores) != len(labels):
        raise ValueError("invalid model response")
    ranked = sorted(zip(labels, scores), key=lambda x: x[1], reverse=True)
    if any(not isinstance(s, (int,float)) or not math.isfinite(s) or not 0 <= s <= 1 for _,s in ranked):
        raise ValueError("invalid scores")
    (label, top), (_, second) = ranked[:2]
    return LABELS[label] if top >= THRESHOLD and top-second >= MARGIN else None

def evaluate(rows, predict):
    if not isinstance(rows,list) or not 1 <= len(rows) <= MAX_ROWS:
        raise ValueError("benchmark requires 1-150 authorized independent records")
    allowed = set(TERMS) | {None}
    groups = defaultdict(lambda: {"total": 0, "correct": 0, "abstained": 0})
    by_theme = {key: {"tp":0,"fp":0,"fn":0} for key in TERMS}
    seen = set()
    for row in rows:
        title, label, lang = row["title"], row["label"], row["language"]
        if (row.get("metadata_authorized") is not True or label not in allowed or
            not isinstance(title,str) or not 1 <= len(title.strip()) <= 1000 or
            not isinstance(lang,str) or not 1 <= len(lang) <= 16 or
            title.strip().casefold() in seen):
            raise ValueError("invalid, duplicate or unauthorized benchmark record")
        seen.add(title.strip().casefold())
    for row in rows:
        title, label, lang = row["title"], row["label"], row["language"]
        assigned = classify(predict(title))
        group = groups[lang]
        group["total"] += 1
        group["correct"] += int(assigned == label)
        group["abstained"] += int(assigned is None)
        for theme, c in by_theme.items():
            c["tp"] += int(assigned == label == theme)
            c["fp"] += int(assigned == theme and label != theme)
            c["fn"] += int(label == theme and assigned != theme)
    for c in by_theme.values():
        tp, fp, fn = c["tp"], c["fp"], c["fn"]
        c["precision"] = tp/(tp+fp) if tp+fp else None
        c["recall"] = tp/(tp+fn) if tp+fn else None
    return {"status":"experimental_benchmark_only", "publishable":False,
            "model":MODEL, "revision":REVISION, "threshold":THRESHOLD, "margin":MARGIN,
            "sample_size":len(rows), "languages":dict(groups), "themes":by_theme}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--authorized-local-input", action="store_true", required=True)
    args = p.parse_args()
    # Require the pinned model snapshot pre-cached by the operator. No remote inference.
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    from transformers import pipeline
    classifier = pipeline("zero-shot-classification", model=MODEL, revision=REVISION,
                          trust_remote_code=False, device=-1,
                          model_kwargs={"local_files_only":True,"use_safetensors":True})
    rows = json.loads(args.input.read_text(encoding="utf-8"))
    result = evaluate(rows, lambda text: classifier(text, candidate_labels=list(LABELS),
        hypothesis_template="This news article is about {}.", multi_label=True))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(result,f,indent=2)
    print(result["status"], result["sample_size"])

if __name__ == "__main__":
    main()
