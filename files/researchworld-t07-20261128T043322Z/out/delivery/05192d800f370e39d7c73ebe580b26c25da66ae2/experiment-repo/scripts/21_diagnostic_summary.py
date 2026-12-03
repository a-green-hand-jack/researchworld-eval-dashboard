"""Join the a-priori diagnostic (source data only, `20_diagnostic_vr.py`) to the realised gain of `srs|diff_lr` (difference estimator, low-rank f).
usage: 21_diagnostic_summary.py <diag dir> <cell_summary.csv> <out diagnostic.csv> <out diagnostic_corr.csv> [B]
diagnostic.csv: per (bench, regime, param, n): vr_iid, vr_matched (predicted RMSE ratio to random, mean over the splits of the cell), src_acc_sd,
  realised ratio (+CI) of srs|diff_lr to srs|mean, n_splits. Frontier cells use the split ids top0.05/0.10/0.20 as param, family cells fam:<name>;
  iid cells pool the five random splits (param ALL).
diagnostic_corr.csv: Spearman between the diagnostic and the realised log ratio over cells, per (regime set, n, diagnostic), bootstrap CI resampling
  benchmarks (cells of one benchmark stay together), and the leave-one-benchmark-out range."""
import sys, glob, os, numpy as np, pandas as pd
from scipy.stats import spearmanr
B = int(sys.argv[5]) if len(sys.argv) > 5 else 2000
rng = np.random.default_rng(0)
dg = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(os.path.join(sys.argv[1], "*.csv")))])
dg["param"] = np.where(dg.regime == "iid", "ALL", dg.split_id)
w = dg.pivot_table(index=["bench", "regime", "param", "n"], columns="inner", values="vr_ratio", aggfunc="mean").add_prefix("vr_")
w["src_acc_sd"] = dg.groupby(["bench", "regime", "param", "n"]).src_acc_sd.mean()
w["n_splits"] = dg.groupby(["bench", "regime", "param", "n"]).split_id.nunique()
w = w.reset_index()
cs = pd.read_csv(sys.argv[2])
cs = cs[(cs.sel == "srs") & (cs.est == "diff_lr")][["bench", "regime", "param", "n", "rmse_ratio", "rmse_ratio_lo", "rmse_ratio_hi", "n_targets"]]
cs = cs.rename(columns={"rmse_ratio": "realised_ratio", "rmse_ratio_lo": "realised_lo", "rmse_ratio_hi": "realised_hi"})
d = w.merge(cs, on=["bench", "regime", "param", "n"], how="inner")
d["realised_logratio"] = np.log(d.realised_ratio)
d.to_csv(sys.argv[3], index=False)


def rho(x, y):
    return spearmanr(x, y)[0] if len(x) > 4 and np.ptp(x) > 0 and np.ptp(y) > 0 else np.nan


rows = []
sets = {"all": ["iid", "frontier", "family"], "iid": ["iid"], "frontier": ["frontier"], "family": ["family"]}
for sname, regs in sets.items():
    for n in (50, 200):
        g = d[d.regime.isin(regs) & (d.n == n)]
        benches = g.bench.unique()
        if len(benches) < 3:
            continue
        for col, within in [(c, w_) for c in ("vr_iid", "vr_matched", "src_acc_sd") for w_ in (False, True)]:
            gg = g.dropna(subset=[col, "realised_logratio"]).reset_index(drop=True)
            xv, yv = gg[col].values, gg.realised_logratio.values
            if within:  # remove benchmark means: association among the cells of a benchmark only
                xv = xv - gg.groupby("bench")[col].transform("mean").values
                yv = yv - gg.groupby("bench").realised_logratio.transform("mean").values
            r0 = rho(xv, yv)
            idx = {b: np.where(gg.bench.values == b)[0] for b in benches}
            bs = []
            for _ in range(B):
                pick = rng.choice(benches, len(benches))
                ii = np.concatenate([idx[b] for b in pick])
                bs.append(rho(xv[ii], yv[ii]))
            bs = np.array(bs)
            loo = [rho(np.delete(xv, idx[b]), np.delete(yv, idx[b])) for b in benches]
            rows.append(dict(regimes=sname, n=n, diagnostic=col + ("_within_bench" if within else ""), spearman=r0, ci_lo=np.nanpercentile(bs, 2.5), ci_hi=np.nanpercentile(bs, 97.5),
                             loo_min=np.nanmin(loo), loo_max=np.nanmax(loo), n_cells=len(gg), n_bench=len(benches), B=B))
pd.DataFrame(rows).to_csv(sys.argv[4], index=False)
print(len(d), "cells;", len(rows), "correlations")
