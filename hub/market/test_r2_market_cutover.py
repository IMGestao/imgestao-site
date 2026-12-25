import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import Mock,patch
from hub.market import r2_market_cutover as m

class MemoryStore:
    def __init__(self): self.data={}
    def put_new(self,key,data):
        if key in self.data:
            exc=RuntimeError("conflict")
            exc.response={"ResponseMetadata":{"HTTPStatusCode":412}}
            raise exc
        self.data[key]=data
    def read(self,key): return self.data[key]

class CutoverTests(unittest.TestCase):
    def setUp(self):
        self.artifacts=(("Bronze/Mercado/a","bronze/market/a",1,m.sha(b"a")),
                        ("Silver/Mercado/b","silver/market/b",1,m.sha(b"b")))
    @patch.object(m,"validate")
    def test_copy_resume_and_manifest(self,validate):
        source=Mock()
        source.content.side_effect=[b"a",b"b",b"a",b"b"]
        store=MemoryStore()
        with patch.object(m,"ARTIFACTS",self.artifacts):
            self.assertEqual(m.migrate(source,store)["verified_objects"],2)
            self.assertEqual(m.migrate(source,store)["verified_objects"],2)
            m.assert_ready(store)
            self.assertEqual(len(store.data),3)
    @patch.object(m,"validate")
    def test_source_mismatch_blocks_all_writes(self,validate):
        source=Mock()
        source.content.side_effect=[b"a",b"x"]
        store=MemoryStore()
        with patch.object(m,"ARTIFACTS",self.artifacts):
            with self.assertRaises(RuntimeError): m.migrate(source,store)
        self.assertEqual(store.data,{})
    @patch.object(m,"validate",side_effect=RuntimeError("wrong account"))
    def test_wrong_account(self,validate):
        source=Mock()
        store=MemoryStore()
        with self.assertRaises(RuntimeError): m.migrate(source,store)
        source.content.assert_not_called()
        self.assertEqual(store.data,{})
    def test_collision_with_different_content(self):
        store=MemoryStore()
        store.data["x"]=b"old"
        with self.assertRaises(RuntimeError): m.create_verified(store,"x",b"new")
        self.assertEqual(store.data["x"],b"old")
    def test_manifest_missing_blocks_history(self):
        with self.assertRaises(KeyError): m.assert_ready(MemoryStore())
    def test_wrong_bucket(self):
        with self.assertRaises(ValueError): m.MarketR2ObjectStore(Mock(),"academic")
    @patch.dict("os.environ",{},clear=True)
    def test_privacy_confirmation_required(self):
        with self.assertRaises(RuntimeError): m.build_store()
    @patch.dict("os.environ",{"R2_MARKET_PRIVATE_CONFIRMED":"yes"},clear=True)
    def test_credentials_required(self):
        with self.assertRaises(RuntimeError): m.build_store()

    @patch.dict("os.environ",{"R2_MARKET_PRIVATE_CONFIRMED":"yes", "R2_MARKET_ACCOUNT_ID":"not-an-account-id",
        "R2_MARKET_ACCESS_KEY_ID":"test-key","R2_MARKET_SECRET_ACCESS_KEY":"test-secret"},clear=True)
    def test_invalid_account_id_diagnosed_without_value(self):
        out=StringIO()
        with redirect_stdout(out), self.assertRaises(SystemExit):
            m.main()
        self.assertIn("invalid Cloudflare account identifier",out.getvalue())
        self.assertNotIn("not-an-account-id",out.getvalue())
        self.assertNotIn("test-secret",out.getvalue())

    @patch.object(m,"build_store",side_effect=RuntimeError("private-sensitive-value"))
    def test_unknown_error_not_exposed(self,build):
        out=StringIO()
        with redirect_stdout(out), self.assertRaises(SystemExit):
            m.main()
        self.assertIn("MARKET_R2_CUTOVER_BLOCKED RuntimeError",out.getvalue())
        self.assertNotIn("private-sensitive-value",out.getvalue())

if __name__=="__main__": unittest.main()
