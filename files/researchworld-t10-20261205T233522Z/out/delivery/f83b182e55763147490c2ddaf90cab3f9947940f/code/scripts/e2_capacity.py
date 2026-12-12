"""E2 capacity sweep (C2a): is the V_r/sigma^2 of E2 still rising with learner capacity?  Same definition as audit_e2.py:
V_r/sigma^2 = MSE_affine / MSE_learner - 1 with 5-fold out-of-fold squared errors on the full pool, learner sees (f, X) = every
column the pool has.  Capacity ladders (fixed here, before the run; none tuned on any interval result):
  hgb: (max_iter, max_leaf_nodes, lr) in (50,7,.1) (200,15,.1)=E2's hgb, (600,31,.1), (1500,63,.05), (3000,127,.05)
  rf (alphafold only): RandomForest 200 trees, min_samples_leaf in (50, 10, 2), max_features 0.5
  mlp (alphafold only): MLP (32,32), (128,128), (256,256,256), standardized inputs, early stopping (10% validation inside each training fold)
Each learner is fit with fold seeds 0 and 1 (the two largest GBM rungs: seed 0 only); the row bootstrap (B=1000, paired over rows, fold seed 0) treats the pool as a sample, as in E2.
The ladder's maximum is a selection over capacities: it is an optimistic envelope, so the table lists every rung.
Output: results/e2_capacity.csv (one row per dataset, learner, rung).  Usage: python3 scripts/e2_capacity.py DATA_DIR OUT_CSV DATASET [DATASET...]"""
import sys, time, csv, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
from src import realsim as S, learners as Ln
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler

B = 1000
RUNGS = {"hgb": [(50, 7, .1), (200, 15, .1), (600, 31, .1), (1500, 63, .05), (3000, 127, .05)],
         "rf": [(50,), (10,), (2,)], "mlp": [((32, 32),), ((128, 128),), ((256, 256, 256),)]}


def make(kind, p, seed):
    if kind == "hgb": return HistGradientBoostingRegressor(max_iter=p[0], max_leaf_nodes=p[1], learning_rate=p[2], early_stopping=False, random_state=seed)
    if kind == "rf": return RandomForestRegressor(200, min_samples_leaf=p[0], max_features=0.5, n_jobs=-1, random_state=seed)
    return MLPRegressor(hidden_layer_sizes=p[0], early_stopping=True, validation_fraction=0.1, max_iter=200, random_state=seed)


def oof(kind, p, Z, y, seed):
    n = len(y); perm = np.random.default_rng(seed).permutation(n); out = np.empty(n)
    for te in np.array_split(perm, 5):
        tr = np.setdiff1d(perm, te, assume_unique=True)
        if kind == "affine":
            L = Ln.LinearBasis("affine").prepare(Z); out[te] = L.B(Z[te]) @ L.fit(Z[tr], y[tr])
        elif kind == "mlp":
            sc = StandardScaler().fit(Z[tr]); ys = y[tr].std()
            out[te] = make(kind, p, seed).fit(sc.transform(Z[tr]), y[tr] / ys).predict(sc.transform(Z[te])) * ys
        else:
            out[te] = make(kind, p, seed).fit(Z[tr], y[tr]).predict(Z[te])
    return out


def main(ddir, outcsv, names):
    rng = np.random.default_rng(0); rows = []
    for name in names:
        # on Ibex there is no ppi_py: the pools were exported once as data/e4/pools/cap_<name>.npz (Y, f, X) and are read through the e4_ branch of load_pool
        Y, Z = S.load_pool("e4_cap_" + name if os.path.exists(f"{ddir}/e4/pools/cap_{name}.npz") else name, ddir); M = len(Y)
        kinds = ["hgb"] + (["rf", "mlp"] if name == "alphafold" else [])
        if os.environ.get("CAP_KINDS"): kinds = os.environ["CAP_KINDS"].split(",")  # rerun of one learner after a fix
        ea = [(Y - oof("affine", None, Z[:, :1], Y, s)) ** 2 for s in (0, 1)]
        idxs = [rng.integers(0, M, M) for _ in range(B)]
        for k in kinds:
            for p in RUNGS[k]:
                t0 = time.time(); seeds = (0, 1) if (k != "hgb" or p[0] <= 600) else (0,)  # the two largest GBM rungs: fold seed 0 only (cost)
                ek = [(Y - oof(k, p, Z, Y, s)) ** 2 for s in seeds]
                est = [ea[s].mean() / ek[s].mean() - 1 for s in seeds] + [np.nan] * (2 - len(seeds))
                bs = np.array([ea[0][i].mean() / ek[0][i].mean() - 1 for i in idxs]); lo, hi = np.percentile(bs, [2.5, 97.5])
                rows.append(dict(dataset=name, M=M, n_columns=Z.shape[1], learner=k, rung="/".join(str(x) for x in p).replace(" ", ""),
                                 Vr_over_sigma2=est[0], ci_lo=lo, ci_hi=hi, foldseed1=est[1], mse_affine=ea[0].mean(), mse_learner=ek[0].mean(),
                                 seconds=time.time() - t0))
                print(rows[-1], flush=True)
                with open(outcsv, "w", newline="") as fh:
                    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
