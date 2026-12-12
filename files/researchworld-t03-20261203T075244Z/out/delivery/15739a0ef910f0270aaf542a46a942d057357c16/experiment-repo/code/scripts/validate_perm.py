"""E0b: our antithetic permutation estimator vs shap.PermutationExplainer (library) at equal number of permutations
(shap: max_evals = P*(2d+1) -> P permutations, each evaluated forward and backward).  Same statistics as validate_shap.py."""
import argparse, os, sys, json
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import shap
from shapreli.common import split
from shapreli.estimators import permutation_design
from shapreli.exact import mask_to_index
from shapreli.models import Model

ap = argparse.ArgumentParser()
ap.add_argument("--dataset", default="pima")
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--cache", default="/hutian/work/cache")
ap.add_argument("--n_inst", type=int, default=20)
ap.add_argument("--R", type=int, default=20)
ap.add_argument("--perms", type=int, nargs="+", default=[2, 4, 8])
ap.add_argument("--out", default="/hutian/work/validate")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
sp = split(a.dataset, a.seed)
X, y = sp["X"], sp["y"]
d = X.shape[1]
res = []
for mn in ["rf", "xgb", "lr", "mlp"]:
    z = np.load(f"{a.cache}/{a.dataset}_s{a.seed}_{mn}.npz")
    T, phi = z["T"], z["phi"]
    m = Model(mn, sp["cat"], a.seed).fit(X[sp["tr"]], y[sp["tr"]])
    bg, Xi = X[sp["bg"]], X[sp["inst"]][:a.n_inst]
    pe = shap.explainers.Permutation(m.predict, bg)
    row = dict(dataset=a.dataset, model=mn)
    for P in a.perms:
        e_lib, e_own, d_lib, d_own = [], [], [], []
        for i in range(a.n_inst):
            L, O = [], []
            for r in range(a.R):
                np.random.seed(1000 * i + r)
                L.append(pe(Xi[i:i + 1], max_evals=P * (2 * d + 1), silent=True).values[0])
                des = permutation_design(d, 0, np.random.default_rng([98, P, i, r]), n_pairs=P)
                O.append(des.estimate(T[i][mask_to_index(des.masks)], T[i, 0], T[i, -1]))
            L, O = np.array(L), np.array(O)
            nrm = np.linalg.norm(phi[i])
            e_lib.append(np.mean(np.linalg.norm(L - phi[i], axis=1)) / nrm)
            e_own.append(np.mean(np.linalg.norm(O - phi[i], axis=1)) / nrm)
            d_lib.append(L.std(0).mean() / nrm)
            d_own.append(O.std(0).mean() / nrm)
        row[f"P{P}"] = dict(rel_err_lib=float(np.mean(e_lib)), rel_err_own=float(np.mean(e_own)),
                            run_sd_lib=float(np.mean(d_lib)), run_sd_own=float(np.mean(d_own)),
                            paired_diff_err=float(np.mean(np.array(e_lib) - np.array(e_own))),
                            paired_diff_se=float(np.std(np.array(e_lib) - np.array(e_own), ddof=1) / np.sqrt(a.n_inst)))
    print(json.dumps(row), flush=True)
    res.append(row)
json.dump(res, open(f"{a.out}/validate_perm_{a.dataset}_s{a.seed}.json", "w"), indent=1)
