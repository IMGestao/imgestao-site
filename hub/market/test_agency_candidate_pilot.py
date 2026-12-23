import gzip
import json
import unittest
from hub.market.agency_candidate_pilot import CANDIDATES, SLOTS, agency_def, catalog_counts, eligible, select, gal_rows, ArticleLinks
from hub.market.agency_query import agency_scope

class CandidateTests(unittest.TestCase):
    def test_catalog_scope(self):
        self.assertEqual(len(CANDIDATES),14)
        self.assertEqual(len({s[0] for s in CANDIDATES}),14)
        counts=catalog_counts({"all_hosts":[dict(host="english.news.cn",distinct_urls=22,with_title=19,candidate_urls=4,observed_days=7),
             dict(host="news.cn.example.org",distinct_urls=999)]})
        self.assertEqual(counts["xinhua"]["domain_url_pairs"],22)
        self.assertEqual(counts["xinhua"]["with_title"],19)
        self.assertEqual(counts["pti"]["domain_url_pairs"],0)
        for s in CANDIDATES:
            self.assertIsNone(agency_scope("example.org",s[0].upper(),agency_def(s)) if s[0] in {"pti","nan","aap","map","apa","cmc","gna"} else None)

    def test_qualified_sample(self):
        spec=CANDIDATES[0]
        row=dict(url="https://english.news.cn/20260101/abc/c.html",title="News about economic policy",publisher_categories=["Economy"])
        item=eligible(row,spec,"rss","2026-12-22T00:00:00Z")
        self.assertEqual(item["date_basis"],"collection_observation")
        self.assertIsNone(item["published_at"])
        self.assertIsNone(eligible(dict(row,url="https://english.news.cn.evil.example/a"),spec,"rss"))
        self.assertIsNone(eligible(dict(row,url="https://english.news.cn/a?token=secret"),spec,"rss"))
        vals=[dict(item,url=item["url"]+str(i)) for i in range(40)]
        result,n=select(vals+vals)
        self.assertEqual((len(result),n),(30,40))
        self.assertEqual(len({r["url"] for r in result}),30)

    def test_archive_and_headings(self):
        self.assertTrue(all(len(s)==14 and s.isdigit() for s in SLOTS))
        raw=gzip.compress(b'{"url":"https://www.example.org/a","domain":"www.example.org","title":"Test"}\n')
        self.assertEqual(len(gal_rows(raw)),1)
        with self.assertRaises(ValueError):gal_rows(gzip.compress(b'{"url":"no domain"}\n'))
        p=ArticleLinks()
        p.feed('<a href="/nav">Not a headline in a heading</a><h2><a href="/news/1">An important newspaper headline</a></h2><a href="/news/2"><h3>Another important news headline</h3></a>')
        self.assertEqual(len(p.links),2)

if __name__=="__main__":unittest.main()
