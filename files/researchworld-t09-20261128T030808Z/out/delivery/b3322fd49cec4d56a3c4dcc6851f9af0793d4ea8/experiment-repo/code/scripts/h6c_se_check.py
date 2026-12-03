"""Check of the paired SE of H6c (pre-registration rev. 9) against a within-arm pairs bootstrap of the same difference.

Usage: python3 scripts/h6c_se_check.py GRAPHS_DIR GRAPH MECH P [REPS] [B]

Replications of the H6b cell (sigma 1, gamma 1, Bernoulli; seeds as run_grid.py). Per replication: se_diff from
estimators.per_arm_range_diff_se, and the SD over B within-arm unit bootstraps of the same difference (range 3 minus
range 1 REG-A, refit on the resampled rows; exposures are those of the realised draw). Prints the per-replication pairs
and the ratio of the RMS of se_diff to the RMS of the bootstrap SDs.
"""

import sys
import zlib
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from gate_sim import dgp, estimators, study  # noqa: E402


def contrib(X1, X3, y, w, c1, c3):
    """One arm's part of the difference, sign included: (range-3 minus range-1) prediction at the arm's corner."""
    b1 = estimators._ols_fit(X1, y)
    b3 = estimators._ols_fit(X3, y)
    return (1 if w == 1 else -1) * float(c3 @ b3 - c1 @ b1)


def main(graphs_dir, graph, mech, p, reps=20, B=200):
    net, _ = study.load_network(graphs_dir, graph)
    label = f"{graph}|{mech}|{p}|1.0|bernoulli|1.0"
    seed = zlib.crc32(label.encode())
    rec = []
    for r in range(reps):
        rng = np.random.default_rng([seed, r])
        z, y = dgp.draw(net, mech, p, 1.0, study.TAU, study.SIGMA, rng)
        _, se_diff = estimators.per_arm_range_diff_se(net, z, y, 1, 3)
        ex = net.exposures(z)
        X1 = estimators.arm_features(ex, 1)
        X3 = estimators.arm_features(ex, 3)
        boot = np.empty(B)
        for b in range(B):
            brng = np.random.default_rng([seed, r, 5, b])
            total = 0.0
            for w in (0, 1):
                rows = np.flatnonzero(z == w)
                pick = brng.choice(rows, size=rows.size, replace=True)
                total += contrib(X1[pick], X3[pick], y[pick], w, estimators._corner(1, False, w == 1),
                                 estimators._corner(3, False, w == 1))
            boot[b] = total
        rec.append((se_diff, float(boot.std(ddof=1))))
        print(f"rep {r:2d}  se_diff {se_diff:.4f}  pairs bootstrap sd {boot.std(ddof=1):.4f}", flush=True)
    rec = np.array(rec)
    print(f"{graph} {mech} p={p}: RMS se_diff {np.sqrt(np.mean(rec[:, 0] ** 2)):.4f}, RMS bootstrap sd "
          f"{np.sqrt(np.mean(rec[:, 1] ** 2)):.4f}, ratio {np.sqrt(np.mean(rec[:, 0] ** 2)) / np.sqrt(np.mean(rec[:, 1] ** 2)):.3f}")


if __name__ == "__main__":
    args = sys.argv[1:]
    main(args[0], args[1], args[2], float(args[3]), *(int(a) for a in args[4:]))
