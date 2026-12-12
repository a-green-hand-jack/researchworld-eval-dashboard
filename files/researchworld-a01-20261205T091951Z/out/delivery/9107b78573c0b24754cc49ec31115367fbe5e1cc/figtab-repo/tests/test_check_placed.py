"""Audit the audit: transient build warnings and disallowed fonts."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tools.check_placed import font_problems, log_problems


class ProofAuditTests(TestCase):
    def test_use_only_final_tex_pass(self):
        with TemporaryDirectory() as tmp:
            log = Path(tmp) / "build.log"
            log.write_text("\n".join([
                "This is pdfTeX, Version ...",
                "Reference `first-pass' on page 1 undefined",
                "This is BibTeX, Version ...",
                "This is pdfTeX, Version ...",
                r"Overfull \hbox (1.0pt too wide) in paragraph",
            ]))
            self.assertEqual(len(log_problems(log)), 1)
            self.assertIn("build.log:5: Overfull", log_problems(log)[0])

    def test_flag_type3_and_unembedded(self):
        rows = [
            "font name  type          encoding     emb sub uni object ID",
            "---------------------------------------------------------",
            "test       CID TrueType  Identity-H   yes yes yes 1 0",
            "[none]     Type 3        Custom       yes no  no  2 0",
            "Other      TrueType      Custom       no  no  no  3 0",
        ]
        errors = font_problems("\n".join(rows))
        self.assertEqual(len(errors), 2)
        self.assertIn("Type 3", errors[0])
        self.assertIn(" 3 0", errors[1])
