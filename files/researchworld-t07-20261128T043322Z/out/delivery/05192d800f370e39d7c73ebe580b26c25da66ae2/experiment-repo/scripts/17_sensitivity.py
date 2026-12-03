"""Secondary sensitivity: ratio to the random mean under an alternative setting vs the pre-specified setting, same benchmarks, regimes, n, selections.
usage: 17_sensitivity.py <main cell_summary.csv> <out cells csv> <out summary csv> <tag=cell_summary.csv> [<tag=cell_summary.csv> ...]
tags: d1, d4 (item-model rank 1 or 4 instead of 2), inneriid (inner tuning folds random instead of matched to the regime).
The alternative cell summaries come from `10_aggregate.py <raw sens dir> <csv> 200` on the raw files of `job_sens.sh`; only point estimates are used.
summary: per (tag, regime, sel, est): geometric mean over benchmarks and n in {50,200} of ratio_alt / ratio_prespec (1 = no change), and the number of cells."""
import sys, numpy as np, pandas as pd
main = pd.read_csv(sys.argv[1])
main = main[(main.param == "ALL") & main.n.isin([50, 200]) & main.sel.isin(["srs", "neyman"])]
rows = []
for a in sys.argv[4:]:
    tag, path = a.split("=", 1)
    s = pd.read_csv(path)
    s = s[s.param == "ALL"]
    m = main.merge(s, on=["bench", "regime", "param", "n", "sel", "est"], suffixes=("", "_alt"))
    m = m.assign(tag=tag, ratio_prespec=m.rmse_ratio, ratio_alt=m.rmse_ratio_alt)
    rows.append(m[["tag", "bench", "regime", "n", "sel", "est", "ratio_prespec", "ratio_alt", "is_oracle"]])
c = pd.concat(rows, ignore_index=True)
c["log_change"] = np.log(c.ratio_alt / c.ratio_prespec)
c.to_csv(sys.argv[2], index=False)
g = c.groupby(["tag", "regime", "sel", "est"])
sm = g.agg(geo_mean_change=("log_change", lambda v: float(np.exp(v.mean()))), n_cells=("log_change", "size"),
           n_bench=("bench", "nunique"), is_oracle=("is_oracle", "max")).reset_index()
sm.to_csv(sys.argv[3], index=False)
print(len(c), "cells;", len(sm), "summary rows")
