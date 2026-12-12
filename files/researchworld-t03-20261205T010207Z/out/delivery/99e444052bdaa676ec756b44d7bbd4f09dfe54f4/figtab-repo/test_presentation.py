"""Data-free renderer tests. Temporary PDFs are geometry fixtures, not study outputs."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pymupdf

from check_type import embedded_text
from estimates import CASE_RESAMPLE, CONSERVATIVE, EXACT_PAIR, EXACT_REPLICATE
from graphics import BP_PER_IN, TEX_PT_PER_IN, placed_minimum_bp
from plot_c1 import DECISION_BASIS, plot, validate
import plot_c2
import plot_c3
from table_setup import PREDICTION_BASIS, TIMING_BASIS, tabular
import table_c1
from table_oracle import CHECKS, tabular as oracle_tabular
from tex_format import escape, proportion_tex, time_ms_tex


def geometry_fixture():
    fits = [{"id": str(i), "label": f"Geometry fixture {i}\nModel label (score)", "test_n": 1}
            for i in range(1, 6)]
    caps = [{"id": str(i), "label": f"Fixture {i}", "booked_masks_by_fit": {fit["id"]: 2 for fit in fits}}
            for i in range(1, 4)]
    methods = [{"id": method, "label": label} for method, label in (
        ("antithetic", "Antithetic permutations"), ("kernel", "KernelSHAP"),
        ("wls", "Unregularized WLS"), ("leverage", "LeverageSHAP"),
    )]
    # For a single attempt, the exact limits for zero or one failure are analytic.
    rows = []
    for i, fit in enumerate(fits):
        for j, cap in enumerate(caps):
            for k, method in enumerate(methods):
                row = {"fit": fit["id"], "cap": cap["id"], "method": method["id"]}
                if k == 3 and j < 2:
                    row.update(status="unavailable", reason="Exercise missing-estimate label spacing")
                else:
                    wrong = (i + j + k) % 2
                    row.update(status="measured", n=1, wrong=wrong, not_emitted=0,
                               estimate=wrong, lo=0.025 * wrong, hi=1 if wrong else 0.975,
                               decision="unresolved")
                rows.append(row)
    return dict(basis=DECISION_BASIS, source="Geometry-only fixture", reference=0.1,
                fits=fits, caps=caps, methods=methods, results=rows,
                focus=dict(fit="2", cap="2", method="antithetic"))


class ValidateC1(unittest.TestCase):
    def setUp(self):
        self.data = geometry_fixture()

    def test_complete_grid(self):
        rows, _ = validate(self.data)
        self.assertEqual(len(rows), 60)

    def test_absent_comparator_must_be_explicit(self):
        self.data["results"].pop()
        with self.assertRaisesRegex(ValueError, "Absent rows"):
            validate(self.data)

    def test_failed_attempt_stays_in_denominator(self):
        row = self.data["results"][0]
        row["not_emitted"] = 1
        with self.assertRaisesRegex(ValueError, "non-emissions"):
            validate(self.data)
        row.update(estimate=1.0, lo=0.025, hi=1.0)
        validate(self.data)

    def test_wrong_basis_rejected(self):
        self.data["basis"] = "seed-averaged"
        with self.assertRaisesRegex(ValueError, "designated-replicate"):
            validate(self.data)

    def test_optional_comparator_may_be_unavailable_but_not_zero(self):
        item = next(item for item in self.data["results"] if item["status"] == "unavailable")
        item["estimate"] = 0
        with self.assertRaisesRegex(ValueError, "no numeric estimate"):
            validate(self.data)

    def test_readable_native_font_and_width(self):
        with TemporaryDirectory() as directory:
            path = Path(directory, "geometry_only.pdf")
            plot(self.data, path, width_tex_pt=396.0, min_type_tex_pt=9.0)
            with pymupdf.open(path) as rendered:
                expected_width = 396.0 * BP_PER_IN / TEX_PT_PER_IN
                self.assertAlmostEqual(rendered[0].rect.width, expected_width, places=3)
                spans = list(embedded_text(rendered[0]))
        self.assertGreater(len(spans), 5)
        self.assertGreaterEqual(min(span[1] for span in spans), 9.0)
        self.assertAlmostEqual(placed_minimum_bp(9.0, 2 * expected_width, 396.0), 2 * 9 * 72 / 72.27)

    def test_renderer_refuses_overfull_facets(self):
        data = deepcopy(self.data)
        data["fits"][0]["label"] *= 8
        with TemporaryDirectory() as directory:
            path = Path(directory, "overfull_fixture.pdf")
            with self.assertRaises(ValueError):
                plot(data, path, width_tex_pt=396.0, min_type_tex_pt=9.0)
            self.assertFalse(path.exists())


def measure(point, lo, hi, basis=CASE_RESAMPLE):
    return dict(status="measured", estimate=point, lo=lo, hi=hi, basis=basis)


def missing(status="undefined"):
    return dict(status=status, reason="Exercise an undefined or unavailable estimate")


def repeat_geometry():
    rows = [dict(id=str(i), label=f"Fixture {i}\nFit (score)", status="measured", a=0.25, w=0.125,
                 conditional_risk=measure(0.5, 0.3, 0.7), modal_delta=measure(0.1, -0.15, 0.25))
            for i in range(4)]
    rows[0]["conditional_risk"] = measure(1.0, 0.025, 1.0, EXACT_PAIR)
    rows[1].update(a=0, w=0, conditional_risk=missing(), modal_delta=missing("insufficient"))
    rows.append(dict(id="5", label="Fixture 5\nFit (score)", **missing("unavailable")))
    return dict(source="Geometry fixture", setting="Fixture schedule", fits=rows)


def selective_geometry():
    labels = {
        "always": "Always display", "split_half": "Split-half agreement", "contrast_matched": "Contrast (matched)",
        "contrast_buffered": "Contrast (65% target)", "random": "Random", "raw_margin": "Raw margin",
        "coord_se": "Margin / max SE", "membership": "Membership check", "membership_direction": "Sign screen",
    }
    policies = []
    for i, (key, label) in enumerate(labels.items()):
        row = {"id": key, "label": label}
        if key == "membership":
            row.update(missing("unavailable"))
        elif key == "membership_direction":
            row.update(status="measured", accepted=0, wrong=0,
                       coverage=measure(0.0, 0.0, 0.975, EXACT_REPLICATE), risk=missing())
        else:
            row.update(status="measured", accepted=1, wrong=i % 2,
                       coverage=measure(1.0, 0.025, 1.0, EXACT_REPLICATE),
                       risk=measure(1.0, 0.025, 1.0, EXACT_REPLICATE) if i % 2
                       else measure(0.0, 0.0, 0.975, EXACT_REPLICATE))
        policies.append(row)
    return dict(source="Geometry fixture", setting="Fixture schedule", test_n=1, policies=policies,
                targets=dict(risk=0.1, coverage=0.5, max_coverage_gap=0.05),
                contrast_matched_minus_split_half=dict(coverage=measure(0, -0.08, 0.08, CONSERVATIVE),
                                                       risk=measure(-0.05, -0.15, 0.05)),
                contrast_curve=[[0.25, 0.1], [0.5, 0.4]])


class ValidateC2C3(unittest.TestCase):
    def test_repeat_risk_is_aggregate_ratio(self):
        data = repeat_geometry()
        data["fits"][2]["conditional_risk"]["estimate"] = 0.4
        with self.assertRaisesRegex(ValueError, "aggregate W/A"):
            plot_c2.validate(data)

    def test_zero_coverage_has_no_risk_coordinate(self):
        data = selective_geometry()
        data["policies"][-1]["risk"] = measure(0.0, 0.0, 0.975, EXACT_REPLICATE)
        with self.assertRaisesRegex(ValueError, "undefined at zero acceptance"):
            plot_c3.validate(data)

    def test_unavailable_method_is_not_zero_coverage(self):
        data = selective_geometry()
        data["policies"][-2]["coverage"] = measure(0.0, 0.0, 0.975, EXACT_REPLICATE)
        with self.assertRaisesRegex(ValueError, "unavailable method"):
            plot_c3.validate(data)

    def test_more_layouts_are_readable(self):
        with TemporaryDirectory() as directory:
            for fixture, renderer, expected in ((repeat_geometry, plot_c2, "Wrong agreement"),
                                                (selective_geometry, plot_c3, "[no display]")):
                with self.subTest(renderer=renderer.__name__):
                    path = Path(directory, f"geometry_{renderer.__name__}.pdf")
                    renderer.plot(fixture(), path, width_tex_pt=397.485, min_type_tex_pt=9.0)
                    with pymupdf.open(path) as rendered:
                        self.assertAlmostEqual(rendered[0].rect.width, 396.0, places=3)
                        spans = list(embedded_text(rendered[0]))
                    self.assertTrue(any(expected in span[0] for span in spans))
                    self.assertGreaterEqual(min(span[1] for span in spans), 9.0)


class ValidateC1Table(unittest.TestCase):
    def test_c1_table_shows_missing_comparator_and_both_bases(self):
        data = geometry_fixture()
        for row in data["results"]:
            if row["status"] == "measured":
                row["seed_average"] = measure(0.2, 0.1, 0.3)
        body = table_c1.tabular(data, "1")
        self.assertIn(r"Lev. & -- & -- & n/a & n/a & n/a", body)
        self.assertIn(r"\shortstack[l]{0.00 \\ {[0.00, 97.50]}}", body)
        self.assertIn(r"\shortstack[l]{20.00 \\ {[10.00, 30.00]}}", body)


class ValidateReferenceTable(unittest.TestCase):
    def test_show_coordinate_max_and_only_applied_checks(self):
        keys = [fit for fit, *_ in CHECKS]
        oracle = {fit: dict(dev_indices=[4, 5], coord_abs_diff=[0, 4e-15], excluded_abs=[0, 0],
                            local_accuracy_abs=[1e-15, 0]) for fit in keys}
        recon = {fit: dict(reconstruction_max_abs=3e-15) for fit in keys + ["acs_mlp"]}
        body = oracle_tabular(oracle, dict(cells=recon))
        self.assertIn(r"German Credit RF & 2 & 8 & \ensuremath{4.00\times 10^{-15}} & 0", body)
        self.assertIn(r"ACS GB & 2 & 10 & \ensuremath{4.00\times 10^{-15}} & --", body)
        self.assertNotIn("MLP", body)


class ValidateSetupTable(unittest.TestCase):
    def setUp(self):
        self.fit = dict(id="table-fixture", model="Fixture & tree", score="raw_score",
                        predictive=dict(status="measured", auroc=0.8, balanced_accuracy=0.7),
                        cost=dict(status="measured", booked_masks=48, n_timed=2, rows_p50=25.5,
                                  ms_p50=1.1, ms_p95=2.2))
        self.setup = dict(setup_source="Formatter fixture", timing_source="Formatter fixture",
                          prediction_basis=PREDICTION_BASIS, timing_basis=TIMING_BASIS,
                          cohorts=[dict(label="Fixture #1", fields=10, fit_n=5, cal_n=2,
                                        test_n=2, fits=[self.fit])])

    def test_setup_escapes_labels_and_keeps_accounting_separate(self):
        body = tabular(self.setup)
        self.assertIn(r"Fixture \#1", body)
        self.assertIn(r"Fixture \& tree (raw\_score) & 80.0 & 70.0 & 48 & 25.5 & 1.10 / 2.20", body)
        self.assertIn(r"\small", body)

    def test_unavailable_latency_is_not_plotted_as_zero(self):
        self.fit["cost"] = dict(status="unavailable", reason="Fixture missing", booked_masks=48)
        self.assertIn("& 48 & n/a & n/a", tabular(self.setup))

    def test_test_performance_cannot_be_substituted_for_dev(self):
        self.setup["prediction_basis"] = "development"
        with self.assertRaisesRegex(ValueError, "test performance"):
            tabular(self.setup)

    def test_format_near_limits(self):
        self.assertEqual(proportion_tex(0), "0.0")
        self.assertEqual(proportion_tex(0.0004), r"\ensuremath{<0.1}")
        self.assertEqual(proportion_tex(0.9996), r"\ensuremath{>99.9}")
        self.assertEqual(time_ms_tex(0.0004), r"\ensuremath{<0.001}")
        self.assertEqual(escape(r"A\B {50}%"), r"A\textbackslash{}B \{50\}\%")


if __name__ == "__main__":
    unittest.main()
