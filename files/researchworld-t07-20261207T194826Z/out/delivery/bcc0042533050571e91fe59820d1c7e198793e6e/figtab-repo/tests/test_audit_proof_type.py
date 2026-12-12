"""PDF type measurement fixture, not a placed candidate proof check."""

import hashlib
from pathlib import Path
import tempfile
import unittest

import pymupdf as fitz

from audit_proof_type import audit


class TestProofType(unittest.TestCase):
    def test_receipt_and_regions(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf, receipt = Path(tmp) / "fixture.pdf", Path(tmp) / "built-from"
            with fitz.open() as doc:
                page = doc.new_page()
                page.insert_text((15, 25), "Within the exhibit", fontsize=9)
                page.insert_text((15, 45), "Too small here", fontsize=7)
                page.insert_text((15, 95), "Outside the exhibit", fontsize=5)
                doc.save(pdf)
            revision = "a" * 40
            receipt.write_text(revision + "\n")
            spec = {"revision": revision, "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
                    "page_count": 1,
                    "regions": [{"label": "fixture", "page": 1, "minimum_tex_pt": 8,
                                 "rect_bp": [8, 8, 150, 60]}]}
            result = audit(pdf, receipt, spec)
            self.assertEqual(result["regions"][0]["n_spans"], 2)
            self.assertEqual(result["regions"][0]["below_floor"][0]["text"], "Too small here")
            with self.assertRaisesRegex(ValueError, "differs from proof"):
                audit(pdf, receipt, {**spec, "sha256": "bad hash"})
            with self.assertRaisesRegex(ValueError, "identical full source commit"):
                audit(pdf, receipt, {**spec, "revision": "b" * 40})


if __name__ == "__main__":
    unittest.main()
