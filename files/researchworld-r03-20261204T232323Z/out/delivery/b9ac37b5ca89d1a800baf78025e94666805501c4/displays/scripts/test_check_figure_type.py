"""Non-empirical fixtures for the PDF typography preflight."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pymupdf

from check_figure_type import audit


class TypographyTest(unittest.TestCase):
    def setUp(self):
        self.tempdir = TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.pdf = Path(self.tempdir.name) / "fixture.pdf"
        with pymupdf.open() as doc:
            page = doc.new_page(width=200, height=150)
            page.insert_text((20, 30), "Axis label", fontsize=10)
            page.insert_text((20, 90), "Outside figure box", fontsize=5)
            doc.save(self.pdf)

    def test_built_paper_region(self):
        _, violations = audit(self.pdf, 1, 9, None, [10, 10, 110, 54], ["Axis label"])
        self.assertEqual(violations, [])

    def test_small_rendered_text_rejected(self):
        _, violations = audit(self.pdf, 1, 9, 150, None, [])
        self.assertTrue(any(v.startswith("'Axis label'") for v in violations))

    def test_missing_label_rejected(self):
        _, violations = audit(self.pdf, 1, 9, None, [10, 10, 110, 54], ["Missing label"])
        self.assertEqual(violations, ["Missing expected label: 'Missing label'"])

    def test_empty_region_rejected(self):
        _, violations = audit(self.pdf, 1, 9, None, [10, 110, 110, 140], [])
        self.assertEqual(violations, ["No searchable text spans inside region."])

    def test_box_must_be_within_page(self):
        with self.assertRaisesRegex(ValueError, "within page"):
            audit(self.pdf, 1, 9, None, [-10, 0, 110, 40], [])


if __name__ == "__main__":
    unittest.main()
