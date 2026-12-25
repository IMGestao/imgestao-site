import unittest
from hub.market import market_qualification as v1
from hub.market import market_qualification_v2 as v2

def row(host,state="unresolved",old=None,official=None):
    return dict(host=host,qualification_status=state,priority="recurrent",candidate_urls=2,
        score_partial_85=40,directory_evidence=old or [],monitoring_enabled=False,official_review_evidence=official)
def report(rows):
    return dict(edition=v1.EDITION,candidates=rows,publishable=False,catalog_approved=False,approved_sources=[],active_sources=0)
def directory(source,records):
    return dict(source=source,status="ok",records=records)
def ev(host,source,root=True,country=None):
    return dict(host=host,source=source,site="https://"+host,root_match=root,country_hint=country)

class V2Tests(unittest.TestCase):
    def test_add_new_evidence_country_stays_pending(self):
        r=v2.enrich(report([row("news.example")]),[directory("crosswire",[
            ev("news.example","crosswire",country="Brazil")])],1,2)
        self.assertEqual(r["new_editorial_signals"],1)
        self.assertEqual(r["domains_with_country_hints"],1)
        self.assertEqual(r["candidates"][0]["country_status"],"pending")
        self.assertFalse(r["candidates"][0]["monitoring_enabled"])
    def test_prior_exclusion_preserved(self):
        r=v2.enrich(report([row("x.example","excluded_verified_consultancy")]),[
            directory("crosswire",[ev("x.example","crosswire")])],1,2)
        self.assertEqual(r["candidates"][0]["qualification_status"],"excluded_verified_consultancy")
    def test_consulting_subtype_blocks_editorial(self):
        r=v2.enrich(report([row("x.example","editorial_directory_evidence")]),[
            directory("consulting_subtypes",[ev("x.example","consulting_subtypes")])],1,2)
        self.assertEqual(r["candidates"][0]["qualification_status"],"blocked_consultancy_signal")
    def test_same_wikidata_not_independent(self):
        old=[{"group":"news","root_match":True}]
        r=v2.enrich(report([row("x.example","editorial_directory_evidence",old)]),[
            directory("news_subtypes",[ev("x.example","news_subtypes")])],1,2)
        self.assertEqual(r["editorial_matches_multiple_evidence_families"],0)
    def test_two_families(self):
        r=v2.enrich(report([row("x.example","editorial_directory_evidence",[
            {"group":"news","root_match":True}])]),[directory("hf_outlets",[ev("x.example","hf_outlets")])],1,2)
        self.assertEqual(r["editorial_matches_multiple_evidence_families"],1)
    def test_path_only_does_not_promote(self):
        r=v2.enrich(report([row("x.example")]),[directory("crosswire",[
            ev("x.example","crosswire",root=False)])],1,2)
        self.assertEqual(r["candidates"][0]["qualification_status"],"institutional_or_path_signal")
    def test_conflicting_academic(self):
        r=v2.enrich(report([row("x.example","noneditorial_directory_signal",[
            {"group":"academic","root_match":True}])]),[directory("crosswire",[ev("x.example","crosswire")])],1,2)
        self.assertEqual(r["candidates"][0]["qualification_status"],"conflicting_identity_review")
    def test_invalid_reconciliation(self):
        with self.assertRaises(ValueError): v2.enrich(report([row("x.example")]),[],2,2)
    def test_subtype_query_has_no_private_domains(self):
        q=v2.subtype_query(v1.GROUPS["news"])
        self.assertIn("wdt:P279+",q)
        self.assertNotIn("LIMIT",q)
    def test_invalid_static_record(self):
        with self.assertRaises(ValueError): v2.static_directory("hf_outlets",b"Country,URL\nBrazil,https://x.example\n")

if __name__=="__main__": unittest.main()
