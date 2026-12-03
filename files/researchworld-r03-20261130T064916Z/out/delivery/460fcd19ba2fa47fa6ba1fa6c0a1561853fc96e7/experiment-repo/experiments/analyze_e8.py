"""E8 / H1 (prediction curve) / H4 (stopping rules).  usage: python3 experiments/analyze_e8.py <block A|E> <out_dir>
 H1 curve part: model-based predicted RMSE (plug-in posterior variance) vs measured RMSE on held-out models over k in {1,2,3,5,8,12,20}: median relative gap (pass <= 20%).
 Stopping: per split and tolerance tau, model-based k = min{k: pred_k <= tau}; conformal k = min{k: ceil(0.9(n+1))-th smallest cross-fitted history RMSE_k <= tau}.
 Scored on the split's held-out models: share with realised RMSE <= tau at the chosen k; chosen k against k* = the smallest k at which the mean held-out MSE reaches tau^2 (pooled over splits)."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, pandas as pd
from common import *

blk, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True); pd.set_option("display.width", 220)
D = pd.read_parquet(f"/hutian/results/e8_{blk}.parquet"); print("splits", D.split.nunique())
KS = [1, 2, 3, 5, 8, 12, 20]
pred = D[D.kind == "pred"].groupby(["selector", "k", "split"]).rmse.mean().reset_index()
test = D[D.kind == "test"]
# measured RMSE = sqrt(mean over models and splits of the per-model MSE); predicted = sqrt(mean over splits of the predicted MSE)
meas = test.assign(mse=test.rmse ** 2).groupby(["selector", "k"]).mse.mean().apply(np.sqrt).rename("measured")
pr = pred.assign(mse=pred.rmse ** 2).groupby(["selector", "k"]).mse.mean().apply(np.sqrt).rename("predicted")
C = pd.concat([meas, pr], axis=1).reset_index(); C["rel_gap"] = (C.predicted - C.measured) / C.measured
# bootstrap CI of the measured curve over held-out models (mean per model over splits), for the sanity-floor and gap tests
pm = test.assign(mse=test.rmse ** 2).groupby(["selector", "k", "model"], as_index=False).mse.mean(); bt = Boot(pm.model.unique(), B=2000)
lo, hi = [], []
for _, r in C.iterrows():
    s = bt.stat(bt.vec(pm[(pm.selector == r.selector) & (pm.k == r.k)], "mse")); lo.append(np.sqrt(max(s["lo"], 0))); hi.append(np.sqrt(s["hi"]))
C["measured_lo"], C["measured_hi"] = lo, hi
C.to_csv(f"{out}/e8_{blk}_curve.csv", index=False)
print("H1 curve (plug-in prediction vs measured):"); print(C[C.k.isin(KS)].round(3).to_string(index=False))
for sel, g in C[C.k.isin(KS)].groupby("selector"):
    print(f"{sel}: median |rel gap| over k={KS}: {g.rel_gap.abs().median():.3f}  (pass <= 0.20: {g.rel_gap.abs().median() <= 0.2});  signed median {g.rel_gap.median():+.3f}")

# ---- stopping rules
taus = [0.50, 0.55, 0.60, 0.65, 0.70]
ks = sorted(D.k.unique())
rows = []
for sel in ["aopt_comp", "random"]:
    ts = test[test.selector == sel]
    kstar = {}
    mm = ts.assign(mse=ts.rmse ** 2).groupby("k").mse.mean().apply(np.sqrt)
    for tau in taus:
        ok = [k for k in ks if mm[k] <= tau]; kstar[tau] = min(ok) if ok else np.nan
    for sp in sorted(D.split.unique()):
        d = D[(D.split == sp) & (D.selector == sel)]
        p = d[d.kind == "pred"].set_index("k").rmse
        cal = d[d.kind == "cal"]
        q90 = {}
        for k in ks:
            c = np.sort(cal[cal.k == k].rmse.values); n = len(c); q90[k] = c[min(int(np.ceil(0.9 * (n + 1))) - 1, n - 1)]
        te = d[d.kind == "test"]
        for tau in taus:
            for rule, vals in [("model", p), ("conformal", pd.Series(q90))]:
                kk = [k for k in ks if vals[k] <= tau]; kc = min(kk) if kk else np.nan
                if np.isnan(kc): rows.append(dict(selector=sel, split=sp, tau=tau, rule=rule, k=np.nan, share_ok=np.nan, mean_rmse=np.nan, kstar=kstar[tau])); continue
                r = te[te.k == kc].rmse.values
                rows.append(dict(selector=sel, split=sp, tau=tau, rule=rule, k=kc, share_ok=(r <= tau).mean(), mean_rmse=np.sqrt((r ** 2).mean()), kstar=kstar[tau]))
R = pd.DataFrame(rows); R.to_csv(f"{out}/e8_{blk}_stopping_by_split.csv", index=False)
S = R.groupby(["selector", "tau", "rule"]).agg(reached=("k", lambda x: x.notna().mean()), k_median=("k", "median"), k_q10=("k", lambda x: x.quantile(.1)), k_q90=("k", lambda x: x.quantile(.9)),
                                              share_ok=("share_ok", "mean"), mean_rmse=("mean_rmse", "mean"), kstar=("kstar", "first")).reset_index()
S.to_csv(f"{out}/e8_{blk}_stopping.csv", index=False)
print("\nSTOPPING RULES (aopt_comp order):"); print(S[S.selector == "aopt_comp"].round(3).to_string(index=False))
print("\nSTOPPING RULES (random sets):"); print(S[S.selector == "random"].round(3).to_string(index=False))
