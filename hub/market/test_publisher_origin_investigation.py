import unittest
from unittest.mock import patch
from hub.market.publisher_origin_investigation import (
    country_code, exact_host, structured_evidence, decide, investigate, Metadata)

class OriginTests(unittest.TestCase):
    def test_country(self):
        self.assertEqual(country_code("Brazil"), "BR")
        self.assertIsNone(country_code("unknown"))
    def test_identity(self):
        org = {"@type":"NewsMediaOrganization","url":"https://news.example.org",
               "address":{"addressCountry":"Brazil"}}
        self.assertEqual(structured_evidence(org,"news.example.org"), {"BR"})
        self.assertEqual(structured_evidence(org,"other.example.org"), set())
        self.assertFalse(exact_host("https://news.example.org.evil.com","news.example.org"))
    def test_conflict(self):
        self.assertEqual(decide({"BR"},{"US"}), (None,"conflict"))
        self.assertEqual(decide(set()), (None,"unknown"))
        self.assertEqual(decide({"BR"}), ("BR","institutional_candidate"))
    def test_metadata(self):
        p=Metadata()
        p.feed('<html lang="pt"><script type="application/ld+json">{"@type":"NewsMediaOrganization","url":"https://news.example.org","address":{"addressCountry":"BR"}}</script></html>')
        self.assertEqual(p.lang,"pt")
        self.assertEqual(structured_evidence(p.objects,"news.example.org"),{"BR"})
    @patch("hub.market.publisher_origin_investigation.get_page", side_effect=OSError())
    def test_access_failure(self, _):
        self.assertEqual(investigate("news.example.org")["status"],"access_unavailable")

if __name__ == "__main__":
    unittest.main()
