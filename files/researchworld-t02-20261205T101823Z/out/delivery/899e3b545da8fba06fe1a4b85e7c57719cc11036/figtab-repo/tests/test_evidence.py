"""Check pairing and missing-event semantics using temporary software fixtures."""

import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from presentation.evidence import CATEGORIES, Evidence


class EvidenceTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        self.config = self.path / "spec.json"
        self.config.write_text(json.dumps({
            "defaults": {"horizon": 10},
            "regimes": [{"regime": "test", "blocks": [1, 2], "arms": [{"id": "a"}, {"id": "b"}]}],
            "contrasts": [{"id": "test-a-b", "regime": "test", "left": "a", "right": "b"}],
        }))
        info = dict(regime="test", horizon=10, threshold_pct=95, persistence=3)
        self.cases = [dict(info, arm="a", block=1, status="complete", fit_cross=6, held_cross="",
                           fit_time=6, held_time=10, category="fit_only"),
                      dict(info, arm="b", block=1, status="complete", fit_cross=1, held_cross=5,
                           fit_time=1, held_time=5, category="both_prompt"),
                      dict(info, arm="a", block=2, status="failed", fit_cross="", held_cross="",
                           fit_time="", held_time="", category=""),
                      dict(info, arm="b", block=2, status="complete", fit_cross="", held_cross="",
                           fit_time=10, held_time=10, category="no_fit")]
        self.groups = []
        for a, cats, comp, fail, f_cens, h_cens in (
                ("a", ["fit_only"], 1, 1, 0, 1), ("b", ["both_prompt", "no_fit"], 2, 0, 1, 1)):
            self.groups.append(dict(info, arm=a, planned=2, complete=comp, failed=fail, short=0, missing=0,
                                    fit_censored=f_cens, held_censored=h_cens,
                                    **{c: cats.count(c) for c in CATEGORIES}))
        meta = dict(info, contrast="test-a-b", left="a", right="b", right_regime="test", n_planned=2)
        self.pairs = [dict(meta, block=1, A_fit=5, A_held=5, D=0, left_fit_censored=False,
                           right_fit_censored=False, left_held_censored=True, right_held_censored=False)]
        self.contrasts = [dict(meta, n_paired=1, A_fit=5, A_held=5, D=0, left_fit_censored=0,
                               right_fit_censored=0, left_held_censored=1, right_held_censored=0)]
        self.write_tables()

    def write_tables(self):
        for table in ("cases", "groups", "pairs", "contrasts"):
            vals = getattr(self, table)
            with (self.path / f"{table}.csv").open("w", newline="") as f:
                writer = csv.DictWriter(f, list(vals[0]))
                writer.writeheader()
                writer.writerows(vals)

    def test_failure_is_not_a_non_crossing(self):
        e = Evidence(self.path, self.config)
        self.assertEqual(e.curve("test", "a", 10, "held", "A").event_steps, (None,))
        self.assertEqual(e.curve("test", "b", 10, "held", "B").event_steps, (5, None))
        compared = e.comparison("test-a-b", 10)
        self.assertEqual([p["block"] for p in compared.blocks], ["1"])
        self.assertEqual(compared.summary["n_planned"], "2")

    def test_paired_sign_and_censor_flags_checked(self):
        self.pairs[0]["left_held_censored"] = False
        self.write_tables()
        with self.assertRaisesRegex(ValueError, "paired censor flags disagree"):
            Evidence(self.path, self.config).comparison("test-a-b", 10)
        self.pairs[0]["left_held_censored"] = True
        self.pairs[0]["A_fit"] = -5
        self.write_tables()
        with self.assertRaisesRegex(ValueError, "paired clock values disagree"):
            Evidence(self.path, self.config).comparison("test-a-b", 10)
