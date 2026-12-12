"""Boundary-proximity summary of the real datasets, same definition as `cells.csv` for the synthetic cells
(boundary-proximity table): median over points of log10(min_i yhat_i) (yhat = the point prediction, the analogue of the
conditional mean in the synthetic cells), mass of the target with min_i y_i < 1e-2, and the same for yhat.  The target itself has
exact zeros (CIFAR-10H counts, 20NG topic proportions are not zero but can be tiny), so log10 of min y is floored at 1e-6 and the
fraction of exact zeros is reported next to it.
  python code/scripts/proximity_real.py   -> results/tidy/real_proximity.csv"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
import warnings; warnings.filterwarnings("ignore")
from comp.real import Context, featfn_real

DATA = os.environ.get("COMP_DATA", "/hutian/data")
OUT = os.path.join(HERE, "..", "..", "results", "tidy", "real_proximity.csv")
FLOOR = 1e-6


def summ(name, Y, YH, note, n_splits):
    ymin, hmin = Y.min(1), YH.min(1)
    return dict(dataset=name, n_points=len(Y), K=Y.shape[1], n_splits=n_splits,
                bp_log10_min_yhat=float(np.median(np.log10(np.clip(hmin, 1e-300, None)))),
                bp_mass_yhat_min_lt_1e2=float((hmin < 1e-2).mean()),
                bp_log10_min_y_floor1e6=float(np.median(np.log10(np.clip(ymin, FLOOR, None)))),
                bp_frac_y_min_eq0=float((ymin == 0).mean()),
                bp_mass_min_lt_1e2=float((ymin < 1e-2).mean()),
                bp_frac_y_vertex=float((Y.max(1) > 1 - 1e-12).mean()),
                yhat_source=note)


rows = []
Yh = np.load(f"{DATA}/c10h/cifar10h-probs.npy")
Yh = Yh / Yh.sum(1, keepdims=True)
for m in ["resnet20", "resnet32", "resnet44", "resnet56"]:
    P = np.load(f"{DATA}/c10_probs_{m}.npy")
    rows.append(summ(f"cifar10h_{m}", Yh, P, "pretrained softmax on the test images (no split dependence)", 1))
for K in (5, 10):
    X, Y = np.load(f"{DATA}/topics/X_K{K}.npy"), np.load(f"{DATA}/topics/Y_K{K}.npy")
    ys, yh = [], []
    seeds = [4000 + r for r in range(4)]
    for seed in seeds:                       # same split rule as run_real_rep(n_train=1500, n_cal=1000)
        rng = np.random.default_rng(seed)
        perm = rng.permutation(len(X))
        itr, ite = perm[:1500], perm[2500:]
        ctx = Context(K, eps=1e-3, seed=seed, featfn=featfn_real, vol_ext=True).fit(X[itr], Y[itr], frac_aux=0.4)
        ys.append(Y[ite]); yh.append(ctx.predict(X[ite]))
    rows.append(summ(f"topics_K{K}", np.vstack(ys), np.vstack(yh), "MLP on tf-idf SVD, test parts of 4 splits (seeds 4000-4003)", 4))
pd.DataFrame(rows).to_csv(OUT, index=False)
print(pd.DataFrame(rows).T.to_string())
