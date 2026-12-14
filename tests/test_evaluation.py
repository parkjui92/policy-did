import json
import tempfile
import unittest
from pathlib import Path

from policy_did import write_evaluation


class Evaluation(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.out = Path(directory.name)
        self.gate = dict(status="PASS", design_sha="a", data_sha="b", outcome="y",
                         log_outcome=False, comparison="never_treated", method="cs", items=[])
        self.est = dict(method="cs", design_sha="a", data_sha="b", comparison="never_treated",
                        gate_status="PASS", engine="fixture", overall=dict(att=2, se=0.2))

    def test_no_automatic_causal_claim(self):
        self.assertEqual(write_evaluation(self.gate,self.out)["state"], "design_only")
        self.assertEqual(write_evaluation(self.gate,self.out,self.est)["causal_claim"], "review")
        self.gate.update(status="WARN", items=[dict(id="G5", severity="WARN", say="check")])
        self.est.update(gate_status="WARN")
        r = write_evaluation(self.gate,self.out,self.est)
        self.assertEqual(r["causal_claim"], "review_with_limits")
        self.assertEqual(r["reasons"][0]["id"], "G5")

    def test_blocked(self):
        write_evaluation(self.gate,self.out,self.est)
        self.gate.update(status="FAIL")
        write_evaluation(self.gate,self.out,self.est)
        r = json.loads((self.out/"evaluation.json").read_text())
        self.assertIsNone(r["estimate"])
        self.assertEqual(r["state"],"blocked")

    def test_stale(self):
        for key in ("design_sha","data_sha","method","gate_status","comparison"):
            with self.assertRaises(SystemExit):
                write_evaluation(self.gate,self.out,dict(self.est,**{key:"other"}))
            self.assertIsNone(json.loads((self.out/"evaluation.json").read_text())["estimate"])

    def test_incomplete(self):
        for se in (None,-1,float("nan"),True):
            self.est["overall"]["se"]=se
            self.assertEqual(write_evaluation(self.gate,self.out,self.est)["state"],"incomplete")
