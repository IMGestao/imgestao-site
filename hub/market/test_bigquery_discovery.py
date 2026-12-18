import datetime as dt
import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock
from hub.market.bigquery_discovery import discover, DOMAINS, MAX_BYTES

class TestBigQueryDiscovery(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.client.get_table.return_value = NS(schema=[NS(name=k, field_type=v) for k, v in
            {"date":"TIMESTAMP", "domain":"STRING", "url":"STRING", "title":"STRING", "lang":"STRING"}.items()])
        self.bq = NS(ArrayQueryParameter=Mock(), ScalarQueryParameter=Mock(), QueryJobConfig=lambda **kw: kw)
        self.day = dt.date(2026, 11, 1)
        self.dry = NS(total_bytes_processed=1000)
        self.live = Mock(total_bytes_processed=1000, total_bytes_billed=1000)
        self.live.result.return_value = [
            dict(domain=d,indexed_rows=2,distinct_literal_urls=1,urls_with_title=1,urls_with_language=0)
            for d in DOMAINS]
        self.client.query.side_effect = [self.dry, self.live]

    def test_dry_default(self):
        result = discover(self.client,self.bq,self.day)
        self.assertEqual(result["status"],"dry_run_only")
        self.assertIsNone(result["sources"])
        self.assertFalse(result["publishable"])
        self.assertEqual(self.client.query.call_count,1)
        self.assertTrue(self.client.query.call_args.kwargs["job_config"]["dry_run"])

    def test_cap_blocks_live(self):
        self.dry.total_bytes_processed = MAX_BYTES + 1
        self.assertEqual(discover(self.client,self.bq,self.day,True)["status"],"blocked_cost_cap")
        self.assertEqual(self.client.query.call_count,1)

    def test_live_keeps_not_publishable(self):
        result = discover(self.client,self.bq,self.day,True)
        self.assertEqual(result["status"],"index_diagnostic_only")
        self.assertEqual(len(result["sources"]),15)
        self.assertFalse(result["editorial_coverage_approved"])
        self.assertEqual(self.client.query.call_args.kwargs["job_config"]["maximum_bytes_billed"],MAX_BYTES)

    def test_schema_failure(self):
        self.client.get_table.return_value = NS(schema=[])
        with self.assertRaises(ValueError):
            discover(self.client,self.bq,self.day,True)
        self.client.query.assert_not_called()

    def test_restrict_day_and_cap(self):
        for day, cap in [(dt.date(2026,12,1),MAX_BYTES), (self.day, MAX_BYTES+1)]:
            with self.assertRaises(ValueError):
                discover(self.client,self.bq,day,True,cap)
        self.client.query.assert_not_called()

    def test_incomplete_domain_rejected(self):
        self.live.result.return_value = []
        with self.assertRaises(ValueError):
            discover(self.client,self.bq,self.day,True)

    def test_invalid_counts_rejected(self):
        self.live.result.return_value[0]["urls_with_title"] = 2
        with self.assertRaises(ValueError):
            discover(self.client,self.bq,self.day,True)
