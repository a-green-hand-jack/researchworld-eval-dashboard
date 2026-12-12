"""Unit/geometry fixtures for handling exact limits and zero releases, not results."""

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import pymupdf

from presentation.check_pdf import check_pdf
from presentation.release import Decision, PairedContrast, PolicyPoint, render_release
from presentation.style import Estimate


class ReleaseTest(TestCase):
    primary = PolicyPoint("Boundary", 100, 65, 1, Estimate(0.65, 0.55, 0.75), Estimate(1 / 65, 0.01, 0.09))
    global_ = PolicyPoint("Global", 100, 68, 2, Estimate(0.68, 0.58, 0.78), Estimate(2 / 68, 0.01, 0.10))
    decision = Decision("Boundary", 0.05, 0.50, 0.08, 0.56, 0.005, 0.75, "inconclusive")
    contrast = PairedContrast("Global", Estimate(-0.02, -0.03, 0.05), Estimate(-0.01, -0.02, 0.01),
                              Estimate(-0.03, -0.05, 0.06))

    def test_verdict_uses_full_precision_and_strict_risk_target(self) -> None:
        replace(self.decision, risk_upper_95=0.05).check(self.primary)
        replace(self.decision, risk_upper_95=0.04999, coverage_lower_95=0.5, verdict="pass").check(self.primary)
        with self.assertRaisesRegex(ValueError, "does not match locked rule"):
            replace(self.decision, risk_upper_95=0.05, verdict="pass").check(self.primary)

    def test_zero_releases(self) -> None:
        no_release = PolicyPoint("Boundary", 100, 0, 0, Estimate(0.0), Estimate(None))
        bounded_failure = replace(self.decision, risk_upper_95=None, risk_lower_975=None, coverage_lower_95=0,
                                  coverage_upper_975=0.04, verdict="out of spec")
        bounded_failure.check(no_release)
        with self.assertRaisesRegex(ValueError, "no-release risk must be undefined"):
            replace(no_release, risk=Estimate(0.0))

    def test_figure_geometry_with_zero_release_comparator(self) -> None:
        points = [self.primary, self.global_, replace(self.primary, label="Gap only"),
                  replace(self.primary, label="Random"),
                  PolicyPoint("Always valid", 100, 99, 4, Estimate(0.99), Estimate(4 / 99)),
                  PolicyPoint("Half-cap agree", 100, 0, 0, Estimate(0.0), Estimate(None))]
        with TemporaryDirectory() as tmp:
            output = Path(tmp) / "release-fixture.pdf"
            render_release(points, self.decision, self.contrast, output)
            check_pdf(output, min_tex_pt=9.0, width_in=5.5)
            with pymupdf.open(output) as pdf:
                text = pdf[0].get_text()
                for key in ("100 attempts per policy", "95% risk upper", "Wrong releases (% of releases)",
                            "Boundary minus Global", "inconclusive", "Half-cap agree"):
                    self.assertIn(key, text)
