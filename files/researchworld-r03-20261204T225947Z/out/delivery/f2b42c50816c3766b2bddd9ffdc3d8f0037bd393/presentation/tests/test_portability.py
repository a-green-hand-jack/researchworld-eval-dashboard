"""Test the fixed-denominator display using temporary plotting fixtures."""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from presentation.audit_pdf import main
from presentation.blocked_table import Estimate
from presentation.portability import CommonCurve, render_portability


class PortabilityTest(unittest.TestCase):
    def test_labels_typesize_and_unavailable_estimate(self):
        with TemporaryDirectory() as directory:
            out = Path(directory) / "unit-test-only.pdf"
            render_portability(
                [0, 1, 4, 8],
                [CommonCurve("Random", [8.1, 6.5, 6.3, 6.0]),
                 CommonCurve("Pooled", [8.1, 6.2, 6.0, 5.5]),
                 CommonCurve("Family-tail", [8.1, 6.1, 6.0, 5.4]),
                 CommonCurve("Diversified", [8.1, 6.4, 6.2, 5.9])],
                locked_k=4, matched_row_gain=Estimate(0.5, -1.5, 1.6),
                blocked_gain=Estimate(0.3), interaction=Estimate(None), output=out,
            )
            args = [str(out), "--min-tex-pt", "8", "--place-width-tex-pt", "397.485"]
            for fragment in ("Family-macro MAE (points)", "Paired gains, k = 4",
                             "Row − blocked gain", "Not estimable", "Family-tail", "Diversified"):
                args.extend(["--expect", fragment])
            with redirect_stdout(StringIO()) as messages:
                rc = main(args)
            self.assertEqual(rc, 0, messages.getvalue())
