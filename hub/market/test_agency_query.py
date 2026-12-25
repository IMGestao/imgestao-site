import unittest
from types import SimpleNamespace
from hub.market.agency_query import AGENCIES, agency_scope, query_spec, dry_run, annual_dry_run, DAY, CAP
import datetime as dt
class AgencyTests(unittest.TestCase):
    def test_direct_not_substring(self):
        a=AGENCIES[0]
        self.assertEqual(agency_scope("news.afp.com","",a),"direct_domain")
        self.assertIsNone(agency_scope("afp.com.example.org","",a))
        self.assertEqual(agency_scope("other.example.org"," AFP ",a),"explicit_credit")
        self.assertEqual(agency_scope("www.afp.com","AFP",a),"direct_domain")
    def test_ambiguous_ap_abstention(self):
        ap=AGENCIES[2]
        self.assertIsNone(agency_scope("other.example.org","AP",ap))
        self.assertEqual(agency_scope("other.example.org","Associated Press",ap),"explicit_credit")
    def test_six_agencies_one_scan_and_union(self):
        sql,patterns=query_spec()
        self.assertEqual(len(AGENCIES),6)
        self.assertEqual(sql.count("gdelt-bq.gdeltv2.gal"),1)
        self.assertIn("unique_all",sql)
        self.assertIn("FROM urls GROUP BY host,url",sql)
        self.assertEqual(len(patterns),23)
    def test_only_dry_run_cap(self):
        calls=[]
        class BQ:
            ScalarQueryParameter=staticmethod(lambda *a:a)
            QueryJobConfig=staticmethod(lambda **k:k)
        class Client:
            def query(self,sql,**kwargs):
                calls.append(kwargs)
                return SimpleNamespace(total_bytes_processed=123)
        self.assertEqual(dry_run(Client(),BQ)["estimated_bytes"],123)
        self.assertEqual(len(calls),1)
        self.assertTrue(calls[0]["job_config"]["dry_run"])
        with self.assertRaises(ValueError):
            dry_run(Client(),BQ,DAY,DAY+dt.timedelta(days=2))
        class Large:
            def query(self,*a,**k): return SimpleNamespace(total_bytes_processed=CAP+1)
        with self.assertRaises(RuntimeError): dry_run(Large(),BQ)

    def test_annual_estimate_is_not_an_execution(self):
        calls=[]
        class BQ:
            ScalarQueryParameter=staticmethod(lambda *a:a)
            QueryJobConfig=staticmethod(lambda **k:k)
        class Client:
            def query(self,sql,**kw):
                calls.append(kw)
                return SimpleNamespace(total_bytes_processed=1000)
        result=annual_dry_run(Client(),BQ)
        self.assertEqual(result["start"],"2025-12-01")
        self.assertEqual(result["end_exclusive"],"2026-12-01")
        self.assertEqual(len(calls),1)
        self.assertTrue(calls[0]["job_config"]["dry_run"])
