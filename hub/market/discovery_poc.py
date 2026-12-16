"""GDELT DOC discovery: aggregate-only, exploratory coverage, not a corpus."""
import argparse
import datetime as dt
import json
from http.client import HTTPException
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

SOURCES = [
    ("Reuters", "reuters.com", "Global"),
    ("Rest of World", "restofworld.org", "Global"),
    ("MIT Technology Review", "technologyreview.com", "North America"),
    ("Ars Technica", "arstechnica.com", "North America"),
    ("TechCrunch", "techcrunch.com", "North America"),
    ("Tecnoblog", "tecnoblog.net", "South America"),
    ("Agência Brasil", "agenciabrasil.ebc.com.br", "South America"),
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

REQUEST_INTERVAL = 8
REQUEST_TIMEOUT = 25
MAX_RESPONSE_BYTES = 256_000
MAX_CONSECUTIVE_FAILURES = 3
STOP_HTTP_CODES = {401, 403, 429, 503}


class ProbeError(ValueError):
    def __init__(self, code, *, stop=False):
        super().__init__(code)
        self.stop = stop


def is_count(value):
    return (type(value) is int or (type(value) is float and value.is_integer())) and value >= 0


def parse_timeline(payload):
    matches = [
        series for series in payload.get("timeline", [])
        if series["series"] in ("Article Count", "Volume Intensity")
    ]
    if len(matches) != 1:
        raise ProbeError("missing_or_ambiguous_count_series")

    counts = {}
    for row in matches[0]["data"]:
        timestamp = row["date"]
        day = timestamp[:8]
        if timestamp != day + "T000000Z" or day not in DAYS or day in counts:
            raise ProbeError("invalid_or_repeated_daily_bin")

        # Raw DOC bins carry the global index size as norm; normalized volume does not.
        value, norm = row["value"], row.get("norm")
        if not is_count(value) or not is_count(norm) or value > norm:
            raise ProbeError("invalid_raw_count")
        if norm == 0:
            raise ProbeError("missing_global_index_coverage")
        counts[day] = int(value)

    if set(counts) != DAYS:
        raise ProbeError("incomplete_daily_coverage")
    return counts


def request(url):
    # Sequential and paced. Stop instead of retrying through provider throttling.
    time.sleep(REQUEST_INTERVAL)
    try:
        request_headers = {"User-Agent": "IM-Knowledge-Hub-Discovery/0.2", "Accept": "application/json"}
        with urlopen(Request(url, headers=request_headers), timeout=REQUEST_TIMEOUT) as response:
            body = response.read(MAX_RESPONSE_BYTES + 1)
    except HTTPError as exc:
        exc.close()
        raise ProbeError(f"http_{exc.code}", stop=exc.code in STOP_HTTP_CODES) from exc
    except URLError as exc:
        code = "timeout" if isinstance(exc.reason, TimeoutError) else "transport_error"
        raise ProbeError(code) from exc
    except TimeoutError as exc:
        raise ProbeError("timeout") from exc
    except (OSError, HTTPException) as exc:
        raise ProbeError("transport_error") from exc

    if len(body) > MAX_RESPONSE_BYTES:
        raise ProbeError("oversize_response")
    try:
        payload = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ProbeError("non_json_response") from exc

    if not payload:
        raise ProbeError("empty_response")
    try:
        return parse_timeline(payload)
    except (AttributeError, KeyError, TypeError) as exc:
        raise ProbeError("invalid_response_schema") from exc


def run(output, *, domains=None, themes=None, status_only=False):
    queries = [
        (name, domain, region, theme, expression)
        for name, domain, region in SOURCES
        if domains is None or domain in domains
        for theme, expression in THEMES.items()
        if themes is None or theme in themes
    ]
    rows = []
    stop_reason = None
    consecutive_failures = 0
    for name, domain, region, theme, expression in queries:
        row = {"source": name, "domain": domain, "region": region, "theme": theme}
        if status_only:
            row.update(validated_days=None, observed_index_days=None)
        else:
            row.update(query_url=query_url(domain, expression), count=None, daily=None)

        if stop_reason is not None:
            row.update(status="not_attempted", error=stop_reason)
        else:
            try:
                daily = request(query_url(domain, expression))
            except ProbeError as exc:
                consecutive_failures += 1
                row.update(status="unavailable", error=str(exc))
                if exc.stop or consecutive_failures >= MAX_CONSECUTIVE_FAILURES:
                    stop_reason = str(exc)
            else:
                consecutive_failures = 0
                row["status"] = "response_validated"
                if status_only:
                    row.update(
                        validated_days=len(daily),
                        observed_index_days=sum(value > 0 for value in daily.values()),
                    )
                else:
                    row.update(daily=daily, count=sum(daily.values()))

        rows.append(row)
        print(name, theme, row["status"], row.get("error", ""), flush=True)
        save(output, rows, len(queries), status_only=status_only)

    return 0 if rows and all(row["status"] == "response_validated" for row in rows) else 1


def save(output, rows, expected_queries, *, status_only):
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({
        "provider": "The GDELT Project", "attribution": "https://www.gdeltproject.org/",
        "retrieved_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "period": "2026-11",
        "expected_daily_bins": len(DAYS), "status": "exploratory_not_for_publication",
        "date_basis": "GDELT time bins; publication date not independently verified",
        "limitations": ["exact domains only; aliases unverified",
                        "query matches, not validated primary topics",
                        "themes overlap; no cross-source deduplication",
                        "publisher rights and sponsored content filtering pending",
                        "coverage not independently verified"],
        "catalog_sources": len(SOURCES),
        "expected_queries": expected_queries,
        "attempted_queries": sum(row["status"] != "not_attempted" for row in rows),
        "validated_queries": sum(row["status"] == "response_validated" for row in rows),
        "status_only": status_only,
        "results": rows,
    }, ensure_ascii=False, indent=2), encoding="utf-8")


