import unittest
from hub.storage.academic_native_taxonomy import validate_hierarchy, reconcile

def row(topic, subfield=1701, field=17, domain=3, label="Topic"):
    return {"id": "https://openalex.org/" + topic, "display_name": label,
            "subfield": {"id": f"https://openalex.org/subfields/{subfield}", "display_name": "Subfield"},
            "field": {"id": field, "display_name": "Field"},
            "domain": {"id": domain, "display_name": "Domain"}}

class NativeHierarchyTests(unittest.TestCase):
    def test_structure_and_legacy_reconciliation(self):
        h = validate_hierarchy([row("T1"), row("T2", label="New")])
        self.assertEqual(len(h["domains"]), 1)
        result = reconcile(h,[{"native_id":"openalex:T1","label":"Topic"},
                              {"native_id":"openalex:T2","label":"Old"},
                              {"native_id":"openalex:T3","label":"Missing"}])
        self.assertEqual(result["matched_ids"], 2)
        self.assertEqual(result["renamed_ids"], ["T2"])
        self.assertEqual(result["unmatched_ids"], ["T3"])
    def test_duplicate_and_conflicting_parent(self):
        for data in ([row("T1"),row("T1")], [row("T1"),row("T2",field=18)]):
            with self.assertRaises(ValueError):
                validate_hierarchy(data)

if __name__ == "__main__":
    unittest.main()
