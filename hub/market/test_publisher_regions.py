import unittest
from hub.market.publisher_regions import locate, directory_index, REGION

class PublisherRegions(unittest.TestCase):
    def test_exact_host_not_path_or_tld(self):
        known={"example.com":"SA"}
        self.assertEqual(locate("https://WWW.Example.com/europe",known,{}),("SA","verified"))
        for url in ("https://news.example.com","https://other.br/example.com","https://example.com@other.org",""):
            self.assertEqual(locate(url,known,{}),("XX","unknown"))

    def test_regions(self):
        self.assertEqual([REGION[c] for c in "MX PA PR BR ID PG AQ".split()],["NA","CA","CA","SA","AS","OC","AN"])

    def test_conflicts(self):
        row=dict(host="example.com",qualification_status="editorial_directory_evidence",
                 mediacloud_country_hints_alpha3=["USA"],additional_directory_evidence=[])
        self.assertEqual(directory_index([row])["example.com"],"NA")
        row["additional_directory_evidence"]=[dict(root_match=True,country_hint="Brazil")]
        self.assertEqual(directory_index([row])["example.com"],"XX")
