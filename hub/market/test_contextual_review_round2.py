import copy
import unittest
from hub.market import contextual_review as c
from hub.market import contextual_review_policy as p
from hub.market import contextual_review_round2 as r
from hub.market import agency_week_gold as g

class RoundTwoTests(unittest.TestCase):
    def predictions(self):
        return {t:dict(score=.25,status="not_candidate") for t in g.STRATEGIC}
    def test_political_plan_is_deferred_and_brand_is_not_ai(self):
        baseline=self.predictions()
        baseline["TOP-002"]["status"]="candidate"
        result,_=p.decide("Government announces strategic plan for elections",baseline)
        self.assertEqual(result["TOP-002"]["status"],"review")
        result,_=p.decide("Anthropic sells shares before IPO",self.predictions())
        self.assertEqual(result["TOP-013"]["status"],"not_candidate")
    def test_explicit_context_and_acronym_ambiguity(self):
        result,_=p.decide("Company adopts artificial intelligence for work",self.predictions())
        self.assertEqual(result["TOP-013"]["status"],"candidate")
        result,_=p.decide("Empresa anuncia planejamento estratégico",self.predictions())
        self.assertEqual(result["TOP-002"]["status"],"candidate")
        result,_=p.decide("Ele disse que ia viajar",self.predictions())
        self.assertEqual(result["TOP-013"]["status"],"not_candidate")
        result,_=p.decide("Festival sobre IA no cinema",self.predictions())
        self.assertEqual(result["TOP-013"]["status"],"candidate")
    def test_sports_lead_is_not_business_leadership(self):
        result,_=p.decide("Football club takes league leadership",self.predictions())
        self.assertEqual(result["TOP-010"]["status"],"not_candidate")
    def test_exact_queue_reconstruction_and_overlap_rejection(self):
        source=dict(id="a",url="https://public.org/news",title="An existing headline",day=1,
                    agencies=["ap"],strategic=self.predictions(),category=g.TOPICS[0],cohort="weekly")
        item={k:source[k] for k in ("id","day","agencies")}
        rows=r.round_records([item],[source],[],expected=1)
        self.assertEqual(rows[0]["case"],"R2-001")
        self.assertEqual(rows[0]["title"],source["title"])
        with self.assertRaises(ValueError):r.round_records([item],[source],[source],expected=1)
        duplicate=copy.deepcopy(source);duplicate["id"]="b"
        with self.assertRaises(ValueError):r.round_records([item],[source],[duplicate],expected=1)
    def test_shadow_preserves_model_scores_and_source(self):
        original=self.predictions()
        row=dict(title="Company uses artificial intelligence",strategic=original)
        before=copy.deepcopy(row)
        revised=r.shadow([row])[0]
        self.assertEqual(row,before)
        self.assertEqual(revised["strategic"]["TOP-013"]["score"],.25)
        self.assertEqual(revised["strategic"]["TOP-013"]["status"],"candidate")
        self.assertEqual(len(p.PATTERNS),19)

if __name__=="__main__":
    unittest.main()
