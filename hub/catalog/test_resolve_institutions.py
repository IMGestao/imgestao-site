import unittest
from unittest.mock import patch

from resolve_institutions import (
    next_id,
    is_duplicate,
    process,
    resolve_ror,
    resolve_openalex
)


class InstitutionResolverTest(unittest.TestCase):

    def setUp(self):
        self.institution = {
            "name": "Harvard University",
            "country": "US",
            "ror": "03vek6s52",
            "openalex_id": "I136199984",
            "enabled": True
        }

    def test_next_id(self):
        catalog = [{"id": "INST-012"}]
        self.assertEqual(next_id(catalog), "INST-013")

    def test_duplicate_ror(self):
        self.assertTrue(
            is_duplicate(
                [self.institution],
                self.institution
            )
        )

    def test_new_institution(self):
        self.assertFalse(
            is_duplicate([], self.institution)
        )

    @patch("resolve_institutions.resolve_institution")
    def test_register(self, resolve):
        resolve.return_value = dict(self.institution)

        catalog, report = process(
            "Harvard University; US",
            []
        )

        self.assertEqual(len(catalog), 1)
        self.assertEqual(report[0]["status"], "validated")

    @patch("resolve_institutions.resolve_institution")
    def test_preserve_existing_catalog(self, resolve):
        resolve.return_value = dict(self.institution)

        existing = [{
            "id": "INST-011",
            "name": "FIA",
            "country": "BR",
            "ror": None,
            "openalex_id": None,
            "enabled": False
        }]

        catalog, report = process(
            "Harvard University; US",
            existing
        )

        self.assertEqual(catalog[0], existing[0])
        self.assertFalse(catalog[0]["enabled"])
        self.assertEqual(len(catalog), 2)

    @patch("resolve_institutions.resolve_institution")
    def test_repeated_registration(self, resolve):
        resolve.return_value = dict(self.institution)

        catalog, report = process(
            "Harvard University; US\nHarvard University; US",
            []
        )

        self.assertEqual(len(catalog), 1)
        self.assertEqual(report[1]["status"], "duplicate")

    @patch("resolve_institutions.get_json")
    def test_ambiguous_ror(self, get_json):
        get_json.return_value = {"items": []}

        with self.assertRaises(ValueError):
            resolve_ror("Unknown University", "US")

    @staticmethod
    def ror_candidate(rid="03vek6s52", country="US", status="active"):
        return {"id": "https://ror.org/" + rid, "status": status,
                "names": [{"value": "Harvard University"}],
                "locations": [{"geonames_details": {"country_code": country}}]}

    @patch("resolve_institutions.get_json")
    def test_ror_fallback_unique_exact(self, get_json):
        get_json.side_effect = [{"items": []}, {"number_of_results": 2, "items": [
            self.ror_candidate(), self.ror_candidate("00f54p054", "GB")]}]
        self.assertEqual(resolve_ror("Harvard University", "US"), "03vek6s52")
        self.assertIn("query=", get_json.call_args.args[0])

    @patch("resolve_institutions.get_json")
    def test_ror_fallback_ambiguous(self, get_json):
        get_json.side_effect = [{"items": []}, {"number_of_results": 2, "items": [
            self.ror_candidate(), self.ror_candidate("00f54p054")]}]
        with self.assertRaisesRegex(ValueError, "inconclusiva"):
            resolve_ror("Harvard University", "US")

    @patch("resolve_institutions.get_json")
    def test_ror_fallback_inactive(self, get_json):
        get_json.side_effect = [{"items": []}, {"items": [self.ror_candidate(status="inactive")]}]
        with self.assertRaises(ValueError):
            resolve_ror("Harvard University", "US")

    @patch("resolve_institutions.get_json")
    def test_ror_fallback_truncated(self, get_json):
        get_json.side_effect = [{"items": []}, {"number_of_results": 2, "items": [self.ror_candidate()]}]
        with self.assertRaises(ValueError):
            resolve_ror("Harvard University", "US")

    @patch("resolve_institutions.get_json")
    def test_wrong_openalex_country(self, get_json):
        get_json.return_value = {"country_code": "GB"}

        with self.assertRaises(ValueError):
            resolve_openalex("03vek6s52", "US")

    @patch("resolve_institutions.resolve_institution")
    def test_fia_blocked(self, resolve):
        catalog, report = process("FIA; BR", [])
        self.assertEqual(catalog, [])
        self.assertEqual(report[0]["status"], "review")
        resolve.assert_not_called()

    @patch("resolve_institutions.get_json")
    def test_openalex_name_mismatch(self, get_json):
        get_json.return_value = {
            "country_code": "US", "ror": "https://ror.org/03vek6s52",
            "id": "https://openalex.org/I136199984", "display_name": "Other University"
        }
        with self.assertRaises(ValueError):
            resolve_openalex("03vek6s52", "US", "Harvard University")

    @patch("resolve_institutions.urlopen")
    def test_budget_counts_requests(self, opener):
        from urllib.error import URLError
        opener.side_effect = URLError("offline")
        with patch("resolve_institutions.time.sleep"):
            catalog, report = process("Harvard University; US", [], max_calls=1)
        self.assertEqual(opener.call_count, 1)
        self.assertEqual(catalog, [])
        self.assertEqual(report[0]["status"], "review")

    def test_duplicate_full_url(self):
        existing = dict(self.institution, ror="https://ror.org/03vek6s52")
        self.assertTrue(is_duplicate([existing], self.institution))


if __name__ == "__main__":
    unittest.main()
