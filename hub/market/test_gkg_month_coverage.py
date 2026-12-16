import io
import unittest
import zipfile

from gkg_month_coverage import ProbeError, scan_archive


class CoverageTests(unittest.TestCase):
    def build_archive(self, *rows, filename="20261101.gkg.csv"):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(filename, b"\n".join(rows) + b"\n")
        return buffer.getvalue()

    def record(self, urls):
        return b"\t".join([b"20261101"] + [b""] * 9 + [urls])

    def test_literal_repetitions_and_allowlisted_host(self):
        header = b"DATE\tNUMARTS\tCOUNTS\tTHEMES\tLOCATIONS\tPERSONS\tORGANIZATIONS\tTONE\tCAMEOEVENTIDS\tSOURCES\tSOURCEURLS"
        url = b"https://www.tecnoblog.net/example"
        row = self.record(url + b"<UDIV>https://not-tecnoblog.net/example")
        matches = scan_archive(self.build_archive(header, row, self.record(url)), "20261101")
        self.assertEqual(len(matches), 15)
        self.assertEqual(matches["tecnoblog.net"].total(), 2)
        self.assertEqual(len(matches["tecnoblog.net"]), 1)
        self.assertFalse(matches["reuters.com"])

    def test_keeps_distinct_nonliteral_urls(self):
        row = self.record(b"https://reuters.com/a?story=101<UDIV>https://reuters.com/a?story=102")
        result = scan_archive(self.build_archive(row), "20261101")
        self.assertEqual(len(result["reuters.com"]), 2)

    def test_rejects_bad_layout_and_wrong_rows(self):
        with self.assertRaisesRegex(ProbeError, "unexpected_zip_entries"):
            scan_archive(self.build_archive(self.record(b""), filename="other.csv"), "20261101")
        with self.assertRaisesRegex(ProbeError, "unexpected_gkg_row"):
            scan_archive(self.build_archive(b"20261101\tbad"), "20261101")
