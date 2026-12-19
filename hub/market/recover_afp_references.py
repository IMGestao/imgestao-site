"""Recover AFP individual references from an existing PRIVATE classified JSONL export.
No new GDELT scan. Output only verified URLs; incomplete coverage is explicit.
Input fields: url, month (YYYY-MM) or date, channel (0/1), topics (TOP-001..TOP-019),
optional title, date, id. Never infer strategic topics from the title here.
"""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

def recover(source, matrix):
    counts = {(r[0], r[1]): r for r in matrix["rows"]}
    seen = set()
    references = []
    rejected = Counter()
    for line in Path(source).open(encoding="utf-8"):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
            url = str(record["url"]).strip()
            parts = urlsplit(url)
            month = str(record.get("month") or record.get("date", ""))[:7]
            channel = int(record["channel"])
            topics = record["topics"]
            if (parts.scheme not in ("http", "https") or not parts.hostname or parts.username is not None
                or parts.port not in (None, 80, 443) or chr(92) in url or any(ord(c) < 32 or ord(c) == 127 for c in url) or len(url) > 4096):
                raise ValueError("invalid_url")
            if (month, channel) not in counts:
                raise ValueError("outside_pilot")
            if not isinstance(topics, list) or not topics or any(
                not isinstance(t, str) or t not in {"TOP-%03d" % n for n in range(1, 20)} for t in topics
            ):
                raise ValueError("unverified_topics")
            key = (month, channel, url)
            if key in seen:
                rejected["technical_duplicate"] += 1
                continue
            seen.add(key)
            ref_id = hashlib.sha256(("%s|%s|%s" % key).encode()).hexdigest()[:24]
            references.append({"id": ref_id, "url": url, "month": month,
                "channel": channel, "title": record.get("title") or None,
                "date": record.get("date") or None, "topics": sorted(set(topics))})
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            rejected[str(error) if str(error) in {"invalid_url", "outside_pilot", "unverified_topics"} else "invalid_record"] += 1
    actual = Counter((r["month"], r["channel"]) for r in references)
    expected = {(month, channel): row[3] for (month, channel), row in counts.items()}
    overflow = {str(k): {"recovered": actual[k], "expected": v} for k, v in expected.items() if actual[k] > v}
    topic_overflow = {}
    for (month, channel), row in counts.items():
        relevant = [r for r in references if (r["month"], r["channel"]) == (month, channel)]
        for i in range(19):
            found = sum("TOP-%03d" % (i + 1) in r["topics"] for r in relevant)
            if found > row[7 + i]:
                topic_overflow["%s/%s/TOP-%03d" % (month, channel, i + 1)] = {"recovered": found, "expected": row[7 + i]}
    if overflow or topic_overflow:
        raise ValueError("References exceed original AFP counts: " + json.dumps({"months": overflow, "topics": topic_overflow}))
    complete = all(actual[k] == v for k, v in expected.items())
    for (month, channel), row in counts.items():
        relevant = [r for r in references if (r["month"], r["channel"]) == (month, channel)]
        topics = [sum("TOP-%03d" % (i + 1) in r["topics"] for r in relevant) for i in range(19)]
        axes = [sum(any("TOP-%03d" % (i + 1) in r["topics"] for i in group) for r in relevant)
                for group in (range(6), range(6, 12), range(12, 19))]
        if any(a > b for a, b in zip(axes, row[4:7])):
            raise ValueError("References exceed original AFP axis counts")
        complete = complete and topics == row[7:] and axes == row[4:7]
    payload = {"version": 1, "status": "ready" if complete else "partial", "complete": complete, "references": sorted(references, key=lambda r: (r["month"], r["channel"], r["id"]))}
    report = {"expected_matched_urls": sum(expected.values()), "recovered": len(references),
              "complete": complete, "rejected": dict(rejected),
              "missing_by_month_channel": {("%s/%s" % k): v - actual[k] for k, v in expected.items() if v > actual[k]}}
    return payload, report

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="Existing private classified AFP JSONL")
    parser.add_argument("--matrix", default="src/features/observatorio/afp-display.json")
    parser.add_argument("--output", required=True)
    parser.add_argument("--report", required=True)
    args = parser.parse_args()
    matrix = json.loads(Path(args.matrix).read_text(encoding="utf-8"))
    payload, report = recover(args.input, matrix)
    Path(args.output).write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    if not report["complete"]:
        raise SystemExit(2)

if __name__ == "__main__":
    main()
