"""Summarise the E7 M-sweep: usage python3 -I m_sweep_analyze.py RAW_DIR OUT_CSV
RMSE (score points) per training size, selector, imputer, k and paired differences with a bootstrap over
(draw, family) clusters (500 resamples, 95% percentile)."""
import sys, glob
import numpy as np, pandas as pd

raw, out = sys.argv[1:3]
pc = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f"{raw}/msweep_*.parquet"))])
pc["cl"] = pc.draw.astype(str) + "|" + pc.family
rng = np.random.default_rng(5)
rows = []
for (Mr, imp), g in pc[pc.selector != "none"].groupby(["M_req", "imputer"]):
    base = pc[(pc.M_req == Mr) & (pc.selector == "none")]
    g = pd.concat([g, base.assign(selector="none")]) if imp == "colmean" else g
    m = g.groupby(["selector", "k", "draw", "model", "cl"]).mse_pts.mean().reset_index()
    cls = np.sort(m.cl.unique())
    W = np.vstack([np.ones(len(cls)), rng.multinomial(len(cls), np.ones(len(cls)) / len(cls), size=500)]).astype(float)
    def stat(sel, k):
        x = m[(m.selector == sel) & (m.k == k)].groupby("cl").mse_pts.agg(["sum", "count"]).reindex(cls)
        return np.sqrt((W @ x["sum"].values) / (W @ x["count"].values))
    mtot = pc[pc.M_req == Mr].groupby("draw").M_total.first().mean()
    for k in sorted(m.k.unique()):
        if k == 0:
            continue
        r = {s: stat(s, k) for s in ("random", "wrapper", "ours_cv") if len(m[(m.selector == s) & (m.k == k)])}
        if len(r) < 3:
            continue
        for a_, b_ in (("random", "ours_cv"), ("wrapper", "ours_cv"), ("random", "wrapper")):
            d = r[a_] - r[b_]
            rows.append(dict(M_requested=Mr, M_kept_mean=mtot, n_draws=pc[pc.M_req == Mr].draw.nunique(), n_clusters=len(cls), imputer=imp, k=k,
                             contrast=f"{a_} - {b_} (RMSE pts; >0: second is better)", diff=d[0], lo=np.percentile(d[1:], 2.5), hi=np.percentile(d[1:], 97.5),
                             rmse_first=r[a_][0], rmse_second=r[b_][0]))
pd.DataFrame(rows).to_csv(out, index=False)
print(len(rows), "rows")
