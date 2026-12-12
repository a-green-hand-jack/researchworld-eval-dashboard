"""Unit tests of cap-interval semantics (no empirical values)."""

from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from .audit_vector import audit
from .breadth import Pair
from .ordering import Band, CapDomain, History, OrderingBoard, classify
from .ordering_plot import render_ordering
from .reachability import FigureSize


def band(a, b, closed=(True, True), state=Pair.NEITHER):
    return Band(Fraction(a), Fraction(b), *closed, state)


class OrderingTests(unittest.TestCase):
    def test_endpoint_at_main_window_is_evidence(self):
        history = [band(0, 1, (True, False), Pair.LEFT_FEWER),
                   band(1, 1, state=Pair.RIGHT_FEWER),
                   band(1, 3, (False, True), Pair.FINITE_TIE)]
        board = OrderingBoard("test", CapDomain(Fraction(3)), ("e",), {"e": history})
        self.assertEqual(board.counts_through(Fraction(9, 10))[History.MEAN_ONLY_DIRECTION], 1)
        clipped = board.rows_through(Fraction(1))["e"]
        self.assertEqual(len(clipped), 2)
        self.assertEqual(clipped[-1], history[1])
        self.assertEqual(board.counts_through(Fraction(1))[History.FINITE_REVERSAL], 1)

    def test_lattice_and_one_sided(self):
        history = [band(0, 0, state=Pair.RIGHT_ONLY), band(1, 3, state=Pair.LEFT_FEWER)]
        board = OrderingBoard("test", CapDomain(Fraction(3), Fraction(1)), ("e",), {"e": history})
        self.assertEqual(board.counts_through(Fraction(3, 4))[History.MEDIAN_ONLY_DIRECTION], 1)
        self.assertEqual(board.counts_through(Fraction(1))[History.ONE_SIDED_REVERSAL], 1)
        self.assertEqual(board.counts_through(Fraction(3))[History.FINITE_REVERSAL], 0)

    def test_failed_comparison_can_hide_finite_witness(self):
        intervals = [band(0, 0, state=Pair.LEFT_ONLY), band(1, 2, state=Pair.RIGHT_FEWER),
                     band(3, 3, state=Pair.UNRESOLVED)]
        self.assertEqual(classify(intervals), History.UNRESOLVED)
        self.assertEqual(classify([intervals[0], intervals[1]]), History.ONE_SIDED_REVERSAL)

    def test_rendered_strip_counts_and_placement(self):
        e = [band(0, 0, state=Pair.RIGHT_ONLY), band(1, 100, state=Pair.LEFT_FEWER)]
        f = [band(0, 1, state=Pair.LEFT_FEWER), band(2, 100, state=Pair.RIGHT_FEWER)]
        rows = {"e": e, "f": f}
        domain = CapDomain(Fraction(100), Fraction(1))
        boards = [OrderingBoard(name, domain, tuple(rows), rows) for name in ("HELM MMLU", "Open LLM")]
        with TemporaryDirectory() as d:
            pdf = Path(d) / "order.pdf"
            rowmap = render_ordering(boards, Fraction(20), FigureSize(397.485, 8), pdf)
            self.assertEqual(rowmap[boards[0].name], ["f", "e"])
            audit(pdf, 397.485, 8, ("1 both finite, 1 one-sided", "Only mean reachable", "Additive cap"))

    def test_overlap_and_gap_not_accepted(self):
        domain = CapDomain(Fraction(3))
        for history in ([band(0, 1), band(1, 3)], [band(0, 1), band(2, 3)],
                        [band(0, 1, (True, False)), band(1, 3, (False, True))]):
            with self.subTest(history=history), self.assertRaisesRegex(ValueError, "Overlapping or incomplete"):
                OrderingBoard("test", domain, ("e",), {"e": history})


if __name__ == "__main__":
    unittest.main()
