import unittest
from hub.market.afp_section_audit import extract

class SectionAuditTest(unittest.TestCase):
    url = "https://example.com/news/a"
    base = '<link rel="canonical" href="/news/a"><meta property="og:type" content="article">'
    def test_og(self):
        section, source = extract(self.url,self.base+'<meta property="article:section" content="Esportes">')
        self.assertEqual((section["opengraph"],source),(["Esportes"],"opengraph"))
    def test_jsonld(self):
        markup = '<script type="application/ld+json">{"@type":"NewsArticle","url":"/news/a","articleSection":["Sport","Football"]}</script>'
        self.assertEqual(extract(self.url, markup)[0]["jsonld"],["Football","Sport"])
    def test_conservative_absence(self):
        self.assertEqual(extract(self.url,self.base+"</head>")[1],"no_field_observed")
        self.assertEqual(extract(self.url,"<title>challenge</title>")[1],"page_unverified_or_incomplete")
        self.assertEqual(extract(self.url,self.base.replace("/news/a","/news/b"))[1],"identity_mismatch")
