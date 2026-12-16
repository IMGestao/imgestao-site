"""Validate one official GDELT GKG archive without emitting article data."""

import argparse
import io
import json
import re
import unittest
import zipfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from discovery_poc import SOURCES

GKG_ARCHIVE = "20261116150000.gkg.csv"
GKG_URL = "https://data.gdeltproject.org/gdeltv2/" + GKG_ARCHIVE + ".zip"
GKG_CODEBOOK = "https://data.gdeltproject.org/documentation/GDELT-Global_Knowledge_Graph_Codebook-V2.1.pdf"
CANDIDATE_DOMAINS = frozenset(domain for _, domain, _ in SOURCES)
MAX_DOWNLOAD_BYTES = 12 * 1024 * 1024
MAX_ARCHIVE_BYTES = 128 * 1024 * 1024
RECORD_ID = re.compile(rb"[0-9]{14}-T?[0-9]+")


class ProbeError(ValueError):
    pass


def inspect_archive(payload):
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        members = archive.infolist()
        if len(members) != 1 or members[0].filename.lower() != GKG_ARCHIVE:
            raise ProbeError("unexpected_archive_layout")
        if members[0].file_size > MAX_ARCHIVE_BYTES:
            raise ProbeError("oversize_archive_member")

        web_record_seen = False
        candidate_seen = False
        candidate_with_themes_seen = False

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
                    candidate_seen = True
                    candidate_with_themes_seen |= bool(fields[7].strip(b"; "))

    if not web_record_seen:
        raise ProbeError("no_usable_web_record")
    return {
        "web_record_seen": web_record_seen,
        "candidate_seen": candidate_seen,
        "candidate_with_themes_seen": candidate_with_themes_seen,
    }


def run(output):
    report = {
        "provider": "The GDELT Project",
        "dataset": "Global Knowledge Graph 2.1",
        "codebook": GKG_CODEBOOK,
        "archive": GKG_URL,
        "scope": "one historical archive; schema check only",
        "catalog_sources": len(CANDIDATE_DOMAINS),
    }
    try:
        request = Request(GKG_URL, headers={"User-Agent": "IM-Knowledge-Hub-Discovery/0.3"})
        with urlopen(request, timeout=25) as response:
            payload = response.read(MAX_DOWNLOAD_BYTES + 1)
        if len(payload) > MAX_DOWNLOAD_BYTES:
            raise ProbeError("oversize_download")
        report.update(inspect_archive(payload), status="archive_validated")
    except HTTPError as exc:
        exc.close()
        report.update(status="unavailable", reason=f"http_{exc.code}")
    except ProbeError as exc:
        report.update(status="unavailable", reason=str(exc))
    except (zipfile.BadZipFile, RuntimeError, ValueError):
        report.update(status="unavailable", reason="invalid_archive")
    except OSError:
        report.update(status="unavailable", reason="transport_error")

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))
    return 0 if report["status"] == "archive_validated" else 1


class Tests(unittest.TestCase):
    @staticmethod
    def archive(*rows, name=GKG_ARCHIVE):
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
        self.assertEqual(inspect_archive(data), {
            "web_record_seen": True,
            "candidate_seen": True,
            "candidate_with_themes_seen": True,
        })

    def test_ignores_lookalike_domain_and_nonweb_collection(self):
        data = self.archive(
            self.row(b"https://not-tecnoblog.net/article", b"THEME_B"),
            self.row(b"https://tecnoblog.net/offline", b"THEME_A", collection=b"2"),
        )
        self.assertEqual(inspect_archive(data), {
            "web_record_seen": True,
            "candidate_seen": False,
            "candidate_with_themes_seen": False,
        })

    def test_missing_themes_and_unknown_schema(self):
        result = inspect_archive(self.archive(self.row(b"https://reuters.com/article")))
        self.assertTrue(result["candidate_seen"])
        self.assertFalse(result["candidate_with_themes_seen"])
        with self.assertRaisesRegex(ValueError, "no_usable_web_record"):
            inspect_archive(self.archive(b"header\tmissing\tfields"))
        with self.assertRaisesRegex(ValueError, "unexpected_archive_layout"):
            inspect_archive(self.archive(b"...", name="other.tsv"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("market-results/gkg-status.json"))
    args = parser.parse_args()
    if args.self_test:
        unittest.main(argv=["gkg-probe"], verbosity=2)
    else:
        raise SystemExit(run(args.output))
