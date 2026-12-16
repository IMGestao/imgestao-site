"""Inspect fixed official GDELT GKG archives without emitting article data."""

import argparse
from contextlib import redirect_stdout
import io
import json
import re
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from discovery_poc import SOURCES, STOP_HTTP_CODES

GKG_BASE_URL = "https://data.gdeltproject.org/gdeltv2/"
BASELINE_ARCHIVE = "20261116150000.gkg.csv"
# Separate weekdays and Asia, Americas and Europe working-hour windows in UTC.
STRATIFIED_ARCHIVES = (
    "20261118033000.gkg.csv",
    "20261110123000.gkg.csv",
    "20261124180000.gkg.csv",
)
GKG_CODEBOOK = "https://data.gdeltproject.org/documentation/GDELT-Global_Knowledge_Graph_Codebook-V2.1.pdf"
CANDIDATE_DOMAINS = frozenset(domain for _, domain, _ in SOURCES)
MAX_DOWNLOAD_BYTES = 18 * 1024 * 1024
MAX_ARCHIVE_BYTES = 128 * 1024 * 1024
RECORD_ID = re.compile(rb"[0-9]{14}-T?[0-9]+")


class ProbeError(ValueError):
    pass


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


OPENER = build_opener(NoRedirects)


def inspect_archive(payload, name):
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        members = archive.infolist()
        if len(members) != 1 or members[0].filename.lower() != name:
            raise ProbeError("unexpected_archive_layout")
        if members[0].file_size > MAX_ARCHIVE_BYTES:
            raise ProbeError("oversize_archive_member")

        web_record_seen = False
        seen_domains = set()
        domains_with_themes = set()

        with archive.open(members[0]) as rows:
            for line in rows:
                # GKG 2.1 is a headerless TSV. Leave later metadata uninterpreted.
                fields = line.split(b"\t", 8)
                if len(fields) < 9 or not RECORD_ID.fullmatch(fields[0]):
                    continue
                if fields[2] != b"1" or len(fields[1]) != 14 or not fields[1].isdigit():
                    continue
                try:
                    url = urlsplit(fields[4].decode("utf-8"))
                    host = (url.hostname or "").rstrip(".").removeprefix("www.")
                except ValueError:
                    continue
                if url.scheme not in ("https", "http") or not host:
                    continue

                web_record_seen = True
                if host in CANDIDATE_DOMAINS:
                    seen_domains.add(host)
                    if fields[7].strip(b"; "):
                        domains_with_themes.add(host)

    if not web_record_seen:
        raise ProbeError("no_usable_web_record")
    return {
        "web_record_seen": web_record_seen,
        "domains_observed": sorted(seen_domains),
        "domains_with_gkg_themes": sorted(domains_with_themes),
    }


def run(output, archives):
    report = {
        "provider": "The GDELT Project",
        "dataset": "Global Knowledge Graph 2.1",
        "codebook": GKG_CODEBOOK,
        "scope": "fixed historical snapshots; domain presence and schema only",
        "catalog_domains": sorted(CANDIDATE_DOMAINS),
        "compressed_byte_budget": MAX_DOWNLOAD_BYTES,
        "archives": [],
    }
    used_bytes = 0
    stop_reason = None
    for name in archives:
        url = GKG_BASE_URL + name + ".zip"
        result = {"archive": url}
        report["archives"].append(result)
        if used_bytes == MAX_DOWNLOAD_BYTES and stop_reason is None:
            stop_reason = "compressed_budget_exhausted"
        if stop_reason:
            result.update(status="not_attempted", reason=stop_reason)
            continue

        try:
            request = Request(url, headers={"User-Agent": "IM-Knowledge-Hub-Discovery/0.3"})
            with OPENER.open(request, timeout=25) as response:
                remaining = MAX_DOWNLOAD_BYTES - used_bytes
                advertised_size = response.headers.get("Content-Length")
                if advertised_size and advertised_size.isdigit() and int(advertised_size) > remaining:
                    raise ProbeError("archive_exceeds_remaining_budget")
                payload = bytearray()
                while used_bytes < MAX_DOWNLOAD_BYTES:
                    chunk = response.read1(min(64 * 1024, MAX_DOWNLOAD_BYTES - used_bytes))
                    if not chunk:
                        break
                    used_bytes += len(chunk)
                    payload.extend(chunk)
            result.update(inspect_archive(payload, name), status="archive_validated")
        except HTTPError as exc:
            exc.close()
            reason = f"http_{exc.code}"
            result.update(status="unavailable", reason=reason)
            if exc.code in STOP_HTTP_CODES:
                stop_reason = reason
        except ProbeError as exc:
            result.update(status="unavailable", reason=str(exc))
        except (zipfile.BadZipFile, RuntimeError, ValueError):
            result.update(status="unavailable", reason="invalid_archive")
        except OSError:
            result.update(status="unavailable", reason="transport_error")

    report["compressed_bytes_read"] = used_bytes
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))
    return 0 if all(result["status"] == "archive_validated" for result in report["archives"]) else 1


