"""E8s (post hoc; PREREG amendment 2 style): model-based stopping with the shrunk forecast.  usage: python3 experiments/analyze_e8s.py <block A|E> <out_dir>
Per split and tolerance tau, k = min{k in the E8 grid : forecast_k <= tau}, forecast in {plug-in (= E8 model rule, reproduction check), shrunk, shrunk + d1}.
Scored on the split's held-out models: share with realised RMSE <= tau at k, for the E8 FA ('test') and for the shrunk FA ('test_shr'); mean RMSE of each at k;
k* = smallest k at which the pooled mean held-out MSE of that predictor reaches tau^2.  share CIs: percentile bootstrap over splits (10,000 draws)."""
import sys, os
import numpy as np, pandas as pd

blk, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True); pd.set_option("display.width", 220)
D = pd.read_parquet(f"/hutian/results/e8s_{blk}.parquet"); print("splits", D.split.nunique())
taus = [0.50, 0.55, 0.60, 0.65, 0.70]; ks = sorted(D.k.unique()); rng = np.random.default_rng(0)
rules = {"model_plugin": "pred", "model_shr": "pred_shr", "model_shr_d1": "pred_shr_d1"}
rows = []
for sel in ["aopt_comp", "random"]:
    d = D[D.selector == sel]
    kstar = {}
    for pr in ["test", "test_shr"]:
        mm = d[d.kind == pr].assign(m=lambda x: x.rmse ** 2).groupby("k").m.mean().apply(np.sqrt)
        for tau in taus:
            ok = [k for k in ks if mm[k] <= tau]; kstar[pr, tau] = min(ok) if ok else np.nan
    for sp, g in d.groupby("split"):
        fc = {r: g[g.kind == kd].set_index("k").rmse for r, kd in rules.items()}
        te = {pr: g[g.kind == pr] for pr in ["test", "test_shr"]}
        for tau in taus:
            for r, v in fc.items():
                kk = [k for k in ks if v[k] <= tau]; kc = min(kk) if kk else np.nan
                row = dict(selector=sel, split=sp, tau=tau, rule=r, k=kc, kstar_fa=kstar["test", tau], kstar_shr=kstar["test_shr", tau])
                for pr, nm in [("test", "fa"), ("test_shr", "shr")]:
                    e = te[pr][te[pr].k == kc].rmse.values if not np.isnan(kc) else np.array([])
                    row["share_ok_" + nm] = (e <= tau).mean() if len(e) else np.nan; row["rmse_" + nm] = np.sqrt((e ** 2).mean()) if len(e) else np.nan
                rows.append(row)
R = pd.DataFrame(rows); R.to_csv(f"{out}/e8s_{blk}_stopping_by_split.csv", index=False)
rows = []
for (sel, tau, rule), g in R.groupby(["selector", "tau", "rule"]):
    r = dict(selector=sel, tau=tau, rule=rule, n_splits=len(g), reached=g.k.notna().mean(), k_median=g.k.median(), k_q10=g.k.quantile(.1), k_q90=g.k.quantile(.9),
             kstar_fa=g.kstar_fa.iloc[0], kstar_shr=g.kstar_shr.iloc[0])
    for nm in ["fa", "shr"]:
        v = g["share_ok_" + nm].values; ok = ~np.isnan(v); r["share_ok_" + nm] = v[ok].mean() if ok.any() else np.nan
        if ok.sum() > 1:
            vv = v[ok]; mu = vv[rng.integers(0, len(vv), size=(10000, len(vv)))].mean(1); r["share_ok_%s_lo" % nm], r["share_ok_%s_hi" % nm] = np.percentile(mu, [2.5, 97.5])
        r["rmse_" + nm] = g["rmse_" + nm].mean()
    rows.append(r)
S = pd.DataFrame(rows); S.to_csv(f"{out}/e8s_{blk}_stopping.csv", index=False)
print(S.round(3).to_string(index=False))
