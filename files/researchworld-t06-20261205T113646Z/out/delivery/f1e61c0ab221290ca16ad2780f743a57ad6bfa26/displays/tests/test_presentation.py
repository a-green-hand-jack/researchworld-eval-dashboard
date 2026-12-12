"""Unit and vector smoke checks only; these fixtures are not study results."""

from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pymupdf as fitz
import matplotlib as mpl
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from presentation.decisions import (Counts, Decision, Endpoints, Sign, counts_at,
                                    difference_bracket, paired_families)
from presentation.inspect_pdf import check_figure
from presentation.layouts import MTFamily, RandomMean, arena_figure, mt_figure
from presentation.vector import budget_axis, decision_layers, paired_layers, save_pdf, style


class DecisionsTest(unittest.TestCase):
    def test_at_most_semantics_and_indeterminate_loss(self):
        a = Endpoints(1, 4)
        b = Endpoints(2, None)
        self.assertEqual(a.at(1), Decision.STABLE)
        self.assertEqual(a.at(2), Decision.UNRESOLVED)
        self.assertEqual(a.at(4), Decision.LOSS)
        self.assertEqual(a.at(6), Decision.LOSS)
        self.assertEqual(b.at(20), Decision.UNRESOLVED)
        self.assertEqual(counts_at({'a': a, 'b': b}, 2), Counts(1, 0, 1))
        self.assertEqual(counts_at({'a': a, 'b': b}, 4).bracket(),
                         (Fraction(1, 2), Fraction(1)))

    def test_reject_invalid_counts_and_endpoints(self):
        for args in ((1, 1), (5, 3), (-1, None), (0, 0), (0.0, 3)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                Endpoints(*args)
        with self.assertRaises(ValueError):
            Counts(0, 0, 0).bracket()
        with self.assertRaises(ValueError):
            Counts(-1, 0, 2)

    def test_pair_categories_preserve_opposite_orders_and_mapped_status(self):
        human = {'a': Sign.NEGATIVE, 'b': Sign.NEGATIVE, 'c': Sign.TIE,
                 'd': Sign.POSITIVE, 'e': Sign.INDETERMINATE}
        gpt = {'a': Sign.NEGATIVE, 'b': Sign.POSITIVE, 'c': Sign.INDETERMINATE,
               'd': Sign.NEGATIVE, 'e': Sign.POSITIVE}
        families = paired_families(human, gpt)
        self.assertEqual(families.concordant, ('a',))
        self.assertEqual(families.opposite, ('b', 'd'))
        self.assertEqual(families.not_both_strict, ('c', 'e'))
        self.assertEqual(families.own_order, ('a', 'b', 'd'))
        with self.assertRaises(ValueError):
            paired_families(human, {k: v for k, v in gpt.items() if k != 'e'})
        with self.assertRaises(ValueError):
            paired_families(human, {**gpt, 'e': 1})

    def test_difference_bracket_uses_crossed_endpoints(self):
        self.assertEqual(difference_bracket(Counts(2, 1, 2), Counts(1, 2, 2)),
                         (Fraction(-3, 5), Fraction(1, 5)))
        self.assertEqual(difference_bracket(Counts(0, 1, 0), Counts(1, 0, 0)),
                         (Fraction(1), Fraction(1)))
        with self.assertRaises(ValueError):
            difference_bracket(Counts(1, 0, 1), Counts(1, 0, 0))


class VectorTest(unittest.TestCase):
    def test_monotonicity_is_not_silently_smoothed(self):
        ax = Figure().subplots()
        with self.assertRaises(ValueError):
            decision_layers(ax, {0: Counts(0, 2, 0), 1: Counts(2, 0, 0)})
        with self.assertRaises(ValueError):
            paired_layers(ax, {0: Counts(2, 0, 0)}, {0: Counts(1, 0, 0)}, difference=True)

    def test_native_width_type_and_labels_remain_searchable(self):
        with TemporaryDirectory() as tmp, mpl.rc_context(style(9)):
            fig = Figure(figsize=(5.5, 2.8), layout='constrained')
            FigureCanvasAgg(fig)
            ax = fig.subplots()
            a = {0: Counts(2, 0, 0), 1: Counts(1, 0, 1), 4: Counts(0, 2, 0)}
            b = {0: Counts(2, 0, 0), 1: Counts(1, 1, 0), 4: Counts(1, 1, 0)}
            paired_layers(ax, a, b, difference=True)
            budget_axis(ax, shown=[0, 1, 4], ticks=[0, 1, 4], n_rows=800)
            path = Path(tmp) / 'figure.pdf'
            save_pdf(fig, path, width_bp=396)
            check = check_figure(path, placed_width_bp=396, type_floor_bp=9)
            self.assertEqual(check.issues, ())
            self.assertAlmostEqual(check.smallest_type_bp, 9, places=2)
            smaller = check_figure(path, placed_width_bp=198, type_floor_bp=9)
            self.assertTrue(smaller.issues)
            with fitz.open(path) as doc:
                text = doc[0].get_text()
            for label in ('Difference (pp)', 'Reversed judgments', '0.12', '0.5'):
                with self.subTest(label=label):
                    self.assertIn(label, text)

    def test_full_width_evidence_layouts(self):
        counts = {0: Counts(12, 0, 0), 1: Counts(10, 0, 2),
                  8: Counts(7, 3, 2), 32: Counts(4, 7, 1), 97: Counts(3, 7, 2)}
        m = {k: Counts(x.stable // 2, 6 - x.stable // 2, 0) for k, x in counts.items()}
        with TemporaryDirectory() as tmp:
            arena = Path(tmp) / 'arena.pdf'
            mt = Path(tmp) / 'mt.pdf'
            arena_figure(arena, n_rows=57500, ticks=list(counts),
                         adjacent=counts, challengers=m,
                         random_mean={1: RandomMean(1000, 0, 0.00002, None),
                                      32: RandomMean(999, 0.0009, 0.0013, 0.001)},
                         random_ticks=[1, 32])
            mt_figure(mt, n_rows=1980, ticks=list(counts),
                      own=MTFamily('Own baseline order', counts, counts),
                      concordant=MTFamily('Common direction', m, m))
            for pdf, labels in ((arena, ['Adjacent orders', 'At most k', 'Random exactly-k']),
                                (mt, ['Own baseline order', 'Common direction', 'Difference (pp)'])):
                with self.subTest(name=pdf.name):
                    self.assertEqual(check_figure(pdf, placed_width_bp=396,
                                                  type_floor_bp=9).issues, ())
                    with fitz.open(pdf) as doc:
                        text = doc[0].get_text()
                    self.assertTrue(all(label in text for label in labels), text)


if __name__ == '__main__':
    unittest.main()
