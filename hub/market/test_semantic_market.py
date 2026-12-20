import unittest
from hub.market.semantic_market import GENERAL,STRATEGIC,assess,aggregate,benchmark,strategic_decision,general_decision
POS={"entailment":.89,"contradiction":.05,"neutral":.06}
NEG={"entailment":.05,"contradiction":.90,"neutral":.05}
MAYBE={"entailment":.33,"contradiction":.33,"neutral":.34}
class SemanticMarketTest(unittest.TestCase):
    def test_scope(self):
        self.assertEqual(len(STRATEGIC),19)
        self.assertEqual(len(GENERAL),19)
    def test_ambiguous_leadership(self):
        self.assertEqual(strategic_decision("City vence e assume liderança do Campeonato Inglês","TOP-010",POS)["status"],"irrelevant_context")
        self.assertEqual(strategic_decision("Candidate takes the lead in national elections","TOP-010",POS)["status"],"irrelevant_context")
        self.assertEqual(strategic_decision("Executive leadership training for football club managers","TOP-010",POS)["status"],"adherent_candidate")
        self.assertEqual(strategic_decision("Leadership changes","TOP-010",POS)["status"],"needs_review")
    def test_other_ambiguity(self):
        self.assertEqual(strategic_decision("Anti-corruption agency raids parliament offices","TOP-012",POS)["status"],"irrelevant_context")
        self.assertEqual(strategic_decision("Board adopts corporate compliance controls","TOP-012",POS)["status"],"adherent_candidate")
        self.assertEqual(strategic_decision("Robotics startup raises funding","TOP-016",POS)["status"],"needs_review")
        self.assertEqual(strategic_decision("Factory invests in industrial automation","TOP-016",POS)["status"],"adherent_candidate")
        self.assertEqual(strategic_decision("Artificial intelligence improves cancer diagnosis","TOP-013",POS)["status"],"adherent_candidate")
        self.assertEqual(strategic_decision("Unexpected headline","TOP-013",NEG)["status"],"irrelevant_context")
        self.assertEqual(strategic_decision("Unexpected headline","TOP-013",MAYBE)["status"],"needs_review")
    def test_general_independent_and_multilabel(self):
        scores={k:NEG for k in GENERAL};scores["humanas/esportes"]=POS
        def predict(title,labels,template):return {k:scores[k] if k in scores else POS for k in labels}
        r=assess({"id":"x","title":"Football team leads championship","month":"2026-01","channel":1,"topics":["TOP-010"]},predict)
        self.assertEqual(r["general"]["primary"],"humanas/esportes")
        self.assertEqual(r["strategic"]["TOP-010"]["status"],"irrelevant_context")
        scores["humanas/economia"]=POS
        self.assertEqual(general_decision(scores)["status"],"multidisciplinary_candidate")
    def test_missing_abstention_and_reconciliation(self):
        r=assess({"id":"x","title":None,"month":"2026-01","channel":0,"topics":["TOP-010","TOP-013"]})
        a=aggregate([r])
        self.assertEqual(a["strategic_reference_status"],{"insufficient_title":1})
        self.assertEqual(a["strategic_candidate_incidence_status"],{"insufficient_title":2})
        self.assertEqual(a["general_status"],{"insufficient_title":1})
    def test_precision_abstention(self):
        rows=[{"id":"x","month":"2026-01","channel":1,"general":{"status":"needs_review","primary":None,"topics":[]},"strategic":{"TOP-013":{"status":"needs_review","reason":"uncertain"}}}]
        b=benchmark(rows,{"status":"synthetic","rows":[{"id":"x","general_acceptable":["exatas/tecnologia"],"original_topics":{"TOP-013":"yes"}}]})
        self.assertEqual(b["strategic"]["recall_including_abstentions"],0)
        self.assertEqual(b["strategic"]["coverage"],0)
        self.assertIsNone(b["strategic"]["precision"])
    def test_invalid_model_result(self):
        with self.assertRaises(ValueError):strategic_decision("AI models","TOP-013",{"entailment":.99,"contradiction":.99,"neutral":0})
