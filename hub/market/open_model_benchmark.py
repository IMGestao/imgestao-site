"""Compare local models on the frozen six-agency cohort, exporting aggregates."""

import hashlib
import json
import math
import os
import resource
import sys
import time
from collections import Counter
from functools import cache
from pathlib import Path

from hub.market.agency_week_gold import STRATEGIC, context_rule
from hub.market.iptc_benchmark import EXPECTED, MODELS, TOPICS


MODELS = {
    "mmbert": MODELS["mmbert"],
    "gliclass": ("knowledgator/gliclass-x-base", "4599a431a1b25b4eb076b46ae97c9ba61f82f416"),
    "embedding": ("Qwen/Qwen3-Embedding-0.6B", "97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3"),
    "reranker": ("Qwen/Qwen3-Reranker-0.6B", "e61197ed45024b0ed8a2d74b80b4d909f1255473"),
}
TAXONOMIES = {"iptc": dict(zip(TOPICS, TOPICS, strict=True)), "im": STRATEGIC}
TOP_K = 3


def cohort(path):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != EXPECTED:
        raise ValueError("Original cohort digest mismatch")
    rows = json.loads(data)
    if len(rows) != 180 or len({row["id"] for row in rows}) != 180:
        raise ValueError("Original cohort identities mismatch")
    if sorted(Counter(row["agency"] for row in rows).values()) != [30] * 6:
        raise ValueError("Original cohort agency balance mismatch")
    for row in rows:
        title, description = row["title"], row["desc"]
        row["text"] = title if title.casefold() == description.casefold() else f"{title} {description}"
    return rows


def model_path(name):
    from huggingface_hub import snapshot_download

    model, revision = MODELS[name]
    return snapshot_download(
        model, revision=revision,
        allow_patterns=["*.json", "*.safetensors", "*.model", "*.txt"],
        ignore_patterns=["onnx/*", "*.bin"],
    )


@cache
def transformer_model(name):
    from transformers import AutoModel, AutoModelForCausalLM, AutoModelForSequenceClassification, AutoTokenizer

    path = model_path(name)
    tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True, padding_side="left" if name != "mmbert" else "right")
    loader = {"mmbert": AutoModelForSequenceClassification, "embedding": AutoModel, "reranker": AutoModelForCausalLM}[name]
    model = loader.from_pretrained(path, local_files_only=True, use_safetensors=True).eval()
    return tokenizer, model


def mmbert(torch, texts, labels, taxonomy):
    tokenizer, model = transformer_model("mmbert")
    entailment = model.config.label2id["entailment"]
    template = "This news article is about {}." if taxonomy == "iptc" else "This news article substantively concerns {}."
    hypotheses = [template.format(label) for label in labels]
    for text in texts:
        batch = tokenizer(
            [text] * len(labels), hypotheses, padding=True, truncation=True,
            max_length=512, return_tensors="pt",
        )
        yield model(**batch).logits.softmax(-1)[:, entailment].tolist()


@cache
def gliclass_pipeline():
    from gliclass import GLiClassModel, ZeroShotClassificationPipeline
    from transformers import AutoTokenizer

    path = model_path("gliclass")
    model = GLiClassModel.from_pretrained(path, local_files_only=True, use_safetensors=True).eval()
    tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True, add_prefix_space=True)
    return ZeroShotClassificationPipeline(
        model, tokenizer, classification_type="multi-label", device="cpu", max_length=1024,
    )


def gliclass(texts, labels):
    for row in gliclass_pipeline()(texts, labels, threshold=0.0, batch_size=4):
        scores = {item["label"]: item["score"] for item in row}
        yield [scores[label] for label in labels]


