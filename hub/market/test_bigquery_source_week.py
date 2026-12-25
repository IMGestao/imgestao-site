import unittest
from unittest.mock import Mock,patch
from hub.market import bigquery_source_discovery as daily
from hub.market import bigquery_source_week as week
from hub.market import source_discovery_vocabulary as vocabulary
from hub.market import source_discovery_private as private
from hub.market.dropbox_market_validate import validate

def row(host, hits=1):
    r={"host":host,"indexed_rows":5,"distinct_urls":3,"with_title":3,"any_topic":hits,
       "axis_1":0,"axis_2":0,"axis_3":hits,"observed_days":3,"candidate_days":2 if hits else 0}
    r.update({f"t{i:02}":hits if i==13 else 0 for i in range(1,20)})
    return r

class WeekTests(unittest.TestCase):
    def test_vocabulary_preserves_all_topics_and_grows(self):
        old=daily.terms()
        new=vocabulary.terms()
        self.assertEqual(set(old),set(new))
        self.assertTrue(all(set(old[k])<set(new[k]) for k in old))
        self.assertEqual(len(vocabulary.LANGUAGES),6)
    def test_window_and_distinct(self):
        sql,params=week.query_spec()
        self.assertEqual((week.END-week.START).days,7)
        self.assertIn("date < TIMESTAMP(@end)",sql)
        self.assertIn("COUNT(DISTINCT index_day)",sql)
        self.assertIn("COUNT(DISTINCT url)",sql)
        self.assertEqual(len(params),23)
    def test_full_hosts_and_regularities(self):
        r=week.summarize([row("a"),row("b",0)])
        self.assertEqual(len(r["all_hosts"]),2)
        self.assertEqual(len(r["candidates"]),1)
        self.assertEqual(r["candidate_hosts_by_active_days"]["2"],1)
        self.assertFalse(r["publishable"])
    def test_invalid_days(self):
        r=row("a")
        r["candidate_days"]=8
        with self.assertRaises(ValueError):
            week.summarize([r])
    def test_wrong_account(self):
        client=Mock()
        client.rpc.return_value={"email":"imgestao@outlook.com"}
        with self.assertRaises(RuntimeError):
            validate(client)
        client.content.assert_not_called()
    @patch.object(private,"verified_client")
    def test_verified_persist(self,client_fn):
        client=client_fn.return_value
        data=b"test"
        client.content.side_effect=[b'{"id":"id:1","size":4}',data]
        private.persist(data)
        client.content.assert_any_call("files/upload",private.TARGET,data)
        client.content.assert_any_call("files/download","id:1")
    @patch.object(private,"verified_client")
    def test_readback_mismatch(self,client_fn):
        client_fn.return_value.content.side_effect=[b'{"id":"id:1","size":4}',b"bad!"]
        with self.assertRaises(RuntimeError):
            private.persist(b"test")
    @patch.object(private,"verified_client")
    def test_existing_blocks_query(self,client_fn):
        client_fn.return_value.rpc.return_value={}
        with self.assertRaises(RuntimeError):
            private.preflight()
        client_fn.return_value.content.assert_not_called()

if __name__=="__main__":
    unittest.main()
