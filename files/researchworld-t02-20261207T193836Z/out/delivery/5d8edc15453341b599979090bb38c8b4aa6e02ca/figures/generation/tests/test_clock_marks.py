"""Endpoint mark invariants, exercised only with non-study fixtures."""
import unittest

from tools.clock_marks import Event, assigned_rows, detection_points, fork_shift_marks


class ClockMarks(unittest.TestCase):
    def test_detection_at_h_is_not_censoring_at_h(self):
        events = {"at-zero": Event("detected", 0), "at-H": Event("detected", 6),
                  "miss": Event("censored"), "error": Event("failed")}
        pts, states = detection_points(events, (0, 3, 6), 6)
        self.assertEqual(pts, [(0, 1), (3, 1), (6, 2)])
        self.assertEqual(states, {"detected": 2, "censored": 1, "failed": 1})

    def test_anchors_not_evaluation_times(self):
        events = {"first": Event("detected", 3), "miss": Event("censored")}
        self.assertEqual(detection_points(events, (3,), 6)[0], [(0, 0), (3, 1), (6, 1)])
        with self.assertRaisesRegex(ValueError, "off the executed checkpoint"):
            detection_points(events, (2, 4), 6)

    def test_one_point_per_pair_or_missing_state(self):
        narrow = {"later": Event("detected", 3), "earlier": Event("censored"),
                  "both_cap": Event("censored"), "both_hit": Event("detected", 6),
                  "retry_failed": Event("failed"), "tie-later": Event("detected", 3)}
        bf = {"later": Event("censored"), "earlier": Event("detected", 1),
              "both_cap": Event("censored"), "both_hit": Event("detected", 6),
              "retry_failed": Event("censored"), "tie-later": Event("censored")}
        known, unknown = fork_shift_marks(narrow, bf, 6)
        self.assertEqual(known[("detected", "censored", 3)], ("later", "tie-later"))
        self.assertEqual(known[("censored", "detected", -5)], ("earlier",))
        self.assertEqual(known[("censored", "censored", 0)], ("both_cap",))
        self.assertEqual(known[("detected", "detected", 0)], ("both_hit",))
        self.assertEqual(unknown, {("failed", "censored"): ("retry_failed",)})
        self.assertEqual(sum(map(len, known.values())) + sum(map(len, unknown.values())), 6)

    def test_no_silent_intersection_or_omission(self):
        with self.assertRaisesRegex(ValueError, "same full assigned roster"):
            fork_shift_marks({"first": Event("detected", 2)}, {}, 6)
        rows = [("first", Event("detected", 2)), ("error", Event("missing"))]
        self.assertEqual(assigned_rows(["first", "error"], rows, *self.getters(), 6), dict(rows))
        with self.assertRaisesRegex(ValueError, "roster mismatch"):
            assigned_rows(["first", "error", "omitted"], rows, *self.getters(), 6)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            assigned_rows(["first", "error"], rows + [rows[0]], *self.getters(), 6)

    def test_nonresults_do_not_carry_event_times(self):
        for state in ("censored", "failed", "missing", "not_run"):
            with self.assertRaisesRegex(ValueError, "carries a detection time"):
                Event(state, 6).capped(6)
        for t in (-1, 7, True):
            with self.assertRaisesRegex(ValueError, "detection outside"):
                Event("detected", t).capped(6)

    @staticmethod
    def getters():
        return (lambda row: row[0], lambda row: row[1])


if __name__ == "__main__":
    unittest.main()
