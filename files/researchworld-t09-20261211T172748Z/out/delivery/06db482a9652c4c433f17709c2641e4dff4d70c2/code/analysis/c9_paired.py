"""C9: paired RMSE ratio of each Tier A learner to the Chin regression, with a two-stage bootstrap interval over cells and graph draws.
    python analysis/c9_paired.py RAWA_DIR OUT.csv
Per (learner, mechanism): the cells are the Tier A runs (s = 0.5, m = 0.5, Bernoulli, 200 assignments on each graph draw); a cell's ratio is
sqrt(sum err_learner^2 / sum err_chin^2) over all its draws (the same assignments for both estimators); the summary is the geometric mean of the
cell ratios (each cell weighs the same). The interval resamples cells, then graph draws within each resampled cell (B = 2000). Draws where either
estimator is undefined are dropped from both. `ratio_ci_hi < 0.95` would be the refutation of C9 (Outline: equivalence margin +-5%)."""
import glob
import os
import pickle
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from gate import mech, tierA  # noqa: E402

B = 2000
MARGIN = 0.05
LEARNERS = [e for e in tierA.AEST if e.startswith("A_")]


def main(rawA, out):
    R = 0
    cells = {}                                    # (learner, mechanism) -> list of (e2 per graph draw, c2 per graph draw)
    for f in sorted(glob.glob(os.path.join(rawA, "*.pkl"))):
        o = pickle.load(open(f, "rb"))
        cfg = o["cfg"]
        G, R = cfg["G"], cfg["R"]                 # the same in every Tier A run
        th = o["tau_hat"].astype(float)
        tau = np.repeat(o["tau"], R, axis=0)
        err = (th - tau[:, None, :]) / tau[:, None, :]
        ic = tierA.AEST.index("chin")
        for j in tierA.TEST_COLS:
            m, s = mech.COLS[j]
            if s == 0:
                continue
            for e in LEARNERS:
                xe, xc = err[:, tierA.AEST.index(e), j].reshape(G, R), err[:, ic, j].reshape(G, R)
                ok = ~(np.isnan(xe) | np.isnan(xc))
                if not ok.any():                      # the learner is not defined on this cell (A_ada at d = 80, p = 0.25, 0.75)
                    continue
                cells.setdefault((e, m), []).append((np.where(ok, xe ** 2, 0).sum(1), np.where(ok, xc ** 2, 0).sum(1)))
    rng = np.random.default_rng(20261211)
    rows = []

    def cell_logratio(cs, idx_c, rng_):
        v = []
        for ci in idx_c:
            e2, c2 = cs[ci]
            gi = rng_.integers(0, len(e2), len(e2))
            v.append(0.5 * np.log(e2[gi].sum() / c2[gi].sum()))
        return np.mean(v)

    groups = {}
    for (e, m), cs in cells.items():
        groups[(e, m)] = cs
    smooth = list("abcef")
    for e in LEARNERS:
        groups[(e, "a,b,c,e,f")] = [c for m in smooth for c in cells[(e, m)]]
    for (e, m), cs in sorted(groups.items()):
        n = len(cs)
        pt = np.mean([0.5 * np.log(a.sum() / b.sum()) for a, b in cs])
        cell_ratios = np.exp([0.5 * np.log(a.sum() / b.sum()) for a, b in cs])
        bs = np.array([cell_logratio(cs, rng.integers(0, n, n), rng) for _ in range(B)])
        lo, hi = np.exp(np.percentile(bs, [2.5, 97.5]))
        rows.append(dict(learner=e, mechanism=m, n_cells=n, draws_per_cell=len(cs[0][0]) * R, geo_mean_ratio_to_chin=float(np.exp(pt)),
                         ratio_ci_lo=float(lo), ratio_ci_hi=float(hi), median_cell_ratio=float(np.median(cell_ratios)),
                         share_cells_below_1=float((cell_ratios < 1).mean()), refutes_C9=bool(hi < 1 - MARGIN),
                         equivalent_within_margin=bool(lo > 1 - MARGIN and hi < 1 + MARGIN)))
    pd.DataFrame(rows).to_csv(out, index=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
