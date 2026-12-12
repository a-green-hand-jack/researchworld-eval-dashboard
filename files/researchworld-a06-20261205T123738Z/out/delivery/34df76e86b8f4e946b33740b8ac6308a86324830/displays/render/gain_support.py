"""Threshold-aligned bins for displaying apparent vs. fresh paired gains.

This is only a display transform. The experiment's independent decision counts
remain authoritative; compare them against ``BinnedGain.threshold_counts``.
"""

from dataclasses import dataclass
from operator import index

import numpy as np


@dataclass(frozen=True)
class BinnedGain:
    edges_pp: np.ndarray
    # [search bin, fresh bin]. Use counts.T for a Cartesian plot.
    counts: np.ndarray

    def threshold_counts(self, threshold_pp):
        """2x2 display counts: rows search, columns fresh; at most / above."""
        j = np.searchsorted(self.edges_pp, threshold_pp)
        if not 0 < j < self.edges_pp.size - 1 or self.edges_pp[j] != threshold_pp:
            raise ValueError("threshold must be an interior bin edge")
        c = self.counts
        return np.array([
            [c[:j, :j].sum(), c[:j, j:].sum()],
            [c[j:, :j].sum(), c[j:, j:].sum()],
        ], dtype=np.int64)


def _score_numerators(values, rows, label):
    a = np.asarray(values)
    if a.ndim != 1 or not a.size or not np.issubdtype(a.dtype, np.integer):
        raise ValueError(f"{label} must be a nonempty vector of integer paired wins minus losses")
    if a.min() < -rows or a.max() > rows:
        raise ValueError(f"{label} exceed the feasible paired-gain range")
    return a.astype(np.int64)


def _ceil_div(numerator, denominator):
    return -((-numerator) // denominator)


def gain_bins(search, fresh, n, r, *, bin_width_pp=1, thresholds_pp=(0, 2)):
    """Tabulate paired counts in shared pp bins with (left, right] closure.

    ``search`` and ``fresh`` are matched wins-minus-losses numerators, with
    denominators ``n`` search rows and ``r`` complement rows. Exact rational
    comparisons via integer cross products put threshold ties on the *at most*
    side, matching a strict ``gain > threshold`` decision. No jitter, clipping,
    floating threshold comparison, or deduplication.
    """
    n, r, width = map(index, (n, r, bin_width_pp))
    thresholds = tuple(map(index, thresholds_pp))
    if not (0 < n <= 10**12 and 0 < r <= 10**12 and 0 < width <= 100):
        raise ValueError("need positive bounded denominators and bin width")
    if len(set(thresholds)) != len(thresholds) or any(not -100 <= v <= 100 for v in thresholds):
        raise ValueError("need distinct feasible thresholds in integer percentage points")
    x = 100 * _score_numerators(search, n, "search numerators")
    y = 100 * _score_numerators(fresh, r, "fresh numerators")
    if x.shape != y.shape:
        raise ValueError("search and fresh vectors must have the same length")
    # Make the leftmost edge strictly smaller than every observation; keep
    # both ends of each threshold present even if one side has no episodes.
    low = width * min((int(x.min()) - 1) // (n * width),
                      (int(y.min()) - 1) // (r * width),
                      *((v - 1) // width for v in thresholds))
    high = width * max(_ceil_div(int(x.max()), n * width),
                       _ceil_div(int(y.max()), r * width),
                       *(_ceil_div(v + 1, width) for v in thresholds))
    edges = np.union1d(np.arange(low, high + width, width, dtype=np.int64),
                       np.asarray(thresholds, dtype=np.int64))
    xi = np.searchsorted(edges * n, x, side="left") - 1
    yi = np.searchsorted(edges * r, y, side="left") - 1
    side = edges.size - 1
    if min(xi.min(), yi.min()) < 0 or max(xi.max(), yi.max()) >= side:
        raise RuntimeError("binning lost observations")
    counts = np.bincount(side * xi + yi, minlength=side**2).reshape(side, side)
    return BinnedGain(edges, counts)
