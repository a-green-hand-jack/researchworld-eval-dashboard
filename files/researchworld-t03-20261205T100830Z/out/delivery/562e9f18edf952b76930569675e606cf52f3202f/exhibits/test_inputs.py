"""Checks for analysis-to-display handoff; no test data are study results."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from result_input import read_ratio, read_summary
from evidence_tables import OneCallRow, write_one_call


class IngressTest(unittest.TestCase):
    def test_null_and_zero_do_not_coalesce(self):
        base = dict(point=0, low=0, high=0.001, num=0, den=8.5, n_cases=9, empty_boot=0, reps=12)
        got = read_ratio(base, "fixture interval")
        self.assertEqual(got.estimate.point, 0)
        self.assertEqual(got.den, 8.5)
        null = read_ratio(dict(base, point=None, low=None, high=None, den=0, empty_boot=12), "fixture interval")
        self.assertIsNone(null.estimate.point)
        with self.assertRaises(ValueError):
            read_ratio(dict(base, den=0), "fixture interval")
        with self.assertRaises(ValueError):
            read_ratio(dict(base, empty_boot=13), "fixture interval")

    def test_summary_does_not_mask_bad_json(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            summary = root / "summary.json"
            summary.write_text('{"coverage": null}')
            self.assertEqual(read_summary(root), dict(coverage=None))
            for bad in ('{"coverage": NaN}', '{"coverage": 0,"coverage": null}', '[]'):
                summary.write_text(bad)
                with self.assertRaises(ValueError):
                    read_summary(root)

    def test_support_table_matches_source_case(self):
        rate = read_ratio(dict(point=0.05, low=0, high=0.10, num=1, den=20, n_cases=8,
                               empty_boot=0, reps=12), "fixture interval").estimate
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            row = OneCallRow("kernel", 30_000, rate, rate, 26001, 8, 32, 30, 1, 0, 1,
                             directional_errors=0, directional_displays=7)
            write_one_call([row], root, slug="fixture", source="fixture")
            support = (root / "one_call_support_fixture.tex").read_text()
            self.assertIn("Dense KernelSHAP & 30,000 & 8 & 32 & 30 & 1 & 0 & 1", support)
            values = (root / "one_call_fixture.tex").read_text()
            self.assertIn("$5.00$ [0, $10.00$]", values)
            bounds = (root / "one_call_bounds_fixture.tex").read_text()
            self.assertIn(r"0 / 7 & \textemdash{} & \textemdash{}", bounds)


if __name__ == "__main__":
    unittest.main()
