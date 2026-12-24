import copy
import unittest
from hub.market import contextual_review as c
from hub.market import agency_week_gold as g

class ContextualReviewTests(unittest.TestCase):
    def row(self,identity,group="no_candidate"):
        return dict(id=identity,url="https://example.org/"+identity,title="Company uses artificial intelligence",
            agencies=["ap"],day=1,category=g.TOPICS[12],evidence="high",group=group,cohort="weekly",
            strategic={t:dict(score=.1,status="not_candidate") for t in g.STRATEGIC})
    def packet(self):
        return dict(sampleSha256="digest",cases=[dict(case="C001",title="Company uses artificial intelligence")])
    def labels(self):
        return dict(sampleSha256="digest",reviewerType="ai_assisted_preliminary",decisions=[
            dict(case="C001",iptc=g.TOPICS[12],themes=["TOP-013"],strategicDecision="confirmed",
                 reason="O título identifica aplicação explícita de IA.",evidence="artificial intelligence")])
    def test_evidence_and_complete_identity(self):
        packet=self.packet()
        self.assertEqual(len(c.validate_labels(packet,self.labels())),1)
        for mutation in ("digest","duplicate","evidence","theme","status"):
            labels=copy.deepcopy(self.labels())
            if mutation=="digest":labels["sampleSha256"]="other"
            if mutation=="duplicate":labels["decisions"]*=2
            if mutation=="evidence":labels["decisions"][0]["evidence"]="invented claim"
            if mutation=="theme":labels["decisions"][0]["themes"]=["TOP-099"]
            if mutation=="status":labels["decisions"][0]["strategicDecision"]="rejected"
            with self.assertRaises(ValueError):c.validate_labels(packet,labels)
    def test_determinism_and_census(self):
        rows=[self.row(str(i),"strategic_candidate" if i<4 else "no_candidate") for i in range(12)]
        left=c.choose_sample(rows)
        right=c.choose_sample(list(reversed(rows)))
        self.assertEqual([r["id"] for r in left],[r["id"] for r in right])
        self.assertTrue({str(i) for i in range(4)}<={r["id"] for r in left})
        self.assertEqual(len(left),len({r["id"] for r in left}))
        self.assertEqual(c.split("a"),c.split("a"))
    def test_metrics_include_false_negatives_and_abstention(self):
        rows=[dict(self.row("a"),case="C001",split="holdout")]
        decisions=c.validate_labels(self.packet(),self.labels())
        metrics=c.metrics(rows,decisions)["holdout"]
        self.assertEqual(metrics["confusion"]["fn"],1)
        self.assertEqual(metrics["recall"],0)
        self.assertIsNone(metrics["precision"])
        labels=self.labels()
        labels["decisions"][0].update(themes=[],strategicDecision="inconclusive")
        decisions=c.validate_labels(self.packet(),labels)
        metrics=c.metrics(rows,decisions)["holdout"]
        self.assertEqual(metrics["confusion"]["abstained"],19)
        self.assertEqual(metrics["decisionCoverage"],0)
    def test_next_queue_is_disjoint_and_unique_by_headline(self):
        a=self.row("a")
        b=dict(self.row("b"),title="Company uses artificial intelligence")
        d=dict(self.row("d"),title="A different headline")
        report={"metrics":{"byTheme":{t:{"fp":1} for t in g.STRATEGIC}}}
        result=c.next_queue([a,b,d],[a],report,10)
        self.assertEqual([r["id"] for r in result],["d"])
    def test_deferred_model_decisions_are_not_explicit_rejections(self):
        row=dict(self.row("a"),case="C001",split="holdout")
        row["strategic"]["TOP-013"]={"score":.6,"status":"review"}
        result=c.metrics([row],c.validate_labels(self.packet(),self.labels()))["holdout"]
        self.assertEqual(result["confusion"]["fn"],1)
        self.assertEqual(result["modelDeferred"]["positive"],1)
        self.assertEqual(result["explicitRejections"].get("false",0),0)
        self.assertEqual(result["rejectionPrecision"],1)
    def test_published_only(self):
        row=self.row("a")
        self.assertFalse(c.eligible(row,{}))
        self.assertTrue(c.eligible(row,{row["url"]:row["title"]}))
        self.assertFalse(c.eligible(row,{row["url"]:"Different headline"}))

if __name__=="__main__":
    unittest.main()
