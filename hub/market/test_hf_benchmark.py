import unittest
from hub.market.hf_benchmark import classify, evaluate, LABELS

class TestHFBenchmark(unittest.TestCase):
    def test_margin_and_threshold(self):
        labels = list(LABELS)
        self.assertEqual(classify({"labels":labels,"scores":[.92,.2,.1]}),"inteligencia_artificial")
        self.assertIsNone(classify({"labels":labels,"scores":[.93,.90,.1]}))
        self.assertIsNone(classify({"labels":labels,"scores":[.79,.2,.1]}))

    def test_aggregate_and_no_publication(self):
        rows = [{"title":"Synthetic AI example","label":"inteligencia_artificial","language":"en","metadata_authorized":True},
                {"title":"Exemplo fora do tema","label":None,"language":"pt","metadata_authorized":True}]
        result = evaluate(rows, lambda t: {"labels":list(LABELS),"scores":[.95,.3,.2] if "AI" in t else [.2,.1,.1]})
        self.assertEqual(result["themes"]["inteligencia_artificial"]["recall"],1)
        self.assertEqual(result["languages"]["pt"]["correct"],1)
        self.assertFalse(result["publishable"])
        self.assertNotIn("Synthetic AI example",str(result))

    def test_reject_unauthorized_before_inference(self):
        with self.assertRaises(ValueError):
            evaluate([{"title":"Synthetic","label":None,"language":"en"}],lambda t: self.fail("no inference"))

    def test_invalid_response(self):
        with self.assertRaises(ValueError):
            classify({"labels":list(LABELS),"scores":[float("nan"),.2,.1]})
