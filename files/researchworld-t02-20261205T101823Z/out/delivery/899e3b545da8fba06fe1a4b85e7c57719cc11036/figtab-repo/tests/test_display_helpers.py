"""Software tests only. Their artificial inputs are not experimental results."""

import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt

from presentation.plot_primitives import (
    Contrast,
    crossing_steps,
    display_style,
    draw_contrasts,
    save_vector_pdf,
)

ROOT = Path(__file__).resolve().parents[1]


class CrossingTests(TestCase):
    def test_tied_events_and_cap_are_not_interchangeable(self):
        c = crossing_steps([None, 0, 4, 4, 10], 10)
        self.assertEqual(c.steps, (0, 0, 4, 10, 10))
        self.assertEqual(c.cumulative_counts, (0, 1, 3, 4, 4))
        self.assertEqual(c.cohort_size, 5)
        self.assertEqual(c.n_observed, 4)
        self.assertEqual(c.fraction[-1], 0.8)

    def test_all_censored_is_valid(self):
        c = crossing_steps([None, None], 10)
        self.assertEqual(c.steps, (0, 10))
        self.assertEqual(c.cumulative_counts, (0, 0))

    def test_invalid_checkpoint_or_cohort(self):
        for steps, horizon in [((), 10), ([11], 10), ([-1], 10), ([True], 10), ([0], 0)]:
            with self.subTest(steps=steps, horizon=horizon), self.assertRaises(ValueError):
                crossing_steps(steps, horizon)


class VectorTests(TestCase):
    def test_exact_values_and_placed_type(self):
        with TemporaryDirectory() as work, display_style(9.1):
            path = Path(work) / "test.pdf"
            fig, ax = plt.subplots(figsize=(5.5, 1.8), layout="constrained")
            try:
                draw_contrasts(ax, [Contrast("Software test", 1, (-2, 3), (1, 0), 2)])
                ax.set_xlabel("Updates")
                self.assertEqual(ax.collections[0].get_offsets()[:, 0].tolist(), [1, 0])
                self.assertEqual(ax.collections[1].get_segments()[0][:, 0].tolist(), [-2, 3])
                self.assertEqual(ax.collections[3].get_offsets()[0, 0], 1)
                self.assertEqual(ax.collections[4].get_offsets()[0, 0], 2)
                save_vector_pdf(fig, path)
            finally:
                plt.close(fig)
            command = [sys.executable, str(ROOT / "presentation/audit_fonts.py"),
                       str(path), "--floor-tex-pt", "9", "--require-text", "Updates"]
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 0)
            shrunk = subprocess.run([*command, "--placed-width-tex-pt", "300"], capture_output=True)
            self.assertEqual(shrunk.returncode, 1)
            self.assertIn(b"undersize", shrunk.stderr)
            placed = subprocess.run([*command, "--rect", "0", "0", "396", "129"],
                                    capture_output=True)
            self.assertEqual(placed.returncode, 0, placed.stderr.decode())
