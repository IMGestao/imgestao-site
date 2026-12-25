"""Offline contract tests: no provider credentials or model download."""
import unittest
from collections import Counter
from unittest.mock import patch
from hub.market import agency_week_gold as g

class FakeError(Exception):
    def __init__(self,status):
        self.response={"ResponseMetadata":{"HTTPStatusCode":status}}

class Store:
    def __init__(self): self.objects={}
    def read(self,key):
        if key not in self.objects: raise FakeError(404)
        return self.objects[key]
    def put_new(self,key,data):
        if key in self.objects: raise FakeError(412)
        self.objects[key]=data

def sources(n=501):
    rows=[dict(url=f"https://example.test/{i:04d}",title="Company innovation",
               description="New business process",agencies=["afp"],day=2) for i in range(n)]
    return {r["url"]:r for r in rows}

def result(rows):
    return [dict(id=g.identity(r),url=r["url"],agencies=r["agencies"],category=g.TOPICS[0],
                 evidence="insufficient",category_scores=[.2]*17,
                 strategic={t:dict(score=.45,status="not_candidate") for t in g.STRATEGIC})
            for r in rows]

class WeekGoldTests(unittest.TestCase):
    def test_block_offsets(self):
        self.assertEqual(list(g.checkpoint_offsets(901,0)),[0,250])
        self.assertEqual(list(g.checkpoint_offsets(901,1)),[500,750])
        with self.assertRaises(AssertionError): g.checkpoint_offsets(901,2)

    def test_checkpoint_resume_and_no_model_for_completed_block(self):
        store=Store(); rows=sources(); hashes=g.SILVER_HASHES
        with patch.object(g,"PENDING_BLOCKS",{2:2}), patch.object(g,"load_model",return_value=None), \
             patch.object(g,"classify",side_effect=[result(g.subset_for(rows,2)[:250]),RuntimeError("interrupted")]):
            with self.assertRaises(RuntimeError): g.run_block(store,rows,hashes,2,0)
        first=store.read(g.part_key(2,0))
        with patch.object(g,"PENDING_BLOCKS",{2:2}), patch.object(g,"load_model",return_value=None), \
             patch.object(g,"classify",side_effect=lambda x,*_:result(x)) as classify:
            g.run_block(store,rows,hashes,2,0)
            self.assertEqual(classify.call_count,1)
            self.assertEqual(len(classify.call_args.args[0]),250)
            g.run_block(store,rows,hashes,2,1)
        self.assertEqual(first,store.read(g.part_key(2,0)))
        with patch.object(g,"PENDING_BLOCKS",{2:2}), patch.object(g,"load_model") as load:
            g.run_block(store,rows,hashes,2,0)
            load.assert_not_called()
        with patch.object(g,"PENDING_BLOCKS",{2:2}):
            actual,digest=g.gather_day(store,rows,hashes,2)
            self.assertEqual(len(actual),501)
            self.assertEqual(g.sha(store.read(g.daily_key(2))),digest)
            self.assertEqual(g.gather_day(store,rows,hashes,2),(actual,digest))

    def test_missing_checkpoint_blocks_daily_write(self):
        store=Store()
        with self.assertRaises(FakeError): g.gather_day(store,sources(501),g.SILVER_HASHES,2)
        self.assertNotIn(g.daily_key(2),store.objects)

    def test_reject_wrong_source_identity_and_provenance(self):
        rows=list(sources(2).values()); obj=g.payload(2,g.SILVER_HASHES,result(rows),0)
        g.validate(g.packed(obj),2,g.SILVER_HASHES,rows,0)
        with self.assertRaises(AssertionError): g.validate(g.packed(obj),2,g.SILVER_HASHES,list(reversed(rows)),0)
        with self.assertRaises(AssertionError): g.validate(g.packed(obj),2,["wrong"],rows,0)
        obj["rows"][1]["id"]=obj["rows"][0]["id"]
        with self.assertRaises(AssertionError): g.validate(g.packed(obj),2,g.SILVER_HASHES,rows,0)

    def test_previous_day_must_match_exact_digest(self):
        store=Store()
        with self.assertRaises(AssertionError): g.read_daily(store,1,g.SILVER_HASHES,[])
        store.put_new(g.daily_key(1),b"wrong")
        with self.assertRaises(AssertionError): g.read_daily(store,1,g.SILVER_HASHES,[])

    def test_context_sensitivity_keeps_current_status(self):
        src=list(sources(1).values())[0]; src["title"]="Football championship"
        r=result([src])[0]; r["strategic"]["TOP-010"]=dict(score=.91,status="not_candidate")
        c={t:Counter() for t in g.STRATEGIC}; samples={}
        g.sensitivity(r,src,c,samples,2)
        self.assertEqual(c["TOP-010"]["raw_ge_0.76"],1)
        self.assertEqual(c["TOP-010"]["context_ge_0.76"],0)
        self.assertEqual(c["TOP-010"]["not_candidate"],1)
        self.assertIsNone(samples[("TOP-010","near_threshold")][0][1]["reference_label"])

if __name__=="__main__":
    unittest.main()
