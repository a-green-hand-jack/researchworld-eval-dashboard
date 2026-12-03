"""Monte Carlo error of the cluster-scale curves (H5), from the raw rows (no new runs).

Usage: python3 scripts/scale_mc_check.py RESULTS_DIR > RESULTS_DIR/scale_mc_check.txt
Reads RESULTS_DIR/scale/*.csv.gz (run_grid.py --suite scale). For each graph, method and scale: the normalised RMSE of
each mechanism (RMSE over defined draws / (|tau| + |gamma|)), its mean over the six mechanisms, and the standard error
of that mean from a bootstrap over replications (B resamples of each cell's replications, drawn within each cell).
Prints the curve with its SEs and the gap between the minimum and each end of the curve, so the U-shape verdict of
scale_check.py can be read against its own error. Undefined draws are excluded, as in scale_check.py.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

SCALES = ["s5", "s20", "s50", "s200", "s500"]
METHODS = ["REG-A", "REG-O"]
B = 500
SEED = 20261201


def main(results_dir):
    frames = [pd.read_csv(f) for f in sorted((Path(results_dir) / "scale").glob("*.csv.gz"))]
    df = pd.concat(frames, ignore_index=True)
    df = df[df.method.isin(METHODS)].copy()
    df["err2"] = (df.est - df.truth) ** 2
    df["scale"] = df.truth.abs() + 1.0
    df = df[np.isfinite(df.err2)]
    rng = np.random.default_rng(SEED)
    print(f"Mean over the six mechanisms of the normalised RMSE (defined draws), bootstrap SE over {B} resamples")
    print("of each cell's replications. Gap = curve value minus the curve minimum, in units of the SE of the difference\n"
          "from the bootstrap (paired over the same resample).\n")
    for g in sorted(df.graph.unique()):
        for m in METHODS:
            sub = df[(df.graph == g) & (df.method == m)]
            # Per (scale, mech) sums and counts; bootstrap resamples reps within each cell via their squared errors.
            cells = {}
            for (s, mech), c in sub.groupby(["cluster_set", "mech"]):
                cells[(s, mech)] = (c.err2.to_numpy(), c.scale.iloc[0])
            means = np.zeros((B, len(SCALES)))
            point = np.zeros(len(SCALES))
            for j, s in enumerate(SCALES):
                vals = []
                for mech in sorted(sub.mech.unique()):
                    e2, sc = cells[(s, mech)]
                    vals.append((e2, sc))
                point[j] = np.mean([np.sqrt(e2.mean()) / sc for e2, sc in vals])
                boots = np.zeros((B, len(vals)))
                for k, (e2, sc) in enumerate(vals):
                    idx = rng.integers(0, len(e2), size=(B, len(e2)))
                    boots[:, k] = np.sqrt(e2[idx].mean(axis=1)) / sc
                means[:, j] = boots.mean(axis=1)
            k_min = int(np.argmin(point))
            diff_ends = means - means[:, [k_min]]
            se_gap = diff_ends.std(axis=0, ddof=1)
            line = "  ".join(f"{s}:{point[j]:.3f}({means[:, j].std(ddof=1):.3f})" for j, s in enumerate(SCALES))
            print(f"{g:10s} {m:6s} {line}")
            gaps = "  ".join(f"{s}:{point[j] - point[k_min]:+.3f}[{se_gap[j]:.3f}]" for j, s in enumerate(SCALES))
            print(f"{'':10s} {'':6s} min at {SCALES[k_min]}; gap to min {gaps}\n")


if __name__ == "__main__":
    main(sys.argv[1])
