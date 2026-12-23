import unittest
from urllib.error import HTTPError
from hub.market.candidate_validation import (
    CANDIDATES, HeadMetadata, HeadReader, assess, identity, ready_records,
    structural_checks, title_matches,
)

class CandidateValidationTests(unittest.TestCase):
    def setUp(self):
        self.spec = CANDIDATES[0]
        self.row = dict(url="https://english.news.cn/20260101/abc/c.html",
            title="France and Brazil sign trade accord", publisher="english.news.cn",
            observed_at="2026-12-23T00:00:00+00:00", published_at=None,
            date_basis="collection_observation", method="rss", scope="direct_domain")
        self.http = dict(status="retrieved", titles=[self.row["title"]], final_url=self.row["url"],
            canonicals=[], published=[], claims=[], truncated=False)

    def test_source_and_dates(self):
        self.assertEqual(structural_checks(self.row, self.spec), [])
        wrong = dict(self.row, publisher="other.example")
        self.assertIn("publisher_url_mismatch", structural_checks(wrong, self.spec))
        self.assertIn("outside_2026", structural_checks(dict(self.row, published_at="2025-01-01"), self.spec))
        self.assertIn("invalid_observation_date", structural_checks(dict(self.row, observed_at=None), self.spec))
        self.assertIn("unsafe_public_link", structural_checks(dict(self.row, url=self.row["url"]+"?token=private"), self.spec))

    def test_listing_path_is_not_an_rss_article_requirement(self):
        rss = dict(self.row, url="https://english.news.cn/news/trade-policy", method="rss")
        self.assertEqual(structural_checks(rss, self.spec), [])
        listing = dict(rss, method="listing")
        self.assertIn("article_path_requires_review", structural_checks(listing, self.spec))

    def test_primary_country_and_unknown_location(self):
        checked = assess(self.row, self.spec, self.http)
        self.assertEqual(checked["status"], "technical_ready")
        self.assertEqual(checked["region"], "EU")
        self.assertEqual(checked["primary_countries"], ["FR"])
        self.assertEqual(checked["secondary_countries"], ["BR"])
        row = dict(self.row, title="Agency announces an important new policy")
        http = dict(self.http, titles=[row["title"]])
        checked = assess(row, self.spec, http)
        self.assertEqual((checked["status"], checked["region"]), ("technical_ready", "XX"))
        self.assertEqual(checked["rights_status"], "requires_review")
        self.assertEqual(checked["iptc_status"], "pending")

    def test_title_and_canonical_mismatch(self):
        checked = assess(self.row, self.spec, dict(self.http, titles=["Access denied"]))
        self.assertIn("headline_not_confirmed", checked["issues"])
        checked = assess(self.row, self.spec, dict(self.http, canonicals=["https://english.news.cn/"]))
        self.assertIn("canonical_identity_change", checked["issues"])
        self.assertTrue(title_matches("A headline about trade", ["A headline about trade | Official publisher"]))
        self.assertEqual(identity("https://www.news.cn/a?utm_source=x&id=2"), identity("https://news.cn/a?id=2"))

    def test_metadata_prefix_parser(self):
        parser = HeadMetadata()
        parser.feed('<title>Economic news</title><meta property="og:title" content="Trade talks"><meta property="article:published_time" content="2026-12-01T12:00:00Z"><link rel="canonical" href="/a">')
        self.assertIn("Trade talks", parser.titles)
        self.assertEqual(parser.publication_dates, ["2026-12-01T12:00:00Z"])
        self.assertEqual(parser.canonicals, ["/a"])

    def test_robot_and_blocked_domain(self):
        reader = HeadReader()
        reader.get = lambda *args, **kwargs: (b"User-agent: *\nDisallow: /", "text/plain", args[0])
        self.assertEqual(reader.check(self.row["url"], self.spec[3])["reason"], "robots_disallow")
        reader = HeadReader()
        calls = []
        def denied(*args, **kwargs):
            calls.append(args[0])
            raise HTTPError(args[0], 403, "Forbidden", None, None)
        reader.get = denied
        self.assertEqual(reader.check(self.row["url"], self.spec[3])["reason"], "http_403")
        self.assertEqual(reader.check(self.row["url"], self.spec[3])["reason"], "source_blocked_in_batch")
        self.assertEqual(len(calls), 1)

    def test_explicit_credit_uses_author_role(self):
        spec = next(spec for spec in CANDIDATES if spec[0]=="aap")
        row = dict(self.row, url="https://publisher.example.org/article", publisher="publisher.example.org", scope="explicit_credit")
        http = dict(self.http, final_url=row["url"], claims=[dict(role="publisher", value="Australian Associated Press")])
        self.assertIn("credit_requires_review", assess(row, spec, http)["issues"])
        http["claims"] = [dict(role="author", value="Australian Associated Press")]
        self.assertEqual(assess(row, spec, http)["status"], "technical_ready")

    def test_global_url_union_and_existing_annual(self):
        first = assess(self.row, self.spec, self.http)
        second = dict(first, agency="other")
        result = ready_records([first, second, first], {first["url"]})
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["agencies"], ["xinhua", "other"])
        self.assertTrue(result[0]["already_in_annual"])

if __name__ == "__main__":
    unittest.main()
