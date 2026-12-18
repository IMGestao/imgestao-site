import io
import json
import unittest
from unittest.mock import patch
from hub.market.news_ingest import ingest

class MemoryStore:
    def __init__(self):self.objects={}
    def put_new(self,key,data):
        if key in self.objects:raise AssertionError("overwrite")
        self.objects[key]=data
    def read(self,key):return self.objects[key]

class IngestionTests(unittest.TestCase):
    def row(self,**changes):
        r={"source_id":"gdelt","publisher":"example.org","url":"https://example.org/one",
           "title":"Example","observed_at":"2026-12-18"}
        r.update(changes)
        return json.dumps(r)
    def test_preserves_urls_quarantine_and_manifest(self):
        s=MemoryStore()
        rows=[self.row(),self.row(),self.row(url="javascript:invalid"),self.row(publisher="another.org")]
        with patch('hub.market.news_ingest.create_verified',side_effect=lambda store,key,data:store.put_new(key,data)):
            result=ingest(io.StringIO("\n".join(rows)),s,source="gdelt",period="2026-12",batch_size=2)
        self.assertEqual(result["counts"],{"input":4,"verified":2,"quarantine":1,"technical_duplicates":1})
        self.assertEqual(len(result["parts"]),2)
        self.assertIn("silver/market/news/v1/gdelt/2026-12/manifest.json",s.objects)
    def test_rejects_wrong_period_without_manifest(self):
        s=MemoryStore()
        with self.assertRaises(ValueError):
            ingest(io.StringIO(self.row(observed_at="2026-11-18")),s,source="gdelt",period="2026-12")
        self.assertEqual(s.objects,{})
    def test_empty_batch(self):
        s=MemoryStore()
        with patch('hub.market.news_ingest.create_verified',side_effect=lambda store,key,data:store.put_new(key,data)):
            result=ingest(io.StringIO(""),s,source="gdelt",period="2026-12")
        self.assertEqual(result["parts"],[])

if __name__=="__main__":unittest.main()
