"""GDELT DOC discovery: aggregate-only, exploratory coverage, not a corpus."""
import argparse
import datetime as dt
import json
import time
import unittest
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError

SOURCES = [
    ("Reuters", "reuters.com", "Global"),
    ("Rest of World", "restofworld.org", "Global"),
    ("MIT Technology Review", "technologyreview.com", "North America"),
    ("Ars Technica", "arstechnica.com", "North America"),
    ("TechCrunch", "techcrunch.com", "North America"),
    ("Tecnoblog", "tecnoblog.net", "South America"),
    ("Agencia Brasil", "agenciabrasil.ebc.com.br", "South America"),
    ("Canaltech", "canaltech.com.br", "South America"),
    ("Sifted", "sifted.eu", "Europe"),
    ("The Register", "theregister.com", "Europe"),
    ("Nikkei Asia", "asia.nikkei.com", "Asia"),
    ("Tech in Asia", "techinasia.com", "Asia"),
    ("TechCabal", "techcabal.com", "Africa"),
    ("Disrupt Africa", "disruptafrica.com", "Africa"),
    ("iTnews", "itnews.com.au", "Oceania"),
]
THEMES = {
    "all_indexed": "",
    "inteligencia_artificial": '("artificial intelligence" OR "machine learning" OR "generative AI")',
    "ciberseguranca": '("cybersecurity" OR "cyber security" OR "ransomware")',
    "automacao_robotica": '("robotics" OR "industrial automation" OR "process automation")',
}
START, END = "20261101000000", "20261130235959"
DAYS = {f"202611{day:02d}" for day in range(1, 31)}
ENDPOINT = "https://api.gdeltproject.org/api/v2/doc/doc"

def query_url(domain, expression):
    return ENDPOINT + "?" + urlencode({
        "query": ("domainis:" + domain + " " + expression).strip(),
        "mode": "timelinevolraw", "format": "json",
        "startdatetime": START, "enddatetime": END,
        "timelinesmooth": "0",
    })

def parse_timeline(payload):
    matches = [s for s in payload["timeline"] if s["series"] == "Volume Intensity"]
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous count series")
    counts = {}
    for row in matches[0]["data"]:
        day, value = row["date"][:8], row["value"]
        if day not in DAYS or day in counts:
            raise ValueError("Unexpected or repeated daily bin")
        if type(value) not in (int, float) or value < 0 or int(value) != value:
            raise ValueError("Invalid raw count")
        counts[day] = int(value)
    if set(counts) != DAYS:
        raise ValueError("Incomplete daily coverage")
    return counts

def request(url):
    # Sequential requests, no publisher pages or article text.
    for attempt in range(2):
        time.sleep(6 if not attempt else 30)
        try:
            with urlopen(Request(url, headers={"User-Agent": "IM-Knowledge-Hub-Discovery/0.1"}), timeout=35) as response:
                return parse_timeline(json.load(response))
        except HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt:
                raise
    raise RuntimeError("No response")

def run(output):
    rows = []
    for name, domain, region in SOURCES:
        for theme, expression in THEMES.items():
            url = query_url(domain, expression)
            row = {"source": name, "domain": domain, "region": region,
                   "theme": theme, "query_url": url, "status": "unverified",
                   "count": None, "daily": None}
            try:
                daily = request(url)
                row.update(status="response_validated", daily=daily, count=sum(daily.values()))
            except (OSError, ValueError, KeyError, TypeError) as exc:
                row.update(status="unavailable", error=str(exc)[:250])
            rows.append(row)
            print(name, theme, row["status"], row["count"], flush=True)
            save(output, rows)
    # An exact-domain query can miss subdomains; even valid zero is not proof
    # that no articles exist. Counts are per-query, overlapping and not a
    # deduplicated cross-source total. Do not publish them as verified corpus.
    return 0 if any(row["status"] == "response_validated" for row in rows) else 1

def save(output, rows):
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({
        "provider": "The GDELT Project", "attribution": "https://www.gdeltproject.org/",
        "retrieved_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "period": "2026-11", "status": "exploratory_not_for_publication",
        "date_basis": "GDELT time bins; publication date not independently verified",
        "limitations": ["exact domains only; aliases unverified",
                        "query matches, not validated primary topics",
                        "themes overlap; no cross-source deduplication",
                        "publisher rights and sponsored content filtering pending",
                        "coverage not independently verified"],
        "expected_queries": len(SOURCES) * len(THEMES), "results": rows,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

class Tests(unittest.TestCase):
    def fixture(self):
        return {"timeline": [{"series": "All Articles", "data": []},
                 {"series": "Volume Intensity", "data": [
                     {"date": day + "T000000Z", "value": 2} for day in sorted(DAYS)]}]}

    def test_valid(self):
        self.assertEqual(sum(parse_timeline(self.fixture()).values()), 60)

    def test_missing(self):
        data = self.fixture()
        data["timeline"][1]["data"].pop()
        with self.assertRaises(ValueError):
            parse_timeline(data)

    def test_duplicate(self):
        data = self.fixture()
        data["timeline"][1]["data"].append(data["timeline"][1]["data"][0])
        with self.assertRaises(ValueError):
            parse_timeline(data)

    def test_catalog(self):
        self.assertEqual(len({s[1] for s in SOURCES}), 15)
        self.assertIn("domainis%3Areuters.com", query_url("reuters.com", ""))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("market-discovery.json"))
    args = parser.parse_args()
    if args.self_test:
        unittest.main(argv=["market-discovery"], verbosity=2)
    else:
        raise SystemExit(run(args.output))
