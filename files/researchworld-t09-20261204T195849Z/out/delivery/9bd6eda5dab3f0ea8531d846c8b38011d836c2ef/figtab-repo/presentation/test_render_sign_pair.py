"""Ensure the fixed sign-pair table distinguishes no event from zero difference."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from render_sign_pair import render, roundoff_probability


class SignPairTests(unittest.TestCase):
    def test_report_zero_and_undefined_separately(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sign_pair.csv").write_text(
                "graph,seed,design,method,event_count,draws,event_joint_valid,off_event_joint_valid,event_lo,event_hi,"
                "event_max_mean_outcome_difference,event_max_estimate_difference,off_event_mean_abs_difference\n"
                "linked,1,node,linear,10,10,10,0,0.7,0.9999999999999999,0,0,\n"
                "linked,1,aligned,linear,0,10,0,9,8.67e-19,0.3,,,0.3\n"
                "linked,1,shuffled,linear,8,10,7,2,0.5,0.99,0,0,0.2\n",
                encoding="utf-8",
            )
            out = root / "fixture.tex"
            render(root, out)
            tex = out.read_text(encoding="utf-8")
            self.assertIn("$0.00$ & $0.00$ & 10/10", tex)
            self.assertIn(r"\textemdash{} & \textemdash{} & \textemdash{} & $0.30$ & 9/10", tex)
            self.assertIn(r"Whole cliques & 0/10 & $[0.000,\,0.300]$", tex)
            self.assertIn(r"Nodes & 10/10 & $[0.700,\,1.000]$", tex)
            self.assertIn("7/8", tex)
            self.assertNotIn("0/0", tex)

    def test_only_roundoff_is_clamped(self):
        self.assertEqual(roundoff_probability(1 + 1e-15), 1)
        with self.assertRaises(ValueError):
            roundoff_probability(-0.01)


if __name__ == "__main__":
    unittest.main()
