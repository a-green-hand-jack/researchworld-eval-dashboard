"""Which predictor class / hyper-parameters does `auto` pick for the plug-in on n uniform items?
Re-computes, for the first D draws of each cell of the main variant (same cell seeds, same uniform samples Sn = perm[:n] as in
core.run_cell), the source cross-fit of both classes (it depends on the source models and Sn only, not on the test models).
  python -I code/scripts/19_auto_picks.py BENCH PROTO OUTCSV [D] [ns]
Columns: benchmark, protocol, split, n, draw, cls (ridge|lowrank, the class `auto` picks), mse_ridge, mse_lowrank (best cross-fit MSE of
each class), ridge_alpha, lr_k (singular directions; 0 = the 2-parameter recalibration), lr_lambda."""
import sys, os, csv, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
from bpred import data, splits, predict as P

bench, proto, outcsv = sys.argv[1:4]
D = int(sys.argv[4]) if len(sys.argv) > 4 else 20
ns = [int(x) for x in sys.argv[5].split(",")] if len(sys.argv) > 5 else [25, 50, 100, 200]
X, names = data.load(bench); M, N = X.shape; acc = X.mean(1)
if proto == "extrap":
    plans = [(0, *splits.extrap_topk(acc))]
elif proto == "interp_family":
    g = data.groups(names)
    if g is None: sys.exit(0)
    plans = [(r, *splits.interp_family(g, np.random.default_rng(7000 + r))) for r in range(4)]
elif proto == "bp_interp":
    plans = [(r, *splits.bp_interp(M, np.random.default_rng(8000 + r))) for r in range(4)]
else:
    raise SystemExit("unknown proto")
rows = []
for (r, src, tst) in plans:
    A = X[src]
    for n in ns:
        seed = 10000 * (r + 1) + n
        auto = P.AutoPred(A, P.make_folds(len(src), 10, np.random.default_rng([seed, 999])))
        Dd = min(D, 200 if proto == "extrap" else 50)
        for d in range(Dd):
            perm = np.random.default_rng([seed, d]).permutation(N)
            Sn = np.sort(perm[:n])
            cvs = [p.cv(Sn) for p in auto.parts]
            mse = [c["mse"].min() for c in cvs]; cls = int(np.argmin(mse))
            hr, hl = int(np.argmin(cvs[0]["mse"])), int(np.argmin(cvs[1]["mse"]))
            k, lam = auto.parts[1].grid[hl]
            rows.append(dict(benchmark=bench, protocol=proto, split=r, n=n, draw=d, cls=["ridge", "lowrank"][cls], mse_ridge=mse[0],
                             mse_lowrank=mse[1], ridge_alpha=float(P.ALPHAS[hr]), lr_k=k, lr_lambda=lam))
        print(bench, proto, r, n, flush=True)
with open(outcsv, "a", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    if f.tell() == 0: w.writeheader()
    w.writerows(rows)
