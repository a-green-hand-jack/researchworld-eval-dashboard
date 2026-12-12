"""Check PDF typography tooling with text-only fixtures (no study evidence)."""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pymupdf

from presentation.audit_pdf import main
from presentation.style import figure_at_width, result_style, save_pdf, tex_pt_to_bp


class PdfLayoutTest(unittest.TestCase):
    def test_native_width_and_scaled_font(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.pdf"
            with result_style(min_font_bp=tex_pt_to_bp(8)):
                fig = figure_at_width(tex_pt_to_bp(240), 72)
                fig.text(0.2, 0.6, "Typesize fixture")
                save_pdf(fig, path)
            with pymupdf.open(path) as doc:
                self.assertAlmostEqual(doc[0].rect.width, tex_pt_to_bp(240), places=3)

            args = [str(path), "--min-tex-pt", "8", "--expect", "Typesize fixture"]
            with redirect_stdout(StringIO()):
                self.assertEqual(main(args + ["--place-width-tex-pt", "240"]), 0)
                self.assertEqual(main(args + ["--place-width-tex-pt", "120"]), 1)

    def test_document_region(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.pdf"
            with pymupdf.open() as doc:
                page = doc.new_page()
                page.insert_text((40, 40), "Inspectable text", fontsize=8)
                page.insert_text((40, 130), "Tiny nearby text", fontsize=7)
                doc.save(path)

            args = [str(path), "--min-tex-pt", "8", "--page", "1"]
            with redirect_stdout(StringIO()):
                self.assertEqual(main(args), 1)
                self.assertEqual(main(args + ["--box-bp", "0", "0", "200", "80",
                                              "--expect", "Inspectable text"]), 0)
                self.assertEqual(main(args + ["--box-bp", "0", "0", "200", "80",
                                              "--expect", "Tiny nearby text"]), 1)
                self.assertEqual(main(args + ["--box-bp", "0", "200", "200", "250"]), 1)
