import datetime as dt
import gzip
import json
import unittest
from hub.market.agency_calendar import windows, decode, SQL

class CalendarTests(unittest.TestCase):
    def test_calendar_and_partial_month(self):
        result = list(windows(dt.date(2026, 12, 22)))
        self.assertEqual(len(result), 12)
        self.assertEqual(result[0], (dt.date(2026, 1, 1), dt.date(2026, 2, 1)))
        self.assertEqual(result[-1][1], dt.date(2026, 12, 22))
        self.assertTrue(all(a[1] == b[0] for a, b in zip(result, result[1:])))
        self.assertEqual(list(windows(dt.date(2026, 1, 1))), [])
        self.assertEqual(list(windows(dt.date(2027, 2, 1)))[-1][1], dt.date(2027, 1, 1))
    def test_partition_and_first_observation(self):
        self.assertIn("MIN(DATE(g.date)) first_day", SQL)
        self.assertIn("g.date>=TIMESTAMP(@start) AND g.date<TIMESTAMP(@end)", SQL)
        self.assertNotIn("@day", SQL)
    def test_checkpoint_consistency(self):
        start, end = dt.date(2026, 1, 1), dt.date(2026, 2, 1)
        report = dict(schema=1,start=str(start),end_exclusive=str(end),
            rows=[dict(url="https://example.com/news",agencies=["afp"],observed_at=str(start))])
        pack = lambda: gzip.compress(json.dumps(report).encode())
        self.assertEqual(len(decode(pack(),start,end)["rows"]),1)
        report["rows"] *= 2
        with self.assertRaises(ValueError): decode(pack(),start,end)
        report["rows"] = report["rows"][:1]
        report["rows"][0]["observed_at"] = str(end)
        with self.assertRaises(ValueError): decode(pack(),start,end)

if __name__ == "__main__":
    unittest.main()
