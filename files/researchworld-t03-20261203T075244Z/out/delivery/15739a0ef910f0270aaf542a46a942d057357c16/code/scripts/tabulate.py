"""Stage 1: train models and tabulate the exact interventional value function v(x_i, S) for all 2^d coalitions
(d <= 12) for the explained instances.  Output: cache/{dataset}_s{seed}_{model}.npz"""
import argparse, os, sys, time, json
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from shapreli.common import split, tabulate
from shapreli.exact import shapley_from_table
from shapreli.models import Model, MODEL_NAMES

ap = argparse.ArgumentParser()
ap.add_argument("--dataset", required=True)
ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
ap.add_argument("--models", nargs="+", default=MODEL_NAMES)
ap.add_argument("--out", default="cache")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
for seed in a.seeds:
    sp = split(a.dataset, seed)
    X, y = sp["X"], sp["y"]
    for mn in a.models:
        f = f"{a.out}/{a.dataset}_s{seed}_{mn}.npz"
        if os.path.exists(f):
            continue
        t0 = time.time()
        m = Model(mn, sp["cat"], seed).fit(X[sp["tr"]], y[sp["tr"]])
        ev = m.evaluate(X[sp["te"]], y[sp["te"]])
        t1 = time.time()
        T = tabulate(m.predict, X[sp["inst"]], X[sp["bg"]])
        d = X.shape[1]
        phi = shapley_from_table(T, d)
        np.savez_compressed(f, T=T.astype(np.float64), phi=phi, inst=sp["inst"], bg=sp["bg"], auc=ev["auc"], acc=ev["acc"])
        print(json.dumps(dict(dataset=a.dataset, seed=seed, model=mn, **ev, train_s=round(t1 - t0, 1), tab_s=round(time.time() - t1, 1),
                              eff_err=float(np.abs(phi.sum(1) - (T[:, -1] - T[:, 0])).max()))), flush=True)
