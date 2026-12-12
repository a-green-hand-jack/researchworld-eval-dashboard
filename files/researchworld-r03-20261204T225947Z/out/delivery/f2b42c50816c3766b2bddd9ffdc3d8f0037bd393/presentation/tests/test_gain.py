"""Check squared-unit conversion and typography using non-evidence fixtures."""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from presentation.audit_pdf import main
from presentation.blocked_table import Estimate
from presentation.gain import GainTrace, render_gain, to_squared_points


class GainDiagnosticTest(unittest.TestCase):
    def test_squared_unit_conversion_and_nulls(self):
        estimate = Estimate(-0.005, -0.01, 0.006)
        self.assertEqual(to_squared_points(estimate, "normalized-squared"), Estimate(-50, -100, 60))
        self.assertEqual(to_squared_points(estimate, "score-points-squared"), estimate)
        self.assertEqual(to_squared_points(Estimate(None), "normalized-squared"), Estimate(None))
        with self.assertRaisesRegex(ValueError, "unknown gain unit"):
            to_squared_points(estimate, "normalized")

    def test_full_column_size_and_status(self):
        with TemporaryDirectory() as directory:
            out = Path(directory) / "unit-test-only.pdf"
            trace = GainTrace("Lineage-blocked", Estimate(5, 1, 7), Estimate(-2, -3, 1),
                              Estimate(None), Estimate(2, 1, 4))
            render_gain([trace], k=4, unit="score-points-squared", output=out)
            args = [str(out), "--min-tex-pt", "8", "--place-width-tex-pt", "397.485"]
            for fragment in ("Squared score points", "Lineage-blocked", "Adding probe 4",
                             "n/a", "Held-out gain terms", "Fitted gain", "Update cost"):
                args.extend(["--expect", fragment])
            with redirect_stdout(StringIO()) as messages:
                rc = main(args)
            self.assertEqual(rc, 0, messages.getvalue())
