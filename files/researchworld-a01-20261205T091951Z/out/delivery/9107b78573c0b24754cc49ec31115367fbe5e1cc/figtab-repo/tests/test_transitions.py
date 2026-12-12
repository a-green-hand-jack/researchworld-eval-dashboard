"""Matched-cohort checks for diagnostic count displays."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from transitions import paired_transition_counts, write_transition_table


class TransitionTests(TestCase):
    def test_transition_is_paired_and_preserves_unresolved(self):
        counts = paired_transition_counts(
            {"a": "reversal", "b": "equal", "c": "unknown"},
            {"a": "median_advantage", "b": "equal", "c": "both_empty"},
            {"a", "b"},
        )
        self.assertEqual((counts.n_full, counts.n_retained), (3, 2))
        self.assertEqual(counts.full["reversal", "median_advantage"], 1)
        self.assertEqual(counts.retained["reversal", "median_advantage"], 1)
        self.assertEqual(counts.full["unknown", "both_empty"], 1)
        self.assertEqual(counts.retained["unknown", "both_empty"], 0)
        with TemporaryDirectory() as tmp:
            output = Path(tmp) / "transitions.tex"
            write_transition_table({"Test fixture": counts}, output)
            self.assertIn("Unresolved & 0/0 & 0/0 & 0/0 & 0/0 & 1/0 & 0/0", output.read_text())

    def test_refuse_implicit_intersection(self):
        with self.assertRaisesRegex(ValueError, "exactly the same case keys"):
            paired_transition_counts({"a": "equal"}, {"b": "equal"}, set())

    def test_refuse_diagnostic_subset_not_in_pair(self):
        with self.assertRaisesRegex(ValueError, "retained cases must be a subset"):
            paired_transition_counts({"a": "equal"}, {"a": "equal"}, {"b"})
