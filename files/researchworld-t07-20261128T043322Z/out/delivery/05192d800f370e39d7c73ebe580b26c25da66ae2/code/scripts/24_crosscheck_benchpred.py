"""C0 cross-check: do our re-implemented baselines agree with the reference implementations that the data repository supplies?
usage: 24_crosscheck_benchpred.py <bench> <comma list of n> <seeds> <out csv>
Same splits (src.splits.make_splits: iid, frontier, family), same sources/targets as the main grid; the package classes `RandomSampling`, `AIPWPred` and
`AnchorPointsWeightedPred` are used as published (module files loaded without the package __init__, which imports unrelated dependencies).
Error = estimate - full-benchmark accuracy of the target model (our target). Pooled RMSE over targets, splits and seeds; compared with the main-grid
RMSE of the corresponding cells from <results/cell_summary.csv>."""
import sys, os, types, importlib, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
bench, ns, seeds, outcsv = sys.argv[1], [int(x) for x in sys.argv[2].split(",")], int(sys.argv[3]), sys.argv[4]
BP = os.environ.get("BP_DATA", "/hutian/data_raw/bp")
pkg = types.ModuleType("benchpred"); pkg.__path__ = [os.path.join(BP, "benchpred")]; sys.modules["benchpred"] = pkg
Rnd = importlib.import_module("benchpred.random").RandomSampling
AIPW = importlib.import_module("benchpred.aipw").AIPWPred
AW = importlib.import_module("benchpred.anchor_points").AnchorPointsWeightedPred
from src import data, splits
Y, names = data.load(bench)
rows = []
sps, _ = splits.make_splits(bench, Y, names)
cap = max(10, Y.shape[1] // 4)  # same n cap as the main grid
for sp in sps:
    Ys, Yt = Y[sp["src"]].astype(float), Y[sp["tgt"]].astype(float)
    theta = Yt.mean(1)
    for n in [n for n in ns if n <= cap]:
        for name, cls in (("random_mean", Rnd), ("aipw_ridge10", AIPW), ("anchor_weighted", AW)):
            for s in range(seeds):
                m = cls().fit(Ys, n, seed=1000 + s)
                idx = np.array(m.get_coreset())
                est = m.predict(Yt[:, idx])
                rows.append(dict(bench=bench, regime=sp["regime"], split_id=sp["split_id"], n=n, method=name, seed=s, n_targets=len(theta),
                                 mse=float(np.mean((est - theta) ** 2)), bias=float(np.mean(est - theta))))
df = pd.DataFrame(rows)
df.to_csv(outcsv, index=False)
g = df.assign(w=df.n_targets).groupby(["regime", "n", "method"])
out = g.apply(lambda x: pd.Series(dict(rmse_package=np.sqrt((x.mse * x.w).sum() / x.w.sum()), mean_bias=(x.bias * x.w).sum() / x.w.sum(), runs=len(x))), include_groups=False).reset_index()
print(out.round(4).to_string())
