"""A registered horizon needs uncertainty for its own mean."""
import tempfile
import unittest
from pathlib import Path

import policy_did as pd


class TestHorizon(unittest.TestCase):
    def report(self, effects, *, horizon=(0, 1), direction="zero", summaries=(), few=False,
               method="cs", overall=None):
        d = pd.Design("Test", "Effect?", {"unit": "region", "outcome": "y"}, {},
                      [pd.Hypothesis("H1", "y", direction, list(horizon), "Effect")],
                      {}, {"method": method})
        items = [{"id": "G4", "severity": "WARN", "say": "small sample"}] if few else []
        gate = dict(items=items, design="design.yaml", data_sha="data", design_sha="design",
                    checked_at="now", status="WARN" if few else "PASS")
        est = dict(engine="mock", overall=overall or {"att": 9.0, "se": 0.01},
                   dynamic=[dict(rel=i, att=a, se=s) for i, (a, s) in enumerate(effects)],
                   horizon_means=list(summaries))
        with tempfile.TemporaryDirectory() as folder:
            md = pd.build_report(d, gate, est, Path(folder), Path("data.csv"))
        return next(line for line in md.splitlines() if line.startswith("| H1 "))

    def test_opposite_effects_and_missing_errors(self):
        for se in (0.1, None, 0.0):
            with self.subTest(se=se):
                row = self.report([(1, se), (-1, se)])
                self.assertIn("평균 0 ", row)
                self.assertIn("판정 보류", row)
                self.assertNotIn("0과 구분", row)
                self.assertNotIn("구간이 0을 포함", row)

    def test_no_inference_from_individual_periods(self):
        for se in (0.1, None):
            row = self.report([(1, 0.1), (2, se)], direction="positive")
            self.assertIn("방향 일치", row)
            self.assertIn("판정 보류", row)

    def test_joint_se_only_for_exact_horizon_and_mean(self):
        effects = [(1, 0.1), (2, 0.1)]
        exact = dict(start=0, end=1, att=1.5, se=0.2)
        self.assertIn("0과 구분", self.report(effects, summaries=[exact]))
        self.assertIn("구간이 0을 포함", self.report(effects, summaries=[dict(exact, se=1)]))
        for key, bad in (("start", 1), ("end", 2), ("att", 1.3), ("se", None),
                         ("se", -1), ("se", float("nan"))):
            with self.subTest(key=key, bad=bad):
                self.assertIn("판정 보류", self.report(effects, summaries=[{**exact, key: bad}]))
        self.assertIn("판정 보류", self.report(effects, summaries=[exact], few=True))

    def test_partial_or_absent_horizon_never_borrows_overall(self):
        for effects in ([(1, 0.01)], [(1, 0.01), (None, None)], []):
            row = self.report(effects)
            self.assertIn("판정 보류", row)
            self.assertNotIn("전체 ATT", row)
            self.assertNotIn("0과 구분", row)

    def test_single_period_uses_its_own_se(self):
        for se in (None, 0.0, -1, float("nan"), float("inf")):
            row = self.report([(1, se)], horizon=(0, 0))
            self.assertIn("판정 보류", row)
            self.assertNotIn("0과 구분", row)
        self.assertIn("0과 구분", self.report([(1, 0.1)], horizon=(0, 0)))
        self.assertIn("구간이 0을 포함", self.report([(0, 0.1)], horizon=(0, 0)))
        self.assertIn("판정 보류", self.report([(1, 0.1)], horizon=(0, 0), few=True))

    def test_static_estimator_retains_its_own_interval(self):
        row = self.report([], method="synthdid", horizon=(0, 0))
        self.assertIn("전체 ATT", row)
        self.assertIn("0과 구분", row)
        no_se = self.report([], method="synthdid", overall={"att": 1, "se": None})
        self.assertIn("판정 보류", no_se)