class Tests(unittest.TestCase):
    @staticmethod
    def archive(*rows, name=BASELINE_ARCHIVE):
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(name, b"\n".join(rows) + b"\n")
        return data.getvalue()

    @staticmethod
    def row(url, themes=b"", collection=b"1"):
        return b"\t".join((
            b"20261116150000-T1", b"20261116150000", collection, b"feed-source",
            url, b"", b"", themes, b"",
        ))

    def test_sees_only_allowlisted_candidates_and_reports_no_article_fields(self):
        data = self.archive(self.row(b"https://www.tecnoblog.net/article", b"THEME_A"))
        self.assertEqual(inspect_archive(data, BASELINE_ARCHIVE), {
            "web_record_seen": True,
            "domains_observed": ["tecnoblog.net"],
            "domains_with_gkg_themes": ["tecnoblog.net"],
        })

    def test_ignores_lookalike_domain_and_nonweb_collection(self):
        data = self.archive(
            self.row(b"https://not-tecnoblog.net/article", b"THEME_B"),
            self.row(b"https://tecnoblog.net/offline", b"THEME_A", collection=b"2"),
        )
        self.assertEqual(inspect_archive(data, BASELINE_ARCHIVE), {
            "web_record_seen": True,
            "domains_observed": [],
            "domains_with_gkg_themes": [],
        })

    def test_missing_themes_and_unknown_schema(self):
        archive = self.archive(self.row(b"https://reuters.com/article"))
        result = inspect_archive(archive, BASELINE_ARCHIVE)
        self.assertEqual(result["domains_observed"], ["reuters.com"])
        self.assertFalse(result["domains_with_gkg_themes"])
        with self.assertRaisesRegex(ValueError, "no_usable_web_record"):
            inspect_archive(self.archive(b"header\tmissing\tfields"), BASELINE_ARCHIVE)
        with self.assertRaisesRegex(ValueError, "unexpected_archive_layout"):
            inspect_archive(self.archive(b"...", name="other.tsv"), BASELINE_ARCHIVE)

    @patch.object(OPENER, "open")
    def test_shared_limit_stops_requests(self, opener):
        response = io.BytesIO(b"x" * 100)
        response.headers = {}
        opener.return_value = response
        with patch("__main__.MAX_DOWNLOAD_BYTES", 40), TemporaryDirectory() as temp, redirect_stdout(io.StringIO()):
            output = Path(temp) / "status.json"
            self.assertEqual(run(output, STRATIFIED_ARCHIVES), 1)
            report = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(report["compressed_bytes_read"], 40)
        self.assertEqual(report["archives"][1]["reason"], "compressed_budget_exhausted")
        opener.assert_called_once()

    @patch.object(OPENER, "open")
    def test_rate_limiting_stops_requests(self, opener):
        opener.side_effect = HTTPError(GKG_BASE_URL, 429, "Too Many Requests", {}, None)
        with TemporaryDirectory() as temp, redirect_stdout(io.StringIO()):
            output = Path(temp) / "status.json"
            self.assertEqual(run(output, STRATIFIED_ARCHIVES), 1)
            report = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(report["archives"][0]["reason"], "http_429")
        self.assertEqual(report["archives"][1]["status"], "not_attempted")
        opener.assert_called_once()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--stratified", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("market-results/gkg-status.json"))
    args = parser.parse_args()
    if args.self_test:
        unittest.main(argv=["gkg-probe"], verbosity=2)
    else:
        archives = STRATIFIED_ARCHIVES if args.stratified else (BASELINE_ARCHIVE,)
        raise SystemExit(run(args.output, archives))