class Tests(unittest.TestCase):
    def fixture(self, series="Article Count", value=2, norm=10):
        return {"timeline": [{"series": series, "data": [
            {"date": day + "T000000Z", "value": value, "norm": norm} for day in sorted(DAYS)
        ]}]}

    def test_raw_names_and_valid_zero(self):
        self.assertEqual(sum(parse_timeline(self.fixture()).values()), 60)
        self.assertEqual(sum(parse_timeline(self.fixture("Volume Intensity", value=0)).values()), 0)

    def test_normalized_series_is_rejected(self):
        payload = self.fixture("Volume Intensity")
        for row in payload["timeline"][0]["data"]:
            del row["norm"]
        with self.assertRaisesRegex(ProbeError, "invalid_raw_count"):
            parse_timeline(payload)

    def test_missing_global_coverage_is_not_zero(self):
        with self.assertRaisesRegex(ProbeError, "missing_global_index_coverage"):
            parse_timeline(self.fixture(value=0, norm=0))

    def test_missing(self):
        data = self.fixture()
        data["timeline"][0]["data"].pop()
        with self.assertRaisesRegex(ProbeError, "incomplete_daily_coverage"):
            parse_timeline(data)

    def test_duplicate(self):
        data = self.fixture()
        data["timeline"][0]["data"].append(data["timeline"][0]["data"][0])
        with self.assertRaisesRegex(ProbeError, "invalid_or_repeated_daily_bin"):
            parse_timeline(data)

    def test_catalog(self):
        self.assertEqual(len({source[1] for source in SOURCES}), 15)
        self.assertIn("domainis%3Areuters.com", query_url("reuters.com", ""))

    @patch("time.sleep")
    @patch("__main__.urlopen")
    def test_http_429_is_terminal(self, urlopen_mock, sleep_mock):
        urlopen_mock.side_effect = HTTPError(ENDPOINT, 429, "Too Many Requests", {}, None)
        with self.assertRaisesRegex(ProbeError, "http_429") as caught:
            request(ENDPOINT)
        self.assertTrue(caught.exception.stop)
        urlopen_mock.assert_called_once()
        sleep_mock.assert_called_once_with(REQUEST_INTERVAL)

    @patch("__main__.request")
    def test_stop_records_unattempted_and_redacts_counts(self, request_mock):
        request_mock.side_effect = [
            {day: 2 for day in DAYS}, ProbeError("http_429", stop=True)
        ]
        with TemporaryDirectory() as temp:
            output = Path(temp) / "status.json"
            self.assertEqual(run(output, domains={"tecnoblog.net"}, status_only=True), 1)
            report = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(request_mock.call_count, 2)
        self.assertEqual(report["expected_queries"], 4)
        self.assertEqual(report["attempted_queries"], 2)
        self.assertEqual(report["validated_queries"], 1)
        self.assertEqual([row["status"] for row in report["results"]], [
            "response_validated", "unavailable", "not_attempted", "not_attempted",
        ])
        self.assertEqual(report["results"][0]["validated_days"], 30)
        self.assertEqual(report["results"][0]["observed_index_days"], 30)
        self.assertIsNone(report["results"][1]["validated_days"])
        self.assertIsNone(report["results"][2]["observed_index_days"])
        for row in report["results"]:
            self.assertFalse({"count", "daily", "query_url"} & row.keys())

    @patch("__main__.request", side_effect=ProbeError("timeout"))
    def test_stops_after_repeated_transport_errors(self, request_mock):
        with TemporaryDirectory() as temp:
            output = Path(temp) / "status.json"
            self.assertEqual(run(output, domains={"tecnoblog.net"}, status_only=True), 1)
            report = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(request_mock.call_count, MAX_CONSECUTIVE_FAILURES)
        self.assertEqual(report["results"][-1]["status"], "not_attempted")

    @patch("__main__.request")
    def test_full_diagnostic_keeps_zero_on_valid_response_only(self, request_mock):
        request_mock.side_effect = [{day: 0 for day in DAYS}, ProbeError("empty_response")]
        with TemporaryDirectory() as temp:
            output = Path(temp) / "discovery.json"
            self.assertEqual(run(output, domains={"tecnoblog.net"}, themes={
                "all_indexed", "inteligencia_artificial"
            }), 1)
            report = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual([row["count"] for row in report["results"]], [0, None])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--domain", action="append", choices=[source[1] for source in SOURCES])
    parser.add_argument("--theme", action="append", choices=THEMES)
    parser.add_argument("--status-only", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("market-discovery.json"))
    args = parser.parse_args()
    if args.self_test:
        unittest.main(argv=["market-discovery"], verbosity=2)
    else:
        raise SystemExit(run(args.output, domains=args.domain, themes=args.theme, status_only=args.status_only))
