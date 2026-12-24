import unittest
from hub.storage.academic_general_gold import macro_rows

class GeneralGoldTests(unittest.TestCase):
    def test_domain_crosswalk(self):
        snapshot={"hierarchy":{"domains":{"1":"Life Sciences","2":"Social Sciences","3":"Physical Sciences","4":"Health Sciences"},"topics":{"T1":{"domain_id":"1"},"T2":{"domain_id":"2"},"T3":{"domain_id":"3"},"T4":{"domain_id":"4"}}}}
        self.assertEqual(dict(macro_rows(snapshot)),{"openalex:T1":"biologicas","openalex:T2":"humanas","openalex:T3":"exatas","openalex:T4":"biologicas"})
        snapshot["hierarchy"]["domains"]["4"]="Unrecognized"
        with self.assertRaises(ValueError):
            macro_rows(snapshot)

if __name__=="__main__":
    unittest.main()
