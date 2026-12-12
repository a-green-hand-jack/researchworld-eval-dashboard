"""Contract and TeX checks on explicit unit-test fixture rows."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from generate import DASH, fmt, interval, matched_transitions, pair_stats, threshold_overview, write_table
from results import DATASETS, METHODS, MODELS, index, integer


class TableTest(unittest.TestCase):
    def test_conditional_undefined_preserves_count(self):
        class NoAgreement:
            def metric(self, key, metric):
                if metric == "wrong_given_agreement":
                    return dict(estimate="", lo="", hi="", wrong_agreement_n="0", agree_n="0")
                if metric == "signed_repeat_agreement":
                    return dict(estimate="0", lo="0", hi=".125")
                return dict(estimate=".125", lo=".0625", hi=".25")

        values = pair_stats(NoAgreement(), object())
        self.assertEqual(values, ["12.5 [6.2, 25.0]", "0.0 [0.0, 12.5]", DASH, "0/0"])

    def test_display_rounding_and_undefined_interval(self):
        self.assertEqual(fmt(-.00001, scale=100, signed=True), "0.0")
        self.assertEqual(interval(dict(estimate=".5", lo="", hi="")), "50.0 [--]")
        with self.assertRaisesRegex(ValueError, "partial interval"):
            interval(dict(estimate=".5", lo=".4", hi=""))
        with self.assertRaisesRegex(ValueError, "reversed interval"):
            interval(dict(estimate=".5", lo=".6", hi=".4"))

    def test_natural_width_tex_fragment(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.tex"
            write_table(path, "lr", ("Label", "Rate (%)"), [("Section", [["Test", "2.5"]])], ["fixture.csv"])
            output = path.read_text()
            self.assertIn(r"\small", output)
            self.assertIn(r"Rate (\%)", output)
            self.assertIn(r"Test & 2.5 \\", output)
            self.assertNotIn(r"\resizebox", output)

    def test_compare_threshold_states_at_cap_position(self):
        class FourCapGrid:
            caps = {d: [10 + j, 20 + j, 40 + j, 80 + j] for j, d in enumerate(DATASETS)}
            cfgs = set()

            def metric(self, key, metric):
                return {"target_95_rule": "above" if key[2] == METHODS[0] else "below"}

        source = FourCapGrid()
        source.cfgs = {(ds, model, method, cap) for ds in DATASETS for cap in source.caps[ds]
                       for model in MODELS for method in METHODS}
        fit = {k: "not_resolved" for k in source.cfgs}
        [(_, block)] = list(threshold_overview(source, fit))
        self.assertEqual(block[0], ["1", "10--12", "6", "12", "0", "0", "0", "18"])
        self.assertEqual(block[-1][1], "80--82")
        fit.pop(next(iter(fit)))
        with self.assertRaisesRegex(ValueError, "full primary grid"):
            list(threshold_overview(source, fit))

    def test_matched_transition_keeps_coverage_work_and_interval_distinct(self):
        class Grid:
            caps = {d: [33 + 32 * p * (i + 1) for p in (1, 2, 4, 8)] for i, d in enumerate(DATASETS)}

            def metric(self, key, metric):
                return {"cap_interior": str((key[3] - 33) // 32)}

        src = Grid()
        src.cfgs = {(d, model, method, cap) for d in DATASETS for cap in src.caps[d]
                    for model in MODELS for method in METHODS}
        lower = dict(kernel="0.00001", leverage="0", permutation="-0.00001")
        src.tables = {"matched_release": []}
        for d, model, method, cap in src.cfgs:
            i = src.caps[d].index(cap)
            if i == 0:
                continue
            src.tables["matched_release"].append(dict(
                dataset=d, model=model, method=method, cap_rows=str(cap), b_size="32",
                gated_interior_cap_per_run=src.metric((d, model, method, src.caps[d][i - 1]), "joint")["cap_interior"],
                gate_coverage=".5" if model == "forest" else ".75", lo=lower[method],
                gate_rows_mean="120.54" if method == "permutation" else "100", single_rows_mean="100",
            ))
        labels, rows = matched_transitions(src)
        self.assertEqual(labels, ["Kernel/Leverage", "Permutation"])
        self.assertEqual(rows[0], ["1 to 2", "50.0 to 75.0", "6/18", "0.0", "+20.5"])
        self.assertEqual(rows[-1][0], "3 to 4")

    def test_band_headings(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.tex"
            write_table(path, "lrrrr", ("Cap", "A", "B", "A", "B"), [(None, [["1", "1", "2", "1", "2"]])],
                        ["fixture.csv"], bands=((1, ""), (2, "First rule"), (2, "Second rule")))
            output = path.read_text()
            self.assertIn(r"\multicolumn{2}{c}{First rule}", output)
            self.assertIn(r"\cmidrule(lr){2-3}", output)
            self.assertIn(r"\cmidrule(lr){4-5}", output)

    def test_index_preserves_and_checks_caps(self):
        row = dict(method="test", cap_rows="1000.0")
        self.assertEqual(list(index([row], "method", "cap_rows")), [("test", 1000)])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            index([row, row], "method", "cap_rows")
        with self.assertRaisesRegex(ValueError, "not an integer"):
            integer(dict(cap_rows="1.5"), "cap_rows")
