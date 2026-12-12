"""E3: variation of the exact Shapley attribution when the model is retrained (same split, instances, background).
variants: 'boot' = bootstrap resample of the training set + new seed; 'seed' = new seed only (rf/xgb/mlp).
Output: retrain/{dataset}_{model}_{variant}.npz  phi[N,K,d]"""
import argparse, os, sys, json
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from shapreli.common import split, tabulate
from shapreli.exact import shapley_from_table
from shapreli.models import Model

ap = argparse.ArgumentParser()
ap.add_argument("--dataset", required=True)
ap.add_argument("--model", required=True)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--K", type=int, default=10)
ap.add_argument("--N", type=int, default=50)
ap.add_argument("--out", default="/hutian/work/retrain")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
sp = split(a.dataset, a.seed)
X, y = sp["X"], sp["y"]
d = X.shape[1]
Xi, bg = X[sp["inst"]][:a.N], X[sp["bg"]]
for variant in (["boot"] if a.model == "lr" else ["boot", "seed"]):
    phis, aucs = [], []
    for k in range(a.K):
        rng = np.random.default_rng([a.seed, 4242, k])
        tr = rng.choice(sp["tr"], len(sp["tr"]), replace=True) if variant == "boot" else sp["tr"]
        mod = Model(a.model, sp["cat"], 1000 + k).fit(X[tr], y[tr])
        aucs.append(mod.evaluate(X[sp["te"]], y[sp["te"]])["auc"])
        phis.append(shapley_from_table(tabulate(mod.predict, Xi, bg), d))
    np.savez_compressed(f"{a.out}/{a.dataset}_{a.model}_{variant}.npz", phi=np.stack(phis, 1).astype(np.float32), auc=np.array(aucs))
    print(json.dumps(dict(dataset=a.dataset, model=a.model, variant=variant, auc_mean=float(np.mean(aucs)))), flush=True)
