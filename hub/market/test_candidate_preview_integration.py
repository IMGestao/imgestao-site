import json
import tempfile
import unittest
from pathlib import Path
from hub.market.candidate_preview_integration import (
    CANDIDATES, EXPECTED_BASE, SOURCE_SHA, VALIDATION_RUN,
    agency_catalog, extend_manifest, verified_ready,
)

def summaries():
    return [dict(agency=spec[0], samples=227 if index==0 else 0,
        counts={"technical_ready":227} if index==0 else {})
        for index, spec in enumerate(CANDIDATES)]

def rows():
    return [dict(status="technical_ready", issues=[], already_in_annual=False,
        url=f"https://english.news.cn/20260101/story{index}/c.html",
        title="France and Brazil sign trade accord", agencies=["xinhua"],
        region="EU", primary_countries=["FR"], secondary_countries=["BR"],
        geography_method="primary_subject", published_at="2026-01-01T12:00:00Z",
        observed_at="2026-12-23T10:00:00Z", date_basis="publication")
        for index in range(227)]

def baseline():
    return dict(total=EXPECTED_BASE, periodEnd="2026-12-22",
        agencies=[dict(id=code,name=code) for code in ("afp","reuters","ap","efe","agencia_brasil","dpa")],
        months=[f"2026-{month:02d}" for month in range(1,13)],
        cells=[[0,1,"XX",EXPECTED_BASE]],
        files={"0:XX":{"count":EXPECTED_BASE,"chunks":[{"file":"baseline.json.gz","count":EXPECTED_BASE,"sha256":"0"*64}]}},
        evidence={key:EXPECTED_BASE if key=="insufficient" else 0 for key in
            ("context","reviewed","structured","event_location","primary_subject","context_refined","ambiguous","insufficient")},
        refinement=dict(previousAmbiguous=0,resolved=0))

class CandidatePreviewTests(unittest.TestCase):
    def test_validated_only_and_source_provenance(self):
        report=dict(source_sha256=SOURCE_SHA, records=[None]*304, technical_ready=rows())
        summary=dict(source_sha256=SOURCE_SHA, run_id=VALIDATION_RUN,
            unique_technical_ready=227, already_in_annual=0)
        self.assertEqual(len(verified_ready(report,summary)),227)
        report["technical_ready"][0]["status"]="review"
        with self.assertRaises(ValueError):
            verified_ready(report,summary)

    def test_mask_extension_and_no_double_count(self):
        with tempfile.TemporaryDirectory() as directory:
            value,changed=extend_manifest(baseline(),rows(),summaries(),set(),Path(directory),"123")
            self.assertTrue(changed)
            self.assertEqual(value["total"],921327)
            self.assertEqual(len(value["agencies"]),20)
            self.assertEqual(sum(c[3] for c in value["cells"]),921327)
            new=next(c for c in value["cells"] if c[2]=="EU")
            self.assertEqual(new,[0,64,"EU",227])
            self.assertEqual(value["evidence"]["primary_subject"],227)
            self.assertEqual(value["refinement"]["resolved"],227)
            self.assertEqual(value["files"]["0:XX"]["count"],EXPECTED_BASE)
            before=json.dumps(value,sort_keys=True)
            again,changed=extend_manifest(value,rows(),summaries(),set(),Path(directory),"123")
            self.assertFalse(changed)
            self.assertEqual(json.dumps(again,sort_keys=True),before)

    def test_overlap_is_blocked(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                extend_manifest(baseline(),rows(),summaries(),{rows()[0]["url"]},Path(directory),"123")

    def test_unavailable_agencies_are_identified(self):
        result=agency_catalog(baseline()["agencies"],summaries())
        self.assertEqual(len(result),20)
        self.assertTrue(next(a for a in result if a["id"]=="xinhua")["enabled"])
        self.assertFalse(next(a for a in result if a["id"]=="kyodo")["enabled"])

if __name__=="__main__":
    unittest.main()
