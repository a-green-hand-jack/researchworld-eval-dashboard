"""E0: validate (a) tabulated exact Shapley vs shap.TreeExplainer(interventional) on tree models,
(b) our kernel estimator vs shap.KernelExplainer (library, l1_reg=False) on real models at equal budget:
compare error-to-exact distributions, run-to-run agreement."""
import argparse, os, sys, json, time
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import shap
from shapreli.common import split
from shapreli.estimators import make_design
from shapreli.exact import mask_to_index, shapley_from_table
from shapreli.models import Model

ap = argparse.ArgumentParser()
ap.add_argument("--dataset", default="pima")
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--cache", default="/hutian/work/cache")
ap.add_argument("--n_inst", type=int, default=20)
ap.add_argument("--R", type=int, default=20)
ap.add_argument("--budgets", type=int, nargs="+", default=[50, 100, 200])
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
    bg = X[sp["bg"]]
    Xi = X[sp["inst"]][:a.n_inst]
    row = dict(dataset=a.dataset, model=mn)
    if mn in ("rf", "xgb"):
        te = shap.TreeExplainer(m.clf, data=bg, feature_perturbation="interventional", model_output="probability")
        sv = te.shap_values(Xi)
        sv = sv[..., 1] if (isinstance(sv, np.ndarray) and sv.ndim == 3) else (sv[1] if isinstance(sv, list) else sv)
        row["treeshap_maxabs_diff_vs_enumeration"] = float(np.abs(sv - phi[:a.n_inst]).max())
    ke = shap.KernelExplainer(m.predict, bg)
    for B in a.budgets:
        e_lib, e_own, d_lib, d_own = [], [], [], []
        for i in range(a.n_inst):
            L, O = [], []
            for r in range(a.R):
                np.random.seed(1000 * i + r)
                L.append(ke.shap_values(Xi[i:i + 1], nsamples=B, l1_reg=False, silent=True)[0])
                des = make_design("kernel", d, B, np.random.default_rng([99, B, i, r]))
                O.append(des.estimate(T[i][mask_to_index(des.masks)], T[i, 0], T[i, -1]))
            L, O = np.array(L), np.array(O)
            nrm = np.linalg.norm(phi[i])
            e_lib.append(np.mean(np.linalg.norm(L - phi[i], axis=1)) / nrm)
            e_own.append(np.mean(np.linalg.norm(O - phi[i], axis=1)) / nrm)
            d_lib.append(L.std(0).mean() / nrm)
            d_own.append(O.std(0).mean() / nrm)
        row[f"B{B}"] = dict(rel_err_lib=float(np.mean(e_lib)), rel_err_own=float(np.mean(e_own)),
                            run_sd_lib=float(np.mean(d_lib)), run_sd_own=float(np.mean(d_own)),
                            paired_diff_err=float(np.mean(np.array(e_lib) - np.array(e_own))),
                            paired_diff_se=float(np.std(np.array(e_lib) - np.array(e_own), ddof=1) / np.sqrt(a.n_inst)))
    print(json.dumps(row), flush=True)
    res.append(row)
json.dump(res, open(f"{a.out}/validate_{a.dataset}_s{a.seed}.json", "w"), indent=1)
