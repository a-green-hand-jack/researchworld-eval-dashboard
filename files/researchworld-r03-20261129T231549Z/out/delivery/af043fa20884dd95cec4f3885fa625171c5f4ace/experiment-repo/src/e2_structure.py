"""E2: structure of the MTEB block, dense and in the sparse-history and temporal matrices.

Matrices (all from the complete block of load_block, 95 models x 188 tasks, unless stated):
- dense: complete submatrix, column z-scored over all models (singular-value shares, participation ratio, rank curve);
- temporal: the 76 training models of the temporal split (the 19 most recent models held out), z-scored on the
  training models only (singular-value shares, participation ratio, rank curve);
- sparse rho: every cell of the dense block dropped at random with probability rho (seed 0), z-scored on the observed
  cells; only the held-out-cell rank curve is reported, because the shares need a complete matrix.
- helm: the HELM Lite complete-case block (90 models x 10 scenarios), z-scored over the models (Table 1 of the paper).

The held-out-cell rank curve holds out 20% of the cells (of the observed cells for sparse) at random (5 repetitions),
fits a rank-r ALS on the rest and reports the RMSE on the held-out cells for r = 0 (column mean) to 12. This is an
interpolation diagnostic, not the fold-in setting of the protocol.

Usage: python3 e2_structure.py [dense|temporal|sparse:<rho>|helm]. Writes /hutian/work/results/e2_structure[_<name>].txt.
"""

import sys

import numpy as np

sys.path.insert(0, "/hutian/repo/src")
from common import als_fit, load_block, load_helm  # noqa: E402
from run_protocol import temporal_split  # noqa: E402

RES = "/hutian/work/results"
R_GRID = list(range(0, 13))
LAMS = [0.1, 1.0]
HOLD = 0.2
REPS = 5
DROP_SEED = 100  # separate from the hold-out seeds 0..REPS-1, which would otherwise select no observed cells


def matrix(kind):
    if kind == "helm":
        Y = load_helm().values
        return (Y - Y.mean(axis=0)) / Y.std(axis=0), f"HELM Lite complete cases: {Y.shape[0]} models x {Y.shape[1]} scenarios (column z-scored)"
    B, _ = load_block(min_models=100)
    Y = B.values
    if kind == "dense":
        return (Y - Y.mean(axis=0)) / Y.std(axis=0), f"{Y.shape[0]} models x {Y.shape[1]} tasks (complete submatrix, column z-scored)"
    if kind == "temporal":
        tr, _ = temporal_split(B.index.values)[0]
        Yt = Y[tr]
        Z = (Yt - Yt.mean(axis=0)) / Yt.std(axis=0)
        return Z, f"temporal training block: {Z.shape[0]} of {Y.shape[0]} models x {Y.shape[1]} tasks (z-scored on the training models)"
    rho = float(kind.split(":")[1])
    drop = np.random.default_rng(DROP_SEED).random(Y.shape) < rho
    Yo = np.where(drop, np.nan, Y)
    Z = (Yo - np.nanmean(Yo, axis=0)) / np.nanstd(Yo, axis=0)
    observed = np.mean(~np.isnan(Z))
    return Z, f"sparse, rho = {rho}: {Z.shape[0]} x {Z.shape[1]} with {100 * (1 - observed):.1f}% of cells missing (z-scored on observed cells)"


def main(kind):
    Z, desc = matrix(kind)
    M, N = Z.shape
    lines = [desc]
    if kind.startswith("sparse"):
        lines.append("singular-value shares not reported (incomplete matrix)")
    else:
        s = np.linalg.svd(Z, compute_uv=False)
        lam = s ** 2 / np.sum(s ** 2)
        lines.append("singular-value shares (top 10): " + ", ".join(f"{x:.3f}" for x in lam[:10]))
        lines.append("cumulative share at r = 1, 2, 5, 10: " + ", ".join(f"{np.sum(lam[:r]):.3f}" for r in [1, 2, 5, 10]))
        pr = np.sum(s ** 2) ** 2 / np.sum(s ** 4)
        lines.append(f"participation ratio (sum s^2)^2 / sum s^4: {pr:.2f}")
    lines.append("")
    lines.append("held-out-cell RMSE (z scale), 20% of cells, 5 repetitions; best lambda per r:")

    rows = {r: [] for r in R_GRID}
    for rep in range(REPS):
        rng = np.random.default_rng(rep)
        pool = ~np.isnan(Z) if kind.startswith("sparse") else np.ones(Z.shape, bool)
        hold = (rng.random(Z.shape) < HOLD) & pool
        assert hold.any()
        Zt = np.where(hold, np.nan, Z)
        for r in R_GRID:
            if r == 0:
                pred = np.nanmean(Zt, axis=0)[None, :].repeat(M, axis=0)
                rows[r].append(float(np.sqrt(np.mean((pred[hold] - Z[hold]) ** 2))))
                continue
            best = np.inf
            for lm in LAMS:
                V, U = als_fit(Zt, r, lam=lm, seed=rep)
                pred = U @ V.T
                e = float(np.sqrt(np.mean((pred[hold] - Z[hold]) ** 2)))
                best = min(best, e)
            rows[r].append(best)
    for r in R_GRID:
        lines.append(f"  r = {r:2d}: RMSE {np.mean(rows[r]):.4f} (sd over reps {np.std(rows[r]):.4f})")
    text = "\n".join(lines) + "\n"
    print(text, end="")
    name = "" if kind == "dense" else "_" + kind.replace(":", "")
    with open(f"{RES}/e2_structure{name}.txt", "w") as f:
        f.write(text)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "dense")
