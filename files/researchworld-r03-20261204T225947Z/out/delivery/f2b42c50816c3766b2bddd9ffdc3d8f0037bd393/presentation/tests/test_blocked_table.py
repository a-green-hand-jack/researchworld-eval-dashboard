"""Check formatting and reject ambiguous or unsupported estimates."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from presentation.blocked_table import AbsoluteRow, Estimate, PairedRow, render_blocked_table


MISSING = Estimate(None)
BASE = AbsoluteRow("No probes (median)", "Per-task median", 0, Estimate(4.28), Estimate(8.02), 21)
PAIR = PairedRow("Median vs. family_tail & covariance", Estimate(-0.40, -0.65, 0.03), MISSING, 21)


class BlockedTableTest(unittest.TestCase):
    def test_last_digits_do_not_claim_equivalence(self):
        self.assertEqual(Estimate(-0.001).latex(signed=True), "0.00")
        self.assertEqual(Estimate(0.1).latex(signed=True), r"\ensuremath{+}0.10")
        self.assertEqual(Estimate(1.24, descriptive=True).latex(), "1.24 (d)")
        self.assertEqual(MISSING.latex(), r"\textemdash{}")

    def test_tex_escaping_and_pairing(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.tex"
            render_blocked_table([BASE], [PAIR], path)
            text = path.read_text(encoding="utf-8")
        self.assertIn(r"No probes (median) & Per-task median & 0", text)
        self.assertIn(r"Median vs. family\_tail \& covariance", text)
        self.assertIn("Paired differences (left minus right)", text)
        self.assertIn(r"\ensuremath{-}0.40 [\ensuremath{-}0.65, \ensuremath{+}0.03]", text)
        self.assertIn(r"& \textemdash{} & 21", text)

    def test_invalid_inputs(self):
        for invalid in (Estimate(None, -1.0, 1.0), Estimate(0.0, low=-1.0),
                        Estimate(0.0, 2.0, -2.0), Estimate(float("inf")),
                        Estimate(0.0, -1.0, 1.0, descriptive=True)):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                invalid.latex()
