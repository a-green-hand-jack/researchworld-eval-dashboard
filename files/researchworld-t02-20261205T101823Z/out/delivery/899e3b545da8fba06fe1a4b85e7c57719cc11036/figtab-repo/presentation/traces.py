"""Read raw checkpoint traces for descriptive accuracy and loss figures.

The schema follows experiment-repo's train.py: train_case writes status.json
and trace.npz; loss_rows defines casewise losses; STRATA and BRANCHES define
array axes. This module does not determine event times, exclusions, inference,
or the membership of a paired cohort. A caller supplies the plotted run paths
and (if desired) a common truncation horizon confirmed by the analysis owner.
"""

from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np

STRATA = ("train", "held", "held_transpose_seen", "held_transpose_unseen")
BRANCHES = ("full", "core", "extra")


@dataclass(frozen=True)
class Trace:
    status: dict
    step: np.ndarray
    n: np.ndarray
    correct: np.ndarray
    loss_sum: np.ndarray

    @classmethod
    def load(cls, run: Path, *, through: int | None = None):
        run = Path(run)
        status = json.loads((run / "status.json").read_text())
        with np.load(run / "trace.npz", allow_pickle=False) as f:
            step = f["step"]
            n = f["n"]
            correct = f["correct"]
            loss_sum = f["loss_sum"]
        expected = (step.size, len(BRANCHES), len(STRATA))
        if step.ndim != 1 or step.size == 0 or step.dtype.kind not in "iu":
            raise ValueError(f"invalid checkpoint vector in {run}")
        cadence = status["config"]["spec"]["cadence"]
        if not np.array_equal(step, np.arange(step.size) * cadence):
            raise ValueError(f"irregular checkpoints in {run}")
        if step[-1] != status["last_checkpoint"]:
            raise ValueError(f"status/checkpoint mismatch in {run}")
        if n.shape != (len(STRATA),) or not np.array_equal(n, status["n"]):
            raise ValueError(f"status/count mismatch in {run}")
        if n.dtype.kind not in "iu" or np.any(n < 0) or n[0] == 0 or n[1] == 0 or n[2] + n[3] != n[1]:
            raise ValueError(f"invalid stratum counts in {run}")
        if correct.shape != expected or loss_sum.shape != expected:
            raise ValueError(f"invalid checkpoint array shapes in {run}")
        if correct.dtype.kind not in "iu" or np.any(correct < -1) or np.any(correct > n):
            raise ValueError(f"invalid correct counts in {run}")
        if np.any(correct[:, 0, :] < 0) or np.any(~np.isfinite(loss_sum[:, 0, :])):
            raise ValueError(f"missing full-model observations in {run}")
        available = correct[:, :, 1] >= 0
        if np.any((correct[:, :, 2] + correct[:, :, 3])[available] != correct[:, :, 1][available]):
            raise ValueError(f"held-out strata do not sum to the aggregate in {run}")
        if through is not None:
            bounds = np.flatnonzero(step == through)
            if bounds.size != 1:
                raise ValueError(f"{run} has no checkpoint at requested horizon {through}")
            ix = slice(None, int(bounds[0]) + 1)
            step, correct, loss_sum = step[ix], correct[ix], loss_sum[ix]
        return cls(status, step, n, correct, loss_sum)

    def series(self, metric: str, stratum: str, branch: str = "full") -> np.ndarray:
        """Mean loss or percent correct; unknown branch/empty stratum are NaN."""
        k, j = BRANCHES.index(branch), STRATA.index(stratum)
        numer = self.correct[:, k, j]
        if metric == "accuracy":
            values = 100.0 * numer
        elif metric == "loss":
            values = self.loss_sum[:, k, j]
        else:
            raise ValueError(f"unknown metric: {metric!r}")
        if self.n[j] == 0:
            return np.full(self.step.size, np.nan)
        return np.where(numer < 0, np.nan, values / self.n[j])

    @property
    def block(self) -> int:
        return self.status["config"]["block"]

    @property
    def loss(self) -> str:
        return self.status["config"]["loss"]


def stack_series(traces: list[Trace], metric: str, stratum: str, branch: str = "full") -> np.ndarray:
    """Use matched checkpoints; never silently interpolate/impute missing traces."""
    if not traces:
        raise ValueError("no traces to display")
    if len({t.block for t in traces}) != len(traces):
        raise ValueError("a plotted arm has duplicate blocks")
    if any(not np.array_equal(t.step, traces[0].step) for t in traces):
        raise ValueError("compare trajectories on a common checkpoint grid")
    if any(t.loss != traces[0].loss for t in traces):
        raise ValueError("do not summarize different loss definitions in one arm")
    return np.stack([trace.series(metric, stratum, branch) for trace in traces])
