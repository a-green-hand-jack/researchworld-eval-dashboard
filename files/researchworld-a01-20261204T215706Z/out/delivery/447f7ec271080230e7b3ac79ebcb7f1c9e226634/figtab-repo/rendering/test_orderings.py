"""Check disjoint caption categories without making empirical assertions."""

import unittest

from orderings import ORDERING_MODES, Directions, mode_counts


class TestOrderingModes(unittest.TestCase):
    def test_two_types_of_reversal(self):
        all_modes = [
            Directions("a", True, False, True, False),
            Directions("b", False, True, False, False),
            Directions("c", True, True, True, False),
            Directions("d", False, True, True, False),
            Directions("e", False, False, False, False),
            Directions("f", False, True, False, False, resolved=False),
        ]
        self.assertEqual(mode_counts([d.entrant for d in all_modes], all_modes),
                         dict.fromkeys(ORDERING_MODES, 1))

    def test_disallowed_missing_duplicate_or_non_boolean(self):
        record = Directions("a", False, False, True, True)
        with self.assertRaisesRegex(ValueError, "missing 1"):
            mode_counts(["a", "b"], [record])
        with self.assertRaisesRegex(ValueError, "duplicate ordering"):
            mode_counts(["a"], [record, record])
        with self.assertRaisesRegex(ValueError, "must be booleans"):
            mode_counts(["a"], [Directions("a", -1, False, True, False)])


if __name__ == "__main__":
    unittest.main()
