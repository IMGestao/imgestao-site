import gzip
import io
import json
import unittest
import zipfile
from hub.market.public_metadata import allowed_url, parse_xml, gkg_records, persist, select_balanced

class Missing(Exception):
    response = {"ResponseMetadata": {"HTTPStatusCode": 404}}

class Store:
    def __init__(self):
        self.objects = {}
        self.client = self
        self.bucket = "test"
    def list_objects_v2(self, Bucket, Prefix, MaxKeys):
        return {"Contents": [{"Key": key} for key in self.objects if key.startswith(Prefix)]}
    def read(self, key):
        if key not in self.objects:
            raise Missing()
        return self.objects[key]
    def put_new(self, key, data):
        if key in self.objects:
            raise AssertionError("unexpected overwrite")
        self.objects[key] = data

class PublicMetadataTests(unittest.TestCase):
    def test_url_boundaries(self):
        domains = ("apnews.com",)
        for url in ("https://apnews.com/story", "https://www.apnews.com/story"):
            self.assertTrue(allowed_url(url, domains))
        for url in ("http://127.0.0.1/x", "https://apnews.com.evil.org/x",
                    "https://user:pass@apnews.com/x", "https://apnews.com/x?token=a"):
            self.assertFalse(allowed_url(url, domains))

    def test_rss_atom_and_news_sitemap(self):
        rss = b"<rss><channel><item><title>News</title><link>https://apnews.com/a</link><category>Politics</category></item></channel></rss>"
        rows, _ = parse_xml(rss, "rss")
        self.assertEqual(rows[0]["title"], "News")
        self.assertEqual(rows[0]["publisher_categories"], ["Politics"])
        atom = b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Atom</title><link href="https://apnews.com/b"/></entry></feed>'
        self.assertEqual(parse_xml(atom, "rss")[0][0]["url"], "https://apnews.com/b")
        sitemap = b'<urlset xmlns:n="http://www.google.com/schemas/sitemap-news/0.9"><url><loc>https://apnews.com/c</loc><n:news><n:title>Story</n:title><n:publication_date>2026-12-22T10:00:00Z</n:publication_date></n:news></url></urlset>'
        row = parse_xml(sitemap, "sitemap")[0][0]
        self.assertEqual(row["title"], "Story")
        self.assertIsNotNone(row["published_at"])
        self.assertIsNone(parse_xml(b"<urlset><url><loc>https://apnews.com/x</loc><lastmod>2026-12-01</lastmod></url></urlset>", "sitemap")[0][0]["published_at"])

    def test_gkg_domains_and_metadata_only(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("test.gkg.csv", "id\t20261222000000\t1\tapnews.com\thttps://apnews.com/news\tx\n".replace("\\t", "\t").replace("\\n", "\n"))
        rows = gkg_records(buffer.getvalue())
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["title"], "")

    def test_idempotent_url_identity_and_revisions(self):
        store = Store()
        row = dict(url="https://apnews.com/a", title="News", collected_via="rss", published_at=None)
        first = persist(store, [row, row], "2026-12-22T12:00:00+00:00")
        self.assertEqual(first["created"], 1)
        self.assertEqual(first["duplicates_in_batch"], 1)
        self.assertEqual(persist(store, [row], "2026-12-23T12:00:00+00:00")["existing"], 1)
        record = json.loads(gzip.decompress(next(iter(store.objects.values()))))
        self.assertNotIn("description", record)
        self.assertEqual(record["agencies"], ["ap"])
        self.assertEqual(record["strategic_topics"], [])
        self.assertEqual(persist(store, [dict(row, title="Updated")], "2026-12-23")["created"], 1)


    def test_balanced_collection_methods(self):
        rows = [dict(url="https://efe.com/news/" + str(i), collected_via="sitemap") for i in range(1000)]
        rows += [dict(url="https://agenciabrasil.ebc.com.br/noticia/" + str(i), collected_via="rss") for i in range(10)]
        selected = select_balanced(rows, limit=200)
        self.assertEqual(len(selected), 200)
        self.assertEqual(sum(r["collected_via"] == "rss" for r in selected), 10)


    def test_resume_source_cursor(self):
        rows = [dict(url="https://efe.com/news/" + str(i), collected_via="sitemap") for i in range(5)]
        store = Store()
        selected, progress = select_balanced(rows, limit=2, store=store)
        self.assertEqual(len(selected), 2)
        _, prefix, offset = progress[0]
        store.put_new(prefix + "00000002.json", b"{}")
        following, _ = select_balanced(rows, limit=2, store=store)
        self.assertEqual(following, rows[2:4])

if __name__ == "__main__":
    unittest.main()
