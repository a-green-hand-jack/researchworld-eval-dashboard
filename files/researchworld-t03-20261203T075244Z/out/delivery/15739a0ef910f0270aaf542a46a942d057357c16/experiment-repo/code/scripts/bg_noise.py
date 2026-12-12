"""E2: background-sampling noise vs coalition-sampling noise.
For a fixed model/split/instances and background size b: R independent background draws from the training set;
 (a) bg-only noise: exact Shapley (full enumeration) under each background draw;
 (b) both: estimator run (kernel / permutation, budget m) on each fresh background's table;
 (c) coalition-only: R independent estimator runs on ONE fixed background's table (same as E1 protocol).
Output: bgnoise/{dataset}_{model}_b{b}.npz"""
import argparse, os, sys, json, time
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from shapreli.common import split, tabulate, DATASETS
from shapreli.estimators import make_design
from shapreli.exact import shapley_from_table, mask_to_index
from shapreli.models import Model

ap = argparse.ArgumentParser()
ap.add_argument("--dataset", required=True)
ap.add_argument("--model", required=True)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--N", type=int, default=50)
ap.add_argument("--R", type=int, default=30)
ap.add_argument("--sizes", type=int, nargs="+", default=[10, 30, 100])
ap.add_argument("--budgets", type=int, nargs="+", default=[50, 200])
ap.add_argument("--ests", nargs="+", default=["kernel", "permutation"])
ap.add_argument("--out", default="/hutian/work/bgnoise")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
sp = split(a.dataset, a.seed)
X, y = sp["X"], sp["y"]
d = X.shape[1]
mod = Model(a.model, sp["cat"], a.seed).fit(X[sp["tr"]], y[sp["tr"]])
Xi = X[sp["inst"]][:a.N]
rng = np.random.default_rng([a.seed, 31337])
for b in a.sizes:
    t0 = time.time()
    Ts = []
    for r in range(a.R):
        bg = X[rng.choice(sp["tr"], b, replace=False)]
        Ts.append(tabulate(mod.predict, Xi, bg))
    Ts = np.stack(Ts)  # (R, N, 2^d)
    phi_bg = shapley_from_table(Ts, d)  # (R,N,d)
    out = dict(phi_bg=phi_bg.transpose(1, 0, 2).astype(np.float32))
    for est in a.ests:
        for m in a.budgets:
            if m >= 2 ** d - 2:
                continue
            both = np.zeros((a.N, a.R, d), np.float32)
            coal = np.zeros((a.N, a.R, d), np.float32)
            for i in range(a.N):
                for r in range(a.R):
                    des = make_design(est, d, m, np.random.default_rng([5, m, i, r]))
                    idx = mask_to_index(des.masks)
                    both[i, r] = des.estimate(Ts[r, i][idx], Ts[r, i, 0], Ts[r, i, -1])
                    coal[i, r] = des.estimate(Ts[0, i][idx], Ts[0, i, 0], Ts[0, i, -1])
            out[f"both_{est}_m{m}"] = both
            out[f"coal_{est}_m{m}"] = coal
    out["phi_fixed_bg"] = shapley_from_table(Ts[0], d).astype(np.float32)
    np.savez_compressed(f"{a.out}/{a.dataset}_{a.model}_b{b}.npz", **out)
    print(json.dumps(dict(dataset=a.dataset, model=a.model, b=b, secs=round(time.time() - t0))), flush=True)
