"""Formatter unit tests with non-study inputs; do not generate release exhibits."""
from decimal import Decimal
import unittest

from tools.render_contrast_table import LABELS, render, row_cells


def absent(key):
    return dict(key=key, source_key="unit-test-only", status="not_run", reason="fixture",
                n_assigned=4, n_observed=0, estimate=None, lower=None, upper=None, interval=None)


class ContrastTable(unittest.TestCase):
    def measured(self, key="fork.generalize"):
        return dict(absent(key), status="measured", n_observed=3,
                    estimate=Decimal("-0.10104"), lower=Decimal("-0.12004"),
                    upper=Decimal("-0.10105"),
                    interval=dict(scope="simultaneous", method="test-method", level=Decimal("0.95")))

    def test_signed_pp_endpoint_preserved(self):
        # Deliberately store an interval that excludes its estimate. No clamping.
        self.assertEqual(row_cells(self.measured()),
                         (r"$-10.10$ $[-12.00,\,-10.10]$", "3/4"))
        self.assertEqual(row_cells(dict(self.measured(), upper=Decimal("-0.10125")))[0],
                         r"$-10.10$ $[-12.00,\,-10.12]$")

    def test_interval_only_not_zero(self):
        row = dict(self.measured(), estimate=None, status="bounded", n_observed=None)
        self.assertEqual(row_cells(row), (r"$[-12.00,\,-10.10]$", "--/4"))

    def test_grid_and_missing_states(self):
        ledger = dict(snapshot="non-study fixture", scale="fraction_of_horizon",
                      rows=[absent(key) for key in reversed(LABELS)])
        table = render(ledger)
        self.assertIn(r"\multicolumn{3}{@{}l}{\textit{Higher minus primary coverage (paired)}} \\", table)
        self.assertIn(r"Change in fork effect on $G^*$ & Not run & 0/4 \\", table)
        self.assertLess(table.index("Primary coverage (paired subset)"), table.index("Higher coverage (same paired subset)"))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            render(dict(ledger, rows=ledger["rows"] + [absent("native.fit")]))
        with self.assertRaisesRegex(ValueError, "missing table rows"):
            render(dict(ledger, rows=ledger["rows"][1:]))

    def test_wrong_scale_support_or_status_rejected(self):
        with self.assertRaisesRegex(ValueError, "fraction-of-horizon"):
            render(dict(snapshot="fixture", scale="pp", rows=[]))
        with self.assertRaisesRegex(ValueError, "n_observed"):
            row_cells(dict(self.measured(), n_observed=5))
        with self.assertRaisesRegex(ValueError, "must not carry"):
            row_cells(dict(absent("native.fit"), estimate=Decimal(0)))


if __name__ == "__main__":
    unittest.main()
