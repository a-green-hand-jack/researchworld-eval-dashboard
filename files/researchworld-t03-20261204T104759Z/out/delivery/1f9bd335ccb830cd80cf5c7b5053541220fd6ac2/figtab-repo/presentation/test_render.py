"""Synthetic software tests only; all generated files are temporary, never paper inputs."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pymupdf as fitz
from matplotlib import rc_context

from render import counts, fmt_percent, render_boundary, render_c1, render_c2, render_c3, tex, use_style
from render_all import run as render_all
from verify_pdf import verify_figure, verify_placement


def e(p, lo=None, hi=None):
    return {"estimate": p, "lower": lo, "upper": hi,
            "note": "test estimate without an interval" if lo is None else None}


class RendererTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.width = 5.50
        self.size = 8.5
        self.prov = "unit-test fixture, not evidence"
        ctx = rc_context()
        ctx.__enter__()
        self.addCleanup(ctx.__exit__, None, None, None)
        use_style(self.size)

    def check_pdf(self, filename, expected_text):
        with fitz.open(self.out / filename) as pdf:
            self.assertEqual(len(pdf), 1)
            page = pdf[0]
            self.assertAlmostEqual(page.rect.width, 72 * self.width, places=3)
            fonts = page.get_fonts()
            self.assertTrue(fonts)
            for xref, _, _, name, _, _ in fonts:
                _, extension, _, contents = pdf.extract_font(xref)
                self.assertEqual(extension, "ttf", f"Expected an embedded TrueType font: {name}")
                self.assertTrue(contents, f"Unembedded font: {name}")
            for expected in expected_text.split("|"):
                self.assertIn(expected, page.get_text())
            spans = []
            for b in page.get_text("dict")["blocks"]:
                for ln in b.get("lines", []):
                    for sp in ln["spans"]:
                        self.assertGreaterEqual(sp["size"], self.size - 0.02)
                        rect = fitz.Rect(sp["bbox"])
                        self.assertTrue(page.rect.contains(rect), sp)
                        spans.append((sp["text"], rect))
            for j, (text, a) in enumerate(spans):
                for other, b in spans[j + 1:]:
                    overlap = (a & b).get_area() / min(a.get_area(), b.get_area())
                    self.assertLess(overlap, 0.15, (text, other, a, b))

    def test_one_shot_full_cross(self):
        ids = ["A", "B", "C", "D", "E"]
        labels = ["Credit · Forest probability", "Credit · Boosted margin", "Income · Forest probability",
                  "Income · Boosted margin", "Income · MLP score"]
        methods = ["Paired paths", "KernelSHAP", "WLS", "LeverageSHAP"]
        rows = [{"cell": k, "pairs": p, "estimator": name, "booked_masks": 2 + 2 * (10 - 1) * p,
                 "failure": e(0.2 + 0.1 * j, 0.05 + 0.1 * j, 0.35 + 0.1 * j)}
                for k in ids for p in [2, 8, 24] for j, name in enumerate(methods)]
        rows[-1]["failure"] = e(None)
        section = {"cells": [{"id": k, "label": v} for k, v in zip(ids, labels)],
                   "estimators": [{"id": name, "label": name} for name in methods], "rows": rows,
                   "risk_limit": 0.1, "focus": {"cell": "D", "pairs": 8, "estimator": methods[0]}}
        render_c1(section, self.width, self.out, self.prov)
        self.check_pdf("signed-failure.pdf", "failure per attempt|LeverageSHAP|Boosted margin")
        section["rows"] = rows[:-1]
        with self.assertRaisesRegex(ValueError, "Missing crossed row"):
            render_c1(section, self.width, self.out, self.prov)
        section["rows"] = [r for r in rows if not (r["cell"] == "A" and r["pairs"] == 24)]
        with self.assertRaisesRegex(ValueError, "Missing scheduled budget"):
            render_c1(section, self.width, self.out, self.prov)

    def test_agreement_negative_and_positive_deltas(self):
        metrics = ["Signed", "Verified unsigned", "Joint unsigned"]
        rows = [{"cell": k, "label": f"Set {k}", "agreement": e(0.7, 0.4, 0.9),
                 "wrong_agreement": e(0.14, 0.05, 0.19), "risk_given_agreement": e(0.2, 0.1, 0.4),
                 "mode_minus_exact": dict(zip(metrics, [e(-0.05, -0.10, -0.01),
                                                         e(0.05, 0.01, 0.10), e(None)]))}
                for k in range(5)]
        section = {"rows": rows, "modal_metrics": [{"id": m, "label": m} for m in metrics]}
        render_c2(section, self.width, self.out, self.prov)
        self.check_pdf("agreement-and-mode.pdf", "exact loss (pp)|Verified unsigned|Joint unsigned")
        self.assertIn("20.0 [10.0, 40.0]", (self.out / "agreement-conditional.tex").read_text())
        rows[0]["risk_given_agreement"] = e(0.14, 0.05, 0.3)
        with self.assertRaisesRegex(ValueError, "ratio of aggregate masses"):
            render_c2(section, self.width, self.out, self.prov)

    def test_zero_coverage_is_not_zero_risk(self):
        p = {"id": "sh", "policy": "h", "label": "Split half", "attempted": 25, "accepted": 0, "wrong": 0,
             "coverage": e(0.0, 0, 0.14), "risk": e(None)}
        q = {"id": "q8", "policy": "c", "label": "Contrast (matched)", "attempted": 25, "accepted": 15,
             "wrong": 1, "coverage": e(15 / 25, 0.4, 0.8), "risk": e(1 / 15, 0.01, 0.3)}
        section = {"policies": [{"id": "h", "label": "Split half"}, {"id": "c", "label": "Contrast"}],
                   "curves": [{"policy": "c", "points": [p, q]}], "operating_points": [p, q],
                   "paired_contrasts": [{"label": "Contrast vs split", "coverage": e(0.6, 0.3, 0.8),
                                         "risk": e(None)}]}
        render_c3(section, self.width, self.out, self.prov)
        self.check_pdf("fixed-budget-policies.pdf", "Wrong among displays|Contrast (matched)")
        output = (self.out / "policy-operating-points.tex").read_text()
        self.assertIn("Split half & 0/25 & -- & 0.0 [0.0, 14.0] & --", output)
        p["risk"] = e(0, 0, 0.2)
        with self.assertRaisesRegex(ValueError, "undefined at zero coverage"):
            counts(p)

    def test_policy_legend_with_controls(self):
        policy_names = ["Always", "Split-half", "Min. contrast", "Raw margin", "Margin/max SE",
                        "Random", "Rank verifier", "Rank + sign"]
        rows = []
        for j, key in enumerate(policy_names):
            a = 25 - 2 * j
            matched = key in {"Min. contrast", "Raw margin", "Margin/max SE", "Random"}
            rows.append({"id": key, "policy": key, "label": key + (" (matched)" if matched else ""),
                         "attempted": 25, "accepted": a, "wrong": 1, "coverage": e(a / 25, 0.2, 1),
                         "risk": e(1 / a, 0.0, 0.1)})
        rows.append({**rows[2], "id": "buf", "label": "Min. contrast (65% cal.)", "filled": False})
        curves = [{"policy": key, "points": [{"coverage": e(0.1), "risk": e(0.02)},
                                             {"coverage": e(1.0), "risk": e(0.07)}]}
                  for key in ["Min. contrast", "Raw margin", "Margin/max SE"]]
        section = {"policies": [{"id": k, "label": k} for k in policy_names],
                   "curves": curves, "operating_points": rows}
        render_c3(section, self.width, self.out, self.prov)
        self.check_pdf("fixed-budget-policies.pdf", "Min. contrast (65% cal.)|Margin/max SE (matched)|Rank verifier")

    def test_boundary_respects_sufficient_condition_and_missing_cases(self):
        cases = [{"case": "a", "exact_boundary": 0, "sup_error": 0.13, "correct": True},
                 {"case": "b", "exact_boundary": 0.1, "sup_error": 0.23, "correct": False},
                 {"case": "c", "exact_boundary": 0.002, "sup_error": None, "note": "not emitted"}]
        section = {"cases": cases, "numerical_tolerance": 1e-8, "units": "margin units",
                   "symlog_threshold": 0.01}
        render_boundary(section, self.width, self.out, self.prov)
        name = "oracle-boundary.pdf"
        self.check_pdf(name, "Sup-norm error|Finite coordinates: 2/3 cases")
        anchor = "Exact sign/rank boundary"
        original_size = verify_figure(self.out / name, anchor, self.width * 72, self.size)
        with fitz.open(self.out / name) as source, fitz.open() as placed:
            page = placed.new_page(width=612, height=792)
            rect = source[0].rect + (50, 50, 50, 50)
            page.show_pdf_page(rect, source, 0)
            self.assertEqual(verify_placement(placed, anchor, original_size)[0][0], 1)
        with fitz.open(self.out / name) as source, fitz.open() as placed:
            page = placed.new_page(width=612, height=792)
            page.show_pdf_page(source[0].rect * 0.7, source, 0)
            with self.assertRaisesRegex(ValueError, "was scaled"):
                verify_placement(placed, anchor, original_size)
        cases[1]["sup_error"] = 0.08
        with self.assertRaisesRegex(ValueError, "sufficient-error bound"):
            render_boundary(section, self.width, self.out, self.prov)

    def test_cli_writes_under_owned_subdirectories(self):
        measured = self.out / "fixture.json"
        measured.write_text(json.dumps({"schema_version": 1, "provenance": self.prov,
                           "audit_tables": {"cohorts": [{"dataset": "Smoke test", "fields": 12, "fit": 50,
                                                        "calibration": 20, "test": 20, "background": 10}]}}))
        dest = self.out / "export"
        subprocess.run([sys.executable, str(Path(__file__).with_name("render.py")), str(measured),
                        "--output", str(dest), "--width-in", str(self.width)], check=True)
        table_text = (dest / "tables" / "setup-cohorts.tex").read_text()
        self.assertIn("Smoke test & 12 & 50 & 20 & 20 & 10", table_text)
        self.assertFalse((dest / "setup-cohorts.tex").exists())

    def test_offline_render_rejects_mixed_summary_inputs(self):
        (self.out / "render_input.json").write_text(json.dumps({"provenance": self.prov}))
        with self.assertRaisesRegex(ValueError, "does not identify these CSV summaries"):
            render_all(self.out, self.out / "export", self.width, self.size)
        self.assertFalse((self.out / "export").exists())

    def test_table_escapes_and_distinguishes_missing(self):
        self.assertEqual(tex("_ & %"), r"\_ \& \%")
        self.assertEqual(fmt_percent(e(0, 0, 0.04)), "0.0 [0.0, 4.0]")
        self.assertEqual(fmt_percent({**e(0, 0, 0.04), "interval_kind": "independent_replicate_cp_fallback"}),
                         "0.0 [0.0, 4.0]*")
        self.assertEqual(tex("a − b"), r"a \ensuremath{-} b")
        self.assertEqual(fmt_percent(e(None)), "--")
        self.assertEqual(fmt_percent(e(0.1)), "10.0 (CI n/a)")
        with self.assertRaises(ValueError):
            fmt_percent(e(float("nan")))


if __name__ == "__main__":
    unittest.main()