def embedding(torch, texts, labels, taxonomy):
    tokenizer, model = transformer_model("embedding")
    task = "Retrieve the main news category" if taxonomy == "iptc" else "Retrieve substantive organizational strategy and management topics"

    def encode(items):
        batch = tokenizer(items, padding=True, truncation=True, max_length=512, return_tensors="pt")
        hidden = model(**batch, use_cache=False).last_hidden_state[:, -1, :]
        return torch.nn.functional.normalize(hidden, dim=-1)

    vectors = torch.cat([encode(labels[start:start + 8]) for start in range(0, len(labels), 8)])
    for start in range(0, len(texts), 8):
        queries = [f"Instruct: {task}\nQuery: {text}" for text in texts[start:start + 8]]
        yield from (encode(queries) @ vectors.T).tolist()


def rerank(torch, texts, labels, shortlist, taxonomy):
    tokenizer, model = transformer_model("reranker")
    answer_ids = tokenizer.convert_tokens_to_ids(["no", "yes"])
    prefix = tokenizer.encode(
        "<|im_start|>system\nAnswer yes or no. Decide whether the document satisfies the instruction for the query."
        "<|im_end|>\n<|im_start|>user\n", add_special_tokens=False,
    )
    suffix = tokenizer.encode(
        "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n", add_special_tokens=False,
    )
    task = "Decide if the category describes the main news subject." if taxonomy == "iptc" else "Decide if the topic is substantively addressed in the news article."
    for text, candidates in zip(texts, shortlist, strict=True):
        escaped = text.replace("<|", "< |")
        prompts = [f"<Instruct>: {task}\n<Query>: {labels[i]}\n<Document>: {escaped}" for i in candidates]
        tokens = tokenizer(
            prompts, add_special_tokens=False, truncation=True,
            max_length=512 - len(prefix) - len(suffix),
        )["input_ids"]
        batch = tokenizer.pad({"input_ids": [prefix + row + suffix for row in tokens]}, padding=True, return_tensors="pt")
        logits = model(**batch, use_cache=False, logits_to_keep=1).logits[:, -1, answer_ids]
        yield logits.softmax(-1)[:, 1].tolist()


def rankings(vectors, count, width, candidates=None):
    if len(vectors) != count:
        raise ValueError("Incomplete model output")
    output = []
    for row, indices in zip(vectors, candidates if candidates is not None else [range(width)] * count, strict=True):
        if len(row) != len(indices) or any(not math.isfinite(value) for value in row):
            raise ValueError("Invalid model output")
        output.append([index for index, _ in sorted(zip(indices, row, strict=True), key=lambda pair: (-pair[1], pair[0]))])
    return output


def write_private(path, data):
    with open(path, "w", opener=lambda name, flags: os.open(name, flags, 0o600)) as output:
        json.dump(data, output, sort_keys=True)


def stage(directory, rows, name):
    import torch

    torch.set_num_threads(min(4, len(os.sched_getaffinity(0))))
    torch.set_num_interop_threads(1)
    texts = [row["text"] for row in rows]
    start = time.monotonic()
    result = {}
    for taxonomy, definitions in TAXONOMIES.items():
        labels = list(definitions.values())
        shortlist = None
        if name == "reranker":
            raw = json.loads((directory / "embedding.json").read_text())
            shortlist = [order[:TOP_K] for order in raw["taxonomies"][taxonomy]["rankings"]]
        with torch.inference_mode():
            if name == "mmbert":
                scores = list(mmbert(torch, texts, labels, taxonomy))
            elif name == "gliclass":
                scores = list(gliclass(texts, labels))
            elif name == "embedding":
                scores = list(embedding(torch, texts, labels, taxonomy))
            else:
                scores = list(rerank(torch, texts, labels, shortlist, taxonomy))
        result[taxonomy] = {
            "rankings": rankings(scores, len(rows), len(labels), shortlist),
            "scores": scores,
        }
    elapsed = round(time.monotonic() - start, 2)
    write_private(directory / f"{name}.json", {
        "sample_sha256": EXPECTED, "taxonomies": result, "model": MODELS[name],
        "stage_wall_seconds": elapsed,
        "process_peak_rss_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
    })
    print("OPEN_MODEL_STAGE_OK", name, len(rows), elapsed, flush=True)


