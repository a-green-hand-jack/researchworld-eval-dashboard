"""Table-formatting fixture; not benchmark timings."""

from dataclasses import replace
from unittest import TestCase

from presentation.spend import SpendRow, spend_tabular


class SpendTableTest(TestCase):
    row = SpendRow("score API", "Method & check", 5, (300, 400), (4, 6), 4.0, 7.0, 3.0)

    def test_count_cap_uses_observed_range(self) -> None:
        text = spend_tabular([self.row, replace(self.row, access="tree internals", score_rows=(0, 0))],
                             row_cap=350, cpu_stat="p50")
        self.assertIn(r"Method \& check & 5 & 300--400 & 4--6 & 4.00 & 7.00 & 3.00 & Varies", text)
        self.assertIn(r"Method \& check & 5 & 0 & 4--6 & 4.00 & 7.00 & 3.00 & n/a", text)
        self.assertNotIn(r"\resizebox", text)

    def test_impossible_percentile_order_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "p50 cannot exceed p95"):
            replace(self.row, wall_p95_ms=3.0)
