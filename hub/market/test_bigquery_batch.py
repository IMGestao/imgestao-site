import datetime as dt
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from hub.market.bigquery_batch import run_batch, days_between, MAX_BYTES

class BatchTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ledger=Path(self.tmp.name)/"ledger.sqlite"
        self.start=dt.date(2026,11,1)
        self.end=dt.date(2026,11,3)
        self.query=Mock(side_effect=self.answer)
    def answer(self,client,bq,day,execute,cap):
        return {"gal_date":day.isoformat(),"status":"index_diagnostic_only" if execute else "dry_run_only",
                "billed_bytes":min(cap,100) if execute else None,"sources":[] if execute else None,
                "publishable":False}
    def batch(self,**kwargs):
        args=dict(project="im-knowledge-hub",start=self.start,end=self.end,query=self.query)
        args.update(kwargs)
        return run_batch(None,None,**args)
    def live(self,**kwargs):
        args=dict(execute=True,ledger=self.ledger,budget=300,month_approved=True,cap=150)
        args.update(kwargs)
        return self.batch(**args)
    def test_dry_only(self):
        result=self.batch()
        self.assertEqual(len(result["days"]),3)
        self.assertFalse(result["publishable"])
        self.assertTrue(all(not c.args[3] for c in self.query.call_args_list))
        self.assertFalse(self.ledger.exists())
    def test_resume_no_duplicate_query(self):
        self.assertEqual(self.live()["ledger_reserved_or_billed_bytes"],300)
        result=self.live()
        self.assertEqual(self.query.call_count,3)
        self.assertTrue(all(r["reused_checkpoint"] for r in result["days"]))
    def test_budget_and_per_day_cap(self):
        result=self.live(budget=120)
        self.assertEqual(result["status"],"budget_exhausted")
        self.assertEqual(result["days_not_attempted"],1)
        self.assertEqual([c.args[4] for c in self.query.call_args_list],[120,20])
    def test_uncertain_job_not_retried(self):
        self.query.side_effect=TimeoutError()
        result=self.live()
        self.assertEqual(result["status"],"unresolved_reservation")
        self.assertEqual(result["ledger_reserved_or_billed_bytes"],150)
        with self.assertRaises(RuntimeError):
            self.live()
        self.assertEqual(self.query.call_count,1)
    def test_dry_cap_releases_reservation(self):
        self.query.side_effect=lambda *args: {"status":"blocked_cost_cap","sources":None}
        r=self.live()
        self.assertEqual(r["status"],"blocked_cost_cap")
        self.assertEqual(r["ledger_reserved_or_billed_bytes"],0)
    def test_invalid_billing_retains_reservation(self):
        self.query.side_effect=lambda *args: {"status":"index_diagnostic_only","billed_bytes":151}
        self.assertEqual(self.live()["status"],"unresolved_reservation")
    def test_live_requires_approval(self):
        with self.assertRaises(ValueError):
            self.live(month_approved=False)
        with self.assertRaises(ValueError):
            self.batch(execute=True)
        self.query.assert_not_called()
    def test_ledger_budget_immutable(self):
        self.live(end=self.start)
        with self.assertRaises(ValueError):
            self.live(budget=400)
    def test_scope(self):
        with self.assertRaises(ValueError):
            days_between(self.start,dt.date(2026,12,1))
        with self.assertRaises(ValueError):
            self.batch(cap=MAX_BYTES+1)
