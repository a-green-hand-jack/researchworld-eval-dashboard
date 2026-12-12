"""Tests use formatter inputs and tiny PDF fixtures, not experiment results."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import pymupdf as fitz
import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt

from .attained import (GRID_METHODS, NOMINAL_GRID, AttainedCell, EnvelopePoint,
                       GridPoint, render_attained)
from .audit import AuditRow, render_audit
from .common import FULL_WIDTH_BP, Interval, axes_style, format_interval, format_pct, save_vector
from .ledgers import _slack, attained_solutions
from .mechanism import RANK_METHODS, FitRange, RankRow, render_mechanism
from .native import POLICY_KEY, WORLDS, Record, Stage, Table, select_policy, sha256
from .nominal import ABSOLUTE, CONTRASTS, SHAPES, SIZES, NominalStats, render_nominal
from .preflight import check_links, check_region, check_type1_fonts, main, verify_build
from .regenerate import audit_inputs, mechanism_inputs
from .supplement import _material_gap, fragment


class FormatTest(unittest.TestCase):
    def test_percentage_and_percentage_point_units(self):
        self.assertEqual(format_pct(0.912), "91.2")
        self.assertEqual(format_pct(0.02, signed=True), "+2.0")
        self.assertEqual(format_pct(-0.02, signed=True), "−2.0")

    def test_zero_and_missing_are_distinct(self):
        self.assertEqual(format_pct(-0.0, signed=True), "0.0")
        self.assertEqual(format_pct(None, signed=True), "—")
        self.assertEqual(format_pct(None, tex=True), r"\textemdash{}")
        self.assertEqual(format_interval(Interval(0, None, None)), "0.0")
        self.assertEqual(format_interval(Interval(None, 0, None)), "— [0.0, —]")
        self.assertEqual(format_interval(Interval(0.9, 0.87, 0.92)), "90.0 [87.0, 92.0]")

    def test_small_nonzero_values_preserve_sign(self):
        self.assertEqual(format_pct(-0.0002, signed=True), "−0.02")
        self.assertEqual(format_pct(-1e-10, signed=True), "−1.0×10⁻⁸")
        self.assertEqual(format_pct(1e-10, signed=True, tex=True), r"$+1.0\times 10^{\textstyle -8}$")

    def test_reject_invalid_evidence(self):
        for bad in (float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                format_pct(bad)
            with self.assertRaises(ValueError):
                Interval(bad, 0, 1)
        with self.assertRaises(ValueError):
            Interval(None, 0.9, 0.8)
        with self.assertRaises(ValueError):
            Interval(0, -0.02, 0.1).in_domain()


class AdapterTest(unittest.TestCase):
    def test_reject_smoke_or_digest_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            table_file = root / "policy.csv"
            table_file.write_text(",".join(POLICY_KEY) + "\nweak_diffuse,225,quota,90,30,30\n")
            marker = {"phase": "smoke", "world_reps": dict.fromkeys(WORLDS, 500),
                      "files": {"policy.csv": {"bytes": table_file.stat().st_size, "sha256": sha256(table_file)}}}
            (root / "complete.json").write_text(json.dumps(marker))
            with self.assertRaisesRegex(ValueError, "not smoke"):
                Stage(root)
            marker["phase"] = "main"
            (root / "complete.json").write_text(json.dumps(marker))
            stage = Stage(root)
            self.assertEqual(stage.table("policy.csv", POLICY_KEY).provenance()["rows"], 1)
            table_file.write_text(table_file.read_text().replace("quota", "other"))
            with self.assertRaisesRegex(ValueError, "digest disagrees"):
                stage.table("policy.csv", POLICY_KEY)

    def test_audit_input_selection_cannot_swap_radii(self):
        from csv import DictWriter

        keys = ("reference", "c0", "c1", "c2", "robust")
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "fixture.csv"
            with file.open("w") as stream:
                writer = DictWriter(stream, [*POLICY_KEY, *(k + s for k in keys for s in ("", "_lo", "_hi"))])
                writer.writeheader()
                for m in ("strict", "pooled_density", "quota"):
                    for d, e in {(30 if m == "quota" else -1, r) for r in (0, 10, 30, 60, 100)} | (
                        {(r, r) for r in (0, 10, 30, 60, 100)} if m == "quota" else set()
                    ):
                        level = (d + e + 2) / 205
                        vals = {k + s: level for k in keys for s in ("", "_lo", "_hi")}
                        writer.writerow(dict(world="weak_diffuse", n_cal=225, method=m, beta=90,
                                             rho_design=d, rho_eval=e) | vals)
            audit = audit_inputs(Table(file, POLICY_KEY), "weak_diffuse")
            self.assertEqual(audit.fixed["quota"][0].estimate, 32 / 205)
            self.assertEqual(audit.redesign[0].estimate, 2 / 205)
            self.assertEqual(audit.fixed["strict"][0].estimate, 1 / 205)
            self.assertEqual(audit.faces["quota"][0].estimate, 62 / 205)

    def test_beta_panel_uses_eligible_quantiles_not_full_held_out(self):
        class RankFixture:
            def select(self, *_):
                return Record(Path("rank"), 1, {
                    k + s: "0.1" for k in ("full", "planned_full", "fallback", "rounded_robust_slack")
                    for s in ("", "_lo", "_hi")
                })

        class FitFixture:
            def select(self, world, n, method, *rest):
                eligible = method != "rank_lattice"
                fields = dict(beta_n_eligible="8" if eligible else "1", n_outer="10",
                              beta_draws_per_outer="128" if eligible else "0")
                vals = {"observed": "0.50", "observed_eligible": "0.90", "beta_measured": "0.91"}
                fields.update({f"{name}_p{p}": val if eligible or name == "observed" else ""
                               for name, val in vals.items() for p in ("05", "50", "95")})
                return Record(Path("realized"), 1, fields)

        row = mechanism_inputs(RankFixture(), FitFixture(), "weak_diffuse")
        self.assertEqual(row.eligible, {"strict": 8, "quota": 8, "count_aware": 1})
        self.assertEqual(row.held_out["strict"], FitRange(.9, .9, .9))
        self.assertEqual(row.beta["strict"], FitRange(.91, .91, .91))
        self.assertIsNone(row.held_out["count_aware"])
        self.assertIsNone(row.beta["count_aware"])

    def test_csv_uses_explicit_design_and_evaluation_keys(self):
        header = ",".join(POLICY_KEY) + ",robust,robust_lo,robust_hi\n"
        body = ("weak_diffuse,225,quota,90,30,0,0.93,0.91,0.95\n"
                "weak_diffuse,225,quota,90,30,30,0.91,0.89,0.93\n"
                "weak_diffuse,225,strict,90,-1,30,0.94,0.92,0.96\n"
                "weak_diffuse,225,weighted_raw,90,30,30,0,,0.01\n")
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "fixture.csv"
            source.write_text(header + body, encoding="utf-8")
            t = Table(source, POLICY_KEY)
            self.assertEqual(t.provenance()["rows"], 4)
            self.assertEqual(select_policy(t, "weak_diffuse", 225, "quota", 90, 30, 0)
                             .interval("robust"), Interval(0.93, 0.91, 0.95))
            self.assertEqual(select_policy(t, "weak_diffuse", 225, "strict", 90, 30, 30)
                             .interval("robust"), Interval(0.94, 0.92, 0.96))
            self.assertEqual(select_policy(t, "weak_diffuse", 225, "raw_union", 90, 30, 30)
                             .interval("robust"), Interval(0, None, 0.01))
            with self.assertRaisesRegex(ValueError, "no row"):
                select_policy(t, "weak_diffuse", 225, "quota", 90, 0, 30)
            source.write_text(header + body + body, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate key"):
                Table(source, POLICY_KEY)


class LayoutTest(unittest.TestCase):
    def test_attained_ledger_keeps_point_and_missing_conservative_separate(self):
        class Fixture:
            def select(self, *_):
                return Record(Path("fixture"), 1, {
                    "point_robust": "0.921", "point_robust_lo": "0.90", "point_robust_hi": "0.94",
                    "point_slack": "0.021", "point_slack_lo": "-1e-12", "point_slack_hi": "0.04",
                    "pessimistic_robust": "", "pessimistic_robust_lo": "", "pessimistic_robust_hi": "",
                    "pessimistic_slack": "", "pessimistic_slack_lo": "", "pessimistic_slack_hi": "",
                })

        r = Fixture().select()
        self.assertEqual(_slack(r, "point_slack"), "$+2.1$ [$0.0$, $+4.0$]")
        self.assertEqual(_slack(r, "pessimistic_slack"), r"\textemdash{}")
        products = attained_solutions(Fixture())
        self.assertEqual(len(products), 4)
        self.assertIn(r"Face quota & $92.1$ [$90.0$, $94.0$] & $+2.1$ [$0.0$, $+4.0$] & \textemdash{} & \textemdash{}",
                      products["tables/app_solutions_weak_concentrated_90.tex"])

    def test_supplement_native_fragment_has_no_float(self):
        tex = fragment(("Policy", "Measure"), [("Setting", [("Name", r"\textemdash{}")])])
        self.assertIn(r"\begin{tabular}", tex)
        self.assertIn(r"Name & \textemdash{}", tex)
        self.assertNotIn(r"\begin{table}", tex)
        with self.assertRaisesRegex(ValueError, "row width"):
            fragment(("Policy", "Measure"), [("", [("Name",)])])

    def test_matched_interval_resolves_nearby_two_point_boundary(self):
        self.assertEqual(_material_gap(Interval(-.05713, -.09381, -.019862)),
                         "$-5.71$ [$-9.38$, $-1.99$]")
        self.assertIn("$-2.001$", _material_gap(Interval(-.005, -.0200088, .007)))

    def test_nominal_keeps_explicit_gaps_and_flags(self):
        level = NominalStats(Interval(0.91, 0.88, 0.94), Interval(0, 0, 0),
                             coverage_precision_met=False)
        gap = NominalStats(Interval(None, None, None), Interval(-0.023, -0.04, -0.01),
                           burden_precision_met=True)
        absolute = {(g, n, method): level for g in SHAPES for n in SIZES for method in ABSOLUTE}
        contrasts = {(g, n, method): gap for g in SHAPES for n in SIZES for method in CONTRASTS}
        tex = render_nominal(absolute, contrasts)
        self.assertIn(r"Quota $-$ raw union & \textemdash{} & $-2.3$ [$-4.0$, $-1.0$]", tex)
        self.assertIn(r"$91.0$ [$88.0$, $94.0$]* & $0.0$ [$0.0$, $0.0$]", tex)
        self.assertIn(r"225 calibration cases", tex)
        contrasts.pop(("diffuse", 225, "strict"))
        with self.assertRaisesRegex(ValueError, "invalid focal inventory"):
            render_nominal(absolute, contrasts)

    def test_attained_pdf_shows_axes_and_distinct_policy_marks(self):
        # A layout fixture only: it intentionally duplicates policy points.
        def interval(x):
            return Interval(x, x - .02, x + .02)

        points = {k: tuple(GridPoint(beta, interval(beta), interval(beta / 2))
                           for beta in NOMINAL_GRID) for k in GRID_METHODS}
        curve = tuple(EnvelopePoint(beta, interval(beta / 2)) for beta in NOMINAL_GRID)
        cell = AttainedCell(points, {k: curve for k in GRID_METHODS},
                            {k: curve for k in ("free_face", "shared_threshold")},
                            GridPoint(.90, interval(.91), interval(.6)))
        cells = {(g, n): cell for g in SHAPES for n in SIZES}
        with tempfile.TemporaryDirectory() as tmp:
            asset = Path(tmp) / "fixture.pdf"
            render_attained(cells, asset)
            with fitz.open(asset) as doc:
                page = doc[0]
                self.assertAlmostEqual(page.rect.width, FULL_WIDTH_BP)
                stats, errors = check_region(page, "attained fixture", page.rect, 9,
                                             ["Equal-face burden", "achieved (points), required (curves)", "Nominal 90%"])
                self.assertEqual(errors, [])
                self.assertTrue(all(9 <= n <= 9.05 for n in stats["sizes_pt"]))

    def test_mechanism_pdf_distinguishes_full_rank_and_fit_quantiles(self):
        iv = Interval(.2, .15, .25)
        delta = Interval(-.001, -.03, .02)
        q = {m: FitRange(.82, .9, .98) for m in RANK_METHODS}
        row = RankRow((iv,) * 3, (iv,) * 3, (.02,) * 3, (.18,) * 3,
                      (iv,) * 3, (delta,) * 3, (delta,) * 3, q, q, dict.fromkeys(RANK_METHODS, 1_234))
        with tempfile.TemporaryDirectory() as tmp:
            asset = Path(tmp) / "fixture.pdf"
            render_mechanism(row, row, asset)
            with fitz.open(asset) as doc:
                page = doc[0]
                self.assertAlmostEqual(page.rect.width, FULL_WIDTH_BP)
                _, errors = check_region(page, "rank layout fixture", page.rect, 9,
                                         ["Count-aware full", "Quota fallback", "Slack (pp)",
                                          "Beta + test noise", "Number of eligible fits", "1,234"])
                self.assertEqual(errors, [])
            self.assertEqual(check_type1_fonts(asset)[1], [])

    def test_audit_pdf_keeps_distinct_estimands_and_radius_labels(self):
        iv = Interval(0.9, 0.88, 0.92)
        policies = ("pooled_density", "quota", "strict")
        faces = {k: (iv,) * 4 for k in policies}
        fixed = {k: (iv,) * 5 for k in policies}
        faces["pooled_density"] = (iv,) * 3 + (Interval(0., 0., .006186),)
        fixed["pooled_density"] = (iv,) * 4 + (Interval(0., 0., 0.),)
        row = AuditRow(faces, fixed, (iv,) * 5)
        with tempfile.TemporaryDirectory() as tmp:
            asset = Path(tmp) / "fixture.pdf"
            render_audit(row, row, asset)
            with fitz.open(asset) as doc:
                page = doc[0]
                self.assertAlmostEqual(page.rect.width, FULL_WIDTH_BP)
                stats, errors = check_region(page, "audit fixture", page.rect, 9,
                                             ["Reference and faces", "Evaluation radius", "Design and evaluation radius"])
                self.assertEqual(errors, [])
                self.assertTrue(all(9 <= n <= 9.05 for n in stats["sizes_pt"]))
                label = "0.00 [0.00, 0.62]%"
                self.assertEqual(" ".join(page.get_text().split()).count(label), 2)
                self.assertNotIn("0.00 [0.00, 0.00]%", page.get_text())
        bad = AuditRow(row.faces, row.fixed, (Interval(.91, .88, .94),) * 5)
        with self.assertRaisesRegex(ValueError, "same quota policy"):
            render_audit(row, bad, asset)


class PreflightTest(unittest.TestCase):
    def test_exact_source_revision_is_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / "built-from"
            marker.write_text("a" * 40 + "\n", encoding="utf-8")
            verify_build(marker, "a" * 40)
            with self.assertRaisesRegex(ValueError, "full expected"):
                verify_build(marker, "a" * 8)
            with self.assertRaisesRegex(ValueError, "stale/wrong"):
                verify_build(marker, "b" * 40)

    def test_rendered_pdf_text_and_placed_scale(self):
        with tempfile.TemporaryDirectory() as tmp, matplotlib.rc_context(axes_style(9)):
            asset = Path(tmp) / "asset.pdf"
            fig, ax = plt.subplots(figsize=(3, 2), layout="constrained")
            ax.set_xlabel("Fixture label (pp)")
            save_vector(fig, asset)
            plt.close(fig)
            with fitz.open(asset) as doc:
                page = doc[0]
                self.assertAlmostEqual(page.rect.width, 216)
                stats, errors = check_region(page, "fixture", page.rect, 9, ["Fixture label (pp)"])
                self.assertEqual(errors, [])
                self.assertTrue(all(9 <= n <= 9.05 for n in stats["sizes_pt"]))
            with contextlib.redirect_stdout(io.StringIO()) as buf:
                code = main([str(asset), "--min-font", "8", "--placed-width-pt", "180"])
            self.assertEqual(code, 1)
            self.assertIn("7.51 pt < 8.00 pt", json.loads(buf.getvalue())["findings"][0])
            fonts, errors = check_type1_fonts(asset)
            self.assertEqual(errors, [])
            self.assertTrue(fonts)

    def test_font_check_rejects_unembedded_type1(self):
        with tempfile.TemporaryDirectory() as tmp, fitz.open() as doc:
            page = doc.new_page()
            page.insert_text((20, 40), "Unembedded default font")
            asset = Path(tmp) / "no-embed.pdf"
            doc.save(asset)
            fonts, errors = check_type1_fonts(asset)
            self.assertEqual(fonts[0]["embedded"], "no")
            self.assertIn("expected embedded Type 1", errors[0])

    def test_links_inspect_actual_actions(self):
        with fitz.open() as source:
            source.new_page(width=200, height=200)
            source.new_page(width=200, height=200)
            for y, action in ((10, {"kind": fitz.LINK_GOTO, "page": 1}),
                              (30, {"kind": fitz.LINK_URI, "uri": "https://example.org"}),
                              (50, {"kind": fitz.LINK_LAUNCH, "file": "CHECKLIST.txt"})):
                source[0].insert_link({"from": fitz.Rect(10, y, 90, y + 10), **action})
            with fitz.open(stream=source.tobytes(), filetype="pdf") as doc:
                links, errors = check_links(doc)
            self.assertEqual([x["kind"] for x in links], ["goto", "uri", "launch"])
            self.assertEqual(links[0]["destination_page"], 2)
            self.assertEqual(len(errors), 1)
            self.assertIn("unexpected launch link", errors[0])


if __name__ == "__main__":
    unittest.main()
