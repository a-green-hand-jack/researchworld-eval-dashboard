"""Why `pair_fix` is not better than the random mean: the disagreement d between a target and its fixed source column m0.
usage: 27_pair_fix_disagreement.py <pair-run cell csv> <out csv> <out per-benchmark csv>
For every split of every benchmark (m0 by `Src.set_regime`, same function as the run) and every target model t, from the FULL data:
  p = target accuracy, pq = p(1-p) (per-item variance of the random mean up to N/(N-1)),
  d = share of items on which t and m0 disagree (mean |y_t - y_m0|),
  v = Var_items(y_t - y_m0) = d - (p - q0)^2 with q0 = accuracy of m0 (per-item variance of the pair_fix residual term).
Under srs both estimators have variance (per-item variance)/n x (1-n/N), so sqrt(mean v / mean pq) is the predicted RMSE ratio srs|pair_fix / srs|mean;
`obs_ratio_srs_n50/n200` are the realised ratios of the run (`rmse_ratio`, ALL targets of the cell). Rows: regime x scope (pooled targets of all benchmarks, or one benchmark)."""
import sys, os, types, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from src import data, splits
from src.estimators import Src
cells, out, out_b = sys.argv[1:4]
c = pd.read_csv(cells); c = c[(c.param == "ALL") & (c.sel == "srs") & (c.est == "pair_fix")]
rows = []
for bench in data.ALL if hasattr(data, "ALL") else sorted(c.bench.unique()):
    Y, names = data.load(bench)
    sps, fams = splits.make_splits(bench, Y, names)
    for sp in sps:
        S = Y[sp["src"]].astype(np.float64)
        dummy = types.SimpleNamespace(S=S, acc=S.mean(1), M=S.shape[0])
        Src.set_regime(dummy, sp["regime"])
        f = S[dummy.m0]; q0 = f.mean()
        T = Y[sp["tgt"]].astype(np.float64)
        p = T.mean(1)
        d = np.abs(T - f[None]).mean(1)
        for i in range(len(p)):
            rows.append(dict(bench=bench, regime=sp["regime"], split=sp["split_id"], p=p[i], pq=p[i] * (1 - p[i]), d=d[i], v=d[i] - (p[i] - q0) ** 2, q0=q0))
t = pd.DataFrame(rows)
t["d_lt_pq"] = t.d < t.pq; t["v_lt_pq"] = t.v < t.pq


def summ(g):
    return pd.Series(dict(n_targets=len(g), median_d=g.d.median(), median_pq=g.pq.median(), share_d_lt_pq=g.d_lt_pq.mean(),
                          median_v=g.v.median(), share_v_lt_pq=g.v_lt_pq.mean(), mean_v=g.v.mean(), mean_pq=g.pq.mean(),
                          pred_ratio_srs=np.sqrt(g.v.mean() / g.pq.mean())))


pool = t.groupby("regime").apply(summ, include_groups=False).reset_index(); pool.insert(0, "bench", "ALL")
per = t.groupby(["bench", "regime"]).apply(summ, include_groups=False).reset_index()
for n in (50, 200):
    o = c[c.n == n].groupby(["bench", "regime"]).apply(lambda g: np.sqrt((g.rmse ** 2 * g.n_targets).sum() / (g.rmse_base ** 2 * g.n_targets).sum()), include_groups=False)
    per = per.merge(o.rename(f"obs_ratio_srs_n{n}").reset_index(), on=["bench", "regime"], how="left")
    pool[f"obs_ratio_srs_n{n}"] = pool.regime.map(per.groupby("regime")[f"obs_ratio_srs_n{n}"].median())
pool = pool.rename(columns={})
# benchmark-level medians of the per-benchmark medians (one value per regime), next to the pooled-target ones
bm = per.groupby("regime")[["median_d", "median_pq", "share_d_lt_pq", "share_v_lt_pq", "pred_ratio_srs"]].median().add_prefix("benchmedian_").reset_index()
pool = pool.merge(bm, on="regime")
pool.to_csv(out, index=False); per.to_csv(out_b, index=False)
pd.set_option("display.width", 250)
print(pool.round(4).to_string()); print(per.round(3).to_string())
