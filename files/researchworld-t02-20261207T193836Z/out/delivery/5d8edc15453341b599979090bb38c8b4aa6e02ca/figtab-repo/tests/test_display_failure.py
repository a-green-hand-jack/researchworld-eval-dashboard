"""Typed failure display contract: unknown endpoints are not censoring."""
from copy import deepcopy
import unittest

from tools.clock_marks import detection_points, fork_shift_marks
from tools.display_input import EVENT_STATES, Panel


class DisplayFailure(unittest.TestCase):
    def setUp(self):
        self.producer = dict(N_F="", N_Fcap="", N_G="", N_Gcap="", N_last_scored="", N_fail="True",
                             N_failure_type="producer_failure", N_state="event_unknown_producer_failure",
                             execution_disposition="irrecoverable_producer_failure")
        self.invalid = dict(N_F="40", N_G="60", fork_attach="True", fork_valid="False", BF_F="40", BF_Fcap="40",
                            BF_G="", BF_Gcap="", BF_fail="True", BF_last_scored="40", BF_failure_type="invalid_fork",
                            BF_state="event_unknown_invalid_fork", BF_realized_invalid_G="60",
                            BF_realized_invalid_last_scored="100")
        self.p = Panel("non-study", {"horizon": 100, "cadence": 20}, {}, {1: self.producer, 2: self.invalid}, "fixture")

    def test_terminal_producer_unknown_contributes_no_event_at_horizon(self):
        g = self.p.endpoint(1, "N", "G")
        self.assertEqual(g.state, "producer_failure")
        self.assertIn("event_unknown_producer_failure", EVENT_STATES)
        self.assertEqual(g.capped(100), None)
        points, states = detection_points({1: g}, self.p.grid, 100)
        self.assertEqual(points[-1], (100, 0))
        self.assertEqual(states, {"producer_failure": 1})
        self.producer["N_Gcap"] = "100"
        with self.assertRaisesRegex(ValueError, "no scores"):
            self.p.endpoint(1, "N", "G")

    def test_invalid_fork_only_prefix(self):
        f = self.p.endpoint(2, "BF", "F")
        g = self.p.endpoint(2, "BF", "G")
        self.assertEqual((f.state, f.at), ("detected", 40))
        self.assertEqual(g.state, "invalid_fork")
        self.assertIn("event_unknown_invalid_fork", EVENT_STATES)
        self.assertFalse(self.p.usable_fork(2))
        n = deepcopy(self.invalid)
        n.update(N_G="40", BF_G="40", BF_Gcap="40", BF_state="quick_or_tie")
        self.p.by_id[2] = n
        self.assertEqual(self.p.endpoint(2, "BF", "G").at, 40)
        self.assertFalse(self.p.usable_fork(2))  # prefix event does not validate the perturbation
        self.p.by_id[2] = self.invalid
        self.invalid.update(BF_G="60", BF_Gcap="60")
        with self.assertRaisesRegex(ValueError, "only prefix detections"):
            self.p.endpoint(2, "BF", "G")

    def test_unresolved_pair_preserves_type(self):
        n, bf = self.p.endpoint(1, "N", "G"), self.p.endpoint(2, "BF", "G")
        known, unknown = fork_shift_marks({1: n}, {1: bf}, 100)
        self.assertEqual(known, {})
        self.assertEqual(unknown, {("producer_failure", "invalid_fork"): (1,)})


if __name__ == "__main__":
    unittest.main()
