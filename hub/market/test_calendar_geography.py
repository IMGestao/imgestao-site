import unittest
from hub.market.calendar_geography import combine, geographic_title

class CalendarGeographyTests(unittest.TestCase):
    def test_distinct_url_memberships_and_first_observation(self):
        target = {}
        combine(target, dict(url="https://example.org/a", title="", observed_at="2026-02-03", agencies=["afp"]))
        combine(target, dict(url="https://example.org/a", title="Floods in Brazil", observed_at="2026-01-01", agencies=["reuters"]))
        self.assertEqual(len(target), 1)
        row = target["https://example.org/a"]
        self.assertEqual(row["observed_at"], "2026-01-01")
        self.assertEqual(row["agencies"], {"afp", "reuters"})
        self.assertEqual(row["title"], "Floods in Brazil")
    def test_primary_country_and_event_location(self):
        self.assertEqual(geographic_title("India's top gas importer sets eyes on US LNG under long-term deal with Qatar")[:4],
            ("AS", ["IN"], "primary_subject", ["QA", "US"]))
        self.assertEqual(geographic_title("France and Brazil sign trade accord")[:4],
            ("EU", ["FR"], "primary_subject", ["BR"]))
        self.assertEqual(geographic_title("European, US, Ukrainian negotiators to meet Wednesday in Brussels")[0], "EU")
        self.assertEqual(geographic_title("Dolly Parton's manager drops lawsuit against nephew: US media", "US")[0], "NA")
    def test_no_country_from_missing_evidence(self):
        self.assertEqual(geographic_title("Agency announces new policy")[:3], ("XX", [], "insufficient"))
        self.assertEqual(geographic_title("")[:3], ("XX", [], "insufficient"))

if __name__ == "__main__":
    unittest.main()
