"""Renderer plumbing checks only: these invented arrays are not study data."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
import pymupdf

from . import audit_pdf, deficit_sheet, frontier_sheet, tables
from .encoding import (
    BUDGETS_PP_PER_TASK,
    anchor_transitions,
    effort_quantiles_pp,
    first_tested_cap_counts,
    illustration_index,
    marked_breadths,
    minimum_breadth,
    outcome_codes,
    outcome_counts,
    paired_spend_pp,
)


class EncodingTests(unittest.TestCase):
    def test_paired_accounting_and_margins(self):
        flags = [True, True, False, False], [True, False, True, False]
        actual = outcome_codes(*flags)
        np.testing.assert_array_equal(actual, [0, 1, 2, 3])
        trans = anchor_transitions(actual, [1, 1, 0, 3], [2, 1, 0, 3])
        np.testing.assert_array_equal(trans.sum(axis=(1, 2)), outcome_counts(actual))
        np.testing.assert_array_equal(trans.sum(axis=(0, 2)), [1, 2, 0, 1])
        np.testing.assert_array_equal(trans.sum(axis=(0, 1)), [1, 1, 1, 1])
        self.assertEqual(trans[1, 1, 1], 1)
        self.assertEqual(trans[0, 1, 2], 1)
        with self.assertRaises(ValueError):
            outcome_codes([True, None], [False, False])

    def test_breadths(self):
        self.assertEqual(marked_breadths(57), (6, 15, 29, 57))
        self.assertEqual(marked_breadths(6), (1, 2, 3, 6))
        self.assertEqual(marked_breadths(1), (1,))
        qs = [[False, False, False], [False, True, True], [True, True, True]]
        np.testing.assert_array_equal(minimum_breadth(qs), [np.inf, 1, 0])
        with self.assertRaises(ValueError):
            minimum_breadth([[False, True, False]])

    def test_cap_bins_retain_the_unreachable(self):
        np.testing.assert_array_equal(first_tested_cap_counts([0, 2, 3, 3], 7), [0, 2, 1, 0, 4])
        with self.assertRaises(ValueError):
            first_tested_cap_counts([1, 3, 2], 10)

    def test_spend_excludes_infinite_pairs_and_keeps_sign(self):
        costs = paired_spend_pp([.04, np.inf, .05, .2], [.05, .01, np.inf, .18])
        np.testing.assert_allclose(costs, [1., -2.])
        with self.assertRaises(ValueError):
            paired_spend_pp([.01], [np.nan])


    def test_absolute_effort_and_deterministic_case(self):
        n, q = effort_quantiles_pp([.0, .01, .21, np.inf], [.20, .02, .21, .01])
        self.assertEqual(n, 3)
        np.testing.assert_allclose(q[:, 1], [1, 20, 1])
        self.assertEqual(effort_quantiles_pp([.01], [np.inf]), (0, None))
        ids, rank = ['x', 'z', 'y', 'b'], [1, 2, 2, 2]
        self.assertEqual(illustration_index(ids, rank, [3, 0, 0, 1]), 2)
        self.assertEqual(illustration_index(ids, rank, [3, 1, 2, 1]), 3)
        self.assertIsNone(illustration_index([], [], np.array([], dtype=int)))
        with self.assertRaises(ValueError):
            illustration_index(['x', 'x'], [1, 1], [0, 1])


class TableTests(unittest.TestCase):
    def test_native_effort_and_persistence(self):
        out = tables.effort_table([tables.EffortRow('Test_&', 6, [.025, .4], [.05, np.inf])])
        self.assertIn(r'Test\_\& & 2 & 1/2 & 2.50 [2.50, 2.50] & 5.00 [5.00, 5.00]', out)
        cube = anchor_transitions([0, 1, 1], [0, 1, 2], [3, 1, 1])
        out = tables.persistence_table([tables.GapPersistence('Test', 6, 3, np.tile(cube, (4, 1, 1, 1)))])
        self.assertIn('Test & 1 & 1/2 & --', out)
        self.assertNotIn('0/0', out)

    def test_targeting_keeps_paired_mcse(self):
        scopes = []
        for exact in (False, True):
            errors = (None,)*3 if exact else (.012, .007, .005)
            cells = tuple(tables.TargetingCell(k, 2, 8, .10, .20, .10, exact, *errors)
                          for k in marked_breadths(6))
            scopes.append(tables.TargetingScope('Test', str(exact), 6, 20, cells))
        out = tables.targeting_table(scopes)
        self.assertIn(r'1 & 10.00 & 10.00 $\pm$ 1.20 & 40.00 & 20.00 $\pm$ 0.70 & 10.00 $\pm$ 0.50', out)
        self.assertIn(r'20.00$^{\mathrm{E}}$', out)


class VectorSheetTests(unittest.TestCase):
    def check_pdf(self, path, width_in, min_font_pt, required):
        with pymupdf.open(path) as doc:
            self.assertEqual(len(doc), 1)
            page = doc[0]
            self.assertAlmostEqual(page.rect.width, width_in*72, places=2)
            self.assertFalse(page.get_images())  # no rasterized numbers or heatmap
            for term in required:
                self.assertIn(term, page.get_text())
            spans = [span for block in page.get_text('dict')['blocks']
                     for line in block['lines'] for span in line['spans']]
            self.assertTrue(spans)
            for s in spans:
                b = pymupdf.Rect(s['bbox'])
                self.assertTrue(page.rect.contains(b), s)
                self.assertGreaterEqual(s['size'], min_font_pt-.01, s)

    def test_vector_sheets(self):
        with TemporaryDirectory() as tmp:
            sheets, gaps = [], []
            for label, d, n in (('Large fixture', 57, 33), ('Small fixture', 6, 217)):
                actual = np.zeros((len(BUDGETS_PP_PER_TASK), d+1, 4), dtype=int)
                actual[..., 3] = n
                actual[-1, 1:, :] = [0, 0, 1, n-1]
                actual[-1, -1, :] = [2, 0, 1, n-3]
                sheets.append(frontier_sheet.BoardSheet(label, n, d, actual))
                anchor = np.zeros((len(marked_breadths(d)), 3, 4), dtype=int)
                anchor[...] = [2, 1, 1, n-4]
                gaps.append(deficit_sheet.DeficitBoard(label, d, n, anchor))
            width_in, min_font_pt = 5.5, 9
            path = Path(tmp) / 'grid_fixture.pdf'
            frontier_sheet.render(sheets, path, width_in=width_in, min_font_pt=min_font_pt)
            self.check_pdf(path, width_in, min_font_pt,
                           ['Large fixture', 'Small fixture', '∞', '0 challengers',
                            'Mean only', 'Median only', 'Maximum tasks changed'])
            path = Path(tmp) / 'gap_fixture.pdf'
            deficit_sheet.render(gaps, path, width_in=width_in, min_font_pt=min_font_pt)
            self.check_pdf(path, width_in, min_font_pt,
                           ['Large fixture', 'Small fixture', 'Actual rivals',
                            'Mean deficit', 'Median deficit', 'Mean only', 'Median only'])
            # A plain PDF placement fixture (not a LaTeX or manuscript build).
            placed = Path(tmp) / 'scaled_fixture.pdf'
            with pymupdf.open(path) as source, pymupdf.open() as dest:
                page = dest.new_page()
                r = source[0].rect
                page.show_pdf_page(pymupdf.Rect(10, 60, 10+.8*r.width, 60+.8*r.height), source, 0)
                dest.save(placed)
            matches = audit_pdf.audit(placed, path)
            self.assertEqual(len(matches), 1)
            page_num, width, actual_pt = matches[0]
            self.assertEqual(page_num, 1)
            self.assertAlmostEqual(width, .8*width_in, places=3)
            self.assertAlmostEqual(actual_pt, .8*min_font_pt, places=3)


if __name__ == '__main__':
    unittest.main()