def strategic_candidates(rows, scores):
    return [
        {index for index, topic in enumerate(STRATEGIC)
         if values[index] >= 0.76 and context_rule(row["text"], topic) in {"neutral", "specific"}}
        for row, values in zip(rows, scores, strict=True)
    ]


def aggregate(directory, rows):
    runs = {name: json.loads((directory / f"{name}.json").read_text()) for name in MODELS}
    if any(run["sample_sha256"] != EXPECTED or tuple(run["model"]) != MODELS[name] for name, run in runs.items()):
        raise ValueError("Unmatched stage provenance")
    report = {
        "schema": 1, "sample_sha256": EXPECTED, "news": len(rows),
        "agency_sizes": dict(Counter(row["agency"] for row in rows)),
        "reference": "mmBERT model predictions", "independent_reference_available": False,
        "precision_recall_f1": None, "experimental": True, "publishable": False,
        "models": {},
    }
    baseline = runs["mmbert"]["taxonomies"]
    candidates = strategic_candidates(rows, baseline["im"]["scores"])
    report["strategic_baseline_candidate_pairs"] = sum(map(len, candidates))
    for name, run in runs.items():
        metrics = {key: run[key] for key in ("model", "stage_wall_seconds", "process_peak_rss_mib")}
        for taxonomy, definitions in TAXONOMIES.items():
            keys = list(definitions)
            orders = run["taxonomies"][taxonomy]["rankings"]
            baseline_orders = baseline[taxonomy]["rankings"]
            by_agency = {row["agency"]: Counter() for row in rows}
            for row, order, reference in zip(rows, orders, baseline_orders, strict=True):
                counts = by_agency[row["agency"]]
                counts["news"] += 1
                counts["same_top1"] += int(order[0] == reference[0])
                counts["baseline_top1_in_top3"] += int(reference[0] in order[:TOP_K])
            counts = {
                "top1_distribution": Counter(keys[order[0]] for order in orders),
                "by_agency": by_agency,
                "same_top1": sum(group["same_top1"] for group in by_agency.values()),
                "baseline_top1_in_top3": sum(group["baseline_top1_in_top3"] for group in by_agency.values()),
            }
            if taxonomy == "im":
                counts["baseline_candidate_pairs_in_top3"] = sum(
                    len(candidate & set(order[:TOP_K])) for candidate, order in zip(candidates, orders, strict=True)
                )
            metrics[taxonomy] = counts
        report["models"][name] = metrics
    report["workload"] = {
        "mmbert_nli_pairs": len(rows) * (len(TOPICS) + len(STRATEGIC)),
        "gliclass_news_taxonomy_inputs": len(rows) * len(TAXONOMIES),
        "embedding_news_taxonomy_inputs": len(rows) * len(TAXONOMIES),
        "embedding_label_inputs": len(TOPICS) + len(STRATEGIC),
        "reranker_pairs": len(rows) * len(TAXONOMIES) * TOP_K,
    }
    return report


def main():
    directory = Path(os.environ["RUNNER_TEMP"]) / "im-open-model-benchmark"
    directory.mkdir(mode=0o700, exist_ok=True)
    rows = cohort(Path(os.environ["RUNNER_TEMP"]) / "paired-input.json")
    name = sys.argv[1]
    if name in MODELS:
        stage(directory, rows, name)
    elif name == "report":
        report = aggregate(directory, rows)
        (Path(os.environ["RUNNER_TEMP"]) / "open-model-report.json").write_text(json.dumps(report, sort_keys=True))
        print("OPEN_MODEL_BENCHMARK_OK", json.dumps(report, sort_keys=True), flush=True)
    else:
        raise ValueError("Unknown benchmark stage")


if __name__ == "__main__":
    main()
