import unittest
from hub.market import agency_week_residual as r
from hub.market import agency_week_gold as g

def record(i,title="Example headline",description=""):
    src=dict(url=f"https://news.example.org/{i}",title=title,description=description,agencies=["afp"],day=1)
    result=dict(id=g.identity(src),url=src["url"],category=g.TOPICS[0],evidence="high",
         strategic={t:{"status":"not_candidate"} for t in g.STRATEGIC})
    return src,result

class ResidualTests(unittest.TestCase):
    def test_exclusive_groups_and_metadata_minimization(self):
        data=[record(i,title="" if i==3 else "Headline") for i in range(4)]
        data[1][1]["strategic"]["TOP-001"]["status"]="review"
        data[2][1]["strategic"]["TOP-002"]["status"]="candidate"
        data[2][1]["strategic"]["TOP-003"]["status"]="review"
        part=r.partition([x[1] for x in data],{x[0]["url"]:x[0] for x in data},1)
        self.assertEqual(part["counts"],dict(strategic_candidate=1,no_candidate=1,review=1,insufficient_metadata=1))
        self.assertEqual(len(part["records"]),3)
        self.assertEqual({x["status"] for x in part["records"]},{"no_candidate","review","insufficient_metadata"})
        self.assertTrue(all("description" not in x and "strategic" not in x for x in part["records"]))
        self.assertEqual(part["unlinked"],0)
    def test_unsafe_links(self):
        for url in ("javascript:alert(1)","https://127.0.0.1/x","https://news.example.org/?token=x","https://name:pw@news.example.org/x"):
            self.assertIsNone(r.safe_link(url))
        self.assertEqual(r.safe_link("https://news.example.org/article"),"https://news.example.org/article")
    def test_reject_duplicate_and_incomplete_theme_set(self):
        src,result=record(1)
        with self.assertRaises(ValueError):r.partition([result,result],{src["url"]:src},1)
        del result["strategic"]["TOP-001"]
        with self.assertRaises(ValueError):r.partition([result],{src["url"]:src},1)
if __name__=="__main__":unittest.main()
