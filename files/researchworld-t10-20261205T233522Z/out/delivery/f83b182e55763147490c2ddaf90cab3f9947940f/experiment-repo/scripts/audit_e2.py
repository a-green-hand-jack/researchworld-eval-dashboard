"""E2: full-pool audit of V_r/sigma^2 = MSE_affine / MSE_learner - 1 (out-of-fold, 5-fold, K-fold seeds 0..S-1).

Learners (fixed a priori, none tuned on any interval run):
  affine, quad(deg2), spline3 (cubic, 3 knots, 7 dof), spline7 (cubic, 7 knots, 11 dof), iso (isotonic in f),
  add3 = spline3 in f + linear in non-constant X columns (only datasets with X),
  hgb  = HistGradientBoostingRegressor(max_iter=200, lr=0.1, max_leaf_nodes=15) on (f, X).
Uncertainty: paired row bootstrap (B=1000) over the per-row out-of-fold squared errors, fold-seed 0 -- it treats the
pool as a sample from its data-generating process; fold-partition spread over S seeds is reported separately.
Output: results/e2_audit.csv, one row per (dataset, learner).
Usage: python3 -I scripts/audit_e2.py DATA_DIR OUT_CSV
"""
import sys, time
import numpy as np
sys.path.insert(0, ".")
from src import realsim as S, learners as Ln
from sklearn.isotonic import IsotonicRegression
from sklearn.ensemble import HistGradientBoostingRegressor

DATASETS = ["galaxies", "forest", "alphafold", "gene_expression", "census_income", "census_healthcare",
            "census_education", "plankton", "ballots"]
B = 1000
SEEDS = 3


def oof(kind, Z, y, seed):
    n = len(y)
    perm = np.random.default_rng(seed).permutation(n)
    out = np.empty(n)
    for te in np.array_split(perm, 5):
        tr = np.setdiff1d(perm, te, assume_unique=True)
        if kind in ("affine", "quad", "spline3", "spline7", "add3"):
            L = Ln.LinearBasis({"spline3": "spline", "spline7": "spline", "add3": "add"}.get(kind, kind),
                               nknots=7 if kind == "spline7" else 3).prepare(Z)  # knots from f of all rows (no labels)
            c = L.fit(Z[tr], y[tr]); out[te] = L.B(Z[te]) @ c
        elif kind == "iso":
            out[te] = IsotonicRegression(out_of_bounds="clip").fit(Z[tr, 0], y[tr]).predict(Z[te, 0])
        elif kind == "hgb":
            out[te] = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.1, max_leaf_nodes=15,
                                                    random_state=seed).fit(Z[tr], y[tr]).predict(Z[te])
    return out


def main(ddir, outcsv):
    rng = np.random.default_rng(0)
    rows = []
    for name in DATASETS:
        Y, Z = S.load_pool(name, ddir)
        M = len(Y)
        hasX = Z.shape[1] > 1 and (Z[:, 1:].std(0) > 0).any()
        kinds = ["affine", "quad", "spline3", "spline7", "iso"] + (["add3"] if hasX else []) + ["hgb"]
        binf = len(np.unique(Z[:, 0])) <= 2
        sq = {}
        t0 = time.time()
        for k in kinds:
            if k == "hgb" and M > 200000 and False:
                pass
            sq[k] = [(Y - oof(k, Z, Y, s)) ** 2 for s in range(SEEDS if k in ("affine", "spline3", "add3", "hgb") else 1)]
        ea = sq["affine"][0]
        idxs = [rng.integers(0, M, M) for _ in range(B)]  # same bootstrap rows for every learner (paired)
        for k in kinds:
            if k == "affine":
                continue
            ek = sq[k][0]
            est = ea.mean() / ek.mean() - 1
            bs = np.array([ea[i].mean() / ek[i].mean() - 1 for i in idxs])
            lo, hi = np.percentile(bs, [2.5, 97.5])
            seeds_est = [sq["affine"][s].mean() / sq[k][s].mean() - 1 for s in range(len(sq[k]))] if len(sq[k]) > 1 else [est]
            rows.append(dict(dataset=name, M=M, Y_binary=len(np.unique(Y)) <= 2, f_binary=binf, learner=k,
                             Vr_over_sigma2=est, ci_lo=lo, ci_hi=hi, foldseed_min=min(seeds_est), foldseed_max=max(seeds_est),
                             Ninf_width_ratio=1 / np.sqrt(1 + max(est, 0)), mse_affine=ea.mean(), mse_learner=ek.mean(),
                             var_Y=Y.var()))
        print(name, f"{time.time()-t0:.1f}s", flush=True)
    import csv
    with open(outcsv, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
