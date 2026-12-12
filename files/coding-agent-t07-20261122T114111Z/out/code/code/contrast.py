"""Paired contrasts between two methods (MAE ratio a/b, geometric mean over benchmarks x splits) with two-level bootstrap.
Writes results/contrasts.csv"""
import numpy as np, pandas as pd
R = "/work/results/"
SP = pd.read_csv(R + "main/split_level.csv", keep_default_na=False)
PAIRS = [("strat-cvreg", "strat-mean"), ("random-cvreg", "strat-mean"), ("strat-cvshrink", "strat-mean"), ("random-irt", "strat-mean"),
         ("random-irt", "random-ridge"), ("random-cvshrink", "random-irt"), ("random-cvshrink", "random-cvreg"),
         ("strat-irt", "random-irt"), ("anchor-irt", "random-irt"), ("info-irt", "random-irt"), ("strat-mean", "random-mean"),
         ("random-cvreg", "random-cvdiff"), ("strat-cvreg", "random-cvreg"), ("anchor-wmean", "random-mean")]
rng = np.random.default_rng(11); B = 2000
rows = []
for (sch, n), g in SP.groupby(["scheme", "n"]):
    for a, b in PAIRS:
        ga = g[g.method == a].set_index(["bench", "split"]).mae; gb = g[g.method == b].set_index(["bench", "split"]).mae
        lr = np.log(ga / gb.reindex(ga.index))
        benches = sorted(lr.index.get_level_values(0).unique())
        arr = [lr[bn].values for bn in benches]
        bs = []
        for _ in range(B):
            ii = rng.integers(0, len(arr), len(arr))
            bs.append(np.mean([arr[i][rng.integers(0, len(arr[i]), len(arr[i]))].mean() for i in ii]))
        rows.append(dict(scheme=sch, n=n, a=a, b=b, ratio=np.exp(lr.mean()), lo=np.exp(np.percentile(bs, 2.5)), hi=np.exp(np.percentile(bs, 97.5))))
pd.DataFrame(rows).to_csv(R + "contrasts.csv", index=False)
print(len(rows), "contrasts")
