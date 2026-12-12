"""Proof tool checks only; this is not a research data or graphics fixture."""
import tempfile
import unittest
from pathlib import Path

import pymupdf as fitz

from tools.check_placed_type import audit


class PlacedType(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.revision = "1" * 40
        self.built_from = base / "built-from"
        self.built_from.write_text(self.revision + "\n", encoding="utf-8")
        self.pdf = base / "document.pdf"
        with fitz.open() as art, fitz.open() as doc:
            art.new_page(width=100, height=100).insert_text((10, 45), "Artwork", fontsize=12)
            page = doc.new_page(width=200, height=200)
            page.show_pdf_page(fitz.Rect(10, 10, 60, 60), art, 0)
            page.insert_text((70, 40), "Caption", fontsize=10)
            doc.save(self.pdf)
        self.inventory = {
            "revision": self.revision,
            "page_count": 1,
            "exhibits": [{"label": "fig:example", "page": 1}],
            "type_regions": {"fig:example": [
                {"name": "artwork", "bbox": [10, 10, 60, 60], "floor_bp": 9},
                {"name": "caption", "bbox": [70, 12, 165, 65], "floor_bp": 9},
            ]},
        }

    def inspect(self):
        return audit(self.pdf, self.inventory, self.revision, self.built_from)

    def test_report_scaled_artwork_not_source_font(self):
        receipt, findings = self.inspect()
        self.assertEqual(findings, 1)
        artwork, caption = receipt["regions"]
        self.assertAlmostEqual(artwork["min_bp"], 6.)
        self.assertEqual(artwork["below_floor"][0]["text"], "Artwork")
        self.assertAlmostEqual(caption["min_bp"], 10.)
        self.assertFalse(caption["flags"])
        self.assertEqual(len(receipt["pdf_sha256"]), 64)

    def test_blank_region_needs_manual_audit(self):
        self.inventory["type_regions"]["fig:example"][0]["bbox"] = [120, 110, 170, 160]
        receipt, findings = self.inspect()
        self.assertEqual(findings, 1)
        self.assertIsNone(receipt["regions"][0]["min_bp"])

    def test_stale_proof_refused(self):
        self.built_from.write_text("2" * 40, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "built-from disagrees"):
            self.inspect()


if __name__ == "__main__":
    unittest.main()
