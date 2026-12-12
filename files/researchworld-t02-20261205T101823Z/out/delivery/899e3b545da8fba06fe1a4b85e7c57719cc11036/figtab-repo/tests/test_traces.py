"""Exercise the trace adapter with a minimal synthetic schema fixture."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
import numpy as np

from presentation.panels import ClockCurve, draw_clock_panel, draw_trajectory_pair
from presentation.traces import Trace, stack_series


class RawTraceTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.status = {
            "config": {"spec": {"cadence": 50}, "block": 42, "loss": "ce"},
            "n": [5, 4, 0, 4], "status": "complete", "last_checkpoint": 100,
        }
        count = np.full((3, 3, 4), -1)
        count[:, 0] = [[0, 1, 0, 1], [3, 0, 0, 0], [5, 3, 0, 3]]
        loss = np.full_like(count, np.nan, dtype=float)
        loss[:, 0] = [[15, 12, 0, 12], [5, 8, 0, 8], [0.5, 4, 0, 4]]
        self.arrays = dict(step=[0, 50, 100], n=self.status["n"], correct=count, loss_sum=loss)
        self.save_fixture()

    def save_fixture(self):
        (self.path / "status.json").write_text(json.dumps(self.status))
        np.savez(self.path / "trace.npz", **self.arrays)

    def test_counts_loss_and_availability(self):
        trace = Trace.load(self.path)
        np.testing.assert_allclose(trace.series("accuracy", "train"), [0, 60, 100])
        np.testing.assert_allclose(trace.series("accuracy", "held"), [25, 0, 75])
        np.testing.assert_allclose(trace.series("loss", "held"), [3, 2, 1])
        self.assertTrue(np.all(np.isnan(trace.series("accuracy", "held_transpose_seen"))))
        self.assertTrue(np.all(np.isnan(trace.series("accuracy", "train", branch="extra"))))
        capped = Trace.load(self.path, through=50)
        self.assertEqual(capped.step.tolist(), [0, 50])
        with self.assertRaisesRegex(ValueError, "no checkpoint"):
            Trace.load(self.path, through=99)

    def test_bad_status_or_bad_split_totals_not_silent(self):
        self.status["last_checkpoint"] = 75
        self.save_fixture()
        with self.assertRaisesRegex(ValueError, "status/checkpoint"):
            Trace.load(self.path)
        self.status["last_checkpoint"] = 100
        self.arrays["correct"][0, 0, 1] = 0
        self.save_fixture()
        with self.assertRaisesRegex(ValueError, "held-out strata"):
            Trace.load(self.path)

    def test_no_pseudoreplication_in_stack(self):
        trace = Trace.load(self.path)
        with self.assertRaisesRegex(ValueError, "duplicate blocks"):
            stack_series([trace, trace], "loss", "train")

    def test_plot_coordinates_and_denominators(self):
        trace = Trace.load(self.path)
        fig, (clock, acc, loss) = plt.subplots(ncols=3)
        self.addCleanup(plt.close, fig)
        draw_clock_panel(clock, [ClockCurve("Arm", (50, None))], horizon=100)
        np.testing.assert_allclose(clock.lines[0].get_ydata(), [0, 50, 50])
        self.assertEqual(clock.lines[0].get_label(), "Arm (1/2)")
        draw_trajectory_pair(acc, loss, [trace], title="Fixture")
        np.testing.assert_allclose(acc.lines[1].get_ydata(), [0, 60, 100])
        np.testing.assert_allclose(loss.lines[-1].get_xdata(), [0, 0.05, 0.1])
        np.testing.assert_allclose(loss.lines[-1].get_ydata(), [3, 2, 1])
