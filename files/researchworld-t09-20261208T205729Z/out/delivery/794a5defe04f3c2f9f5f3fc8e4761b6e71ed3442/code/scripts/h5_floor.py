"""H5 Tier-2 floor: how many held-out settings X and replications per setting Y are needed for the held-out gain of the
extrapolation diagnostics (feature set D vs B, held-out R2 of log RMSE) to be resolved. Subsamples the delivered Tier-2 run
(held-out ws family: 110 settings x 50 reps; real graphs 119 settings), refits nothing on the test subsample (train = dcsbm+ba, full)."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, "code/scripts"); sys.path.insert(0, "code")
import analyze as A
rng = np.random.default_rng(1)
d = A.h5_prep(); d["sq"] = d.err ** 2
def agg_of(x):
    g = x.groupby("cell")
    a = g.agg(split=("split", "first"), n=("n", "mean"), dbar=("dbar", "mean"), p=("p", "first"), se_hc=("se_hc", "mean"), lev=("lev", "mean"), cond=("cond", "median"),
              gap_dist=("gap_dist", "mean"), gap_share=("gap_share", "mean"), abs_ev_t=("abs_ev_t", "mean"), abs_curv_t=("abs_curv_t", "mean"), abs_dq_z=("abs_dq_z", "mean"), msq=("sq", "mean"), bias=("err", "mean"))
    a["rmse"] = np.sqrt(a.msq); a["log_rmse"] = np.log(a.rmse); a["log_n"] = np.log(a.n); a["log_d"] = np.log(a.dbar); a["log_se_hc"] = np.log(a.se_hc)
    a["log_lev"] = np.log(a.lev); a["log_cond"] = np.log10(a.cond.clip(upper=1e12)); return a
train = agg_of(d[d.split == "train"])
out = []
for test_name in ["heldout_ws", "real"]:
    full = d[d.split == test_name]; cells = full.cell.unique()
    for Y in (5, 10, 25, 50):
        # Y replications per setting (random subset of the setting's 50 replications)
        sub = full[full.groupby("cell").cumcount().values == full.groupby("cell")["err"].transform(lambda s: 0).values] if False else full.assign(_u=rng.random(len(full))).sort_values("_u").groupby("cell").head(Y)
        te_all = agg_of(sub)
        for X in (10, 20, 40, 80, len(cells)):
            for rep in range(100 if X < len(cells) else 1):
                ix = rng.choice(len(cells), X, replace=False) if X < len(cells) else np.arange(len(cells))
                te = te_all.loc[cells[ix]]
                pB = A.fit_pred(train, te, A.FEATS["B_+sandwich"], "log_rmse"); pD = A.fit_pred(train, te, A.FEATS["D_+extrap-check"], "log_rmse")
                dif = []
                for _ in range(200):
                    j = rng.integers(0, X, X); y = te.log_rmse.values[j]; den = ((y - y.mean()) ** 2).sum()
                    dif.append(((y - pB[j]) ** 2).sum() / den - ((y - pD[j]) ** 2).sum() / den)
                out.append(dict(test=test_name, Y=Y, X=X, dR2=np.mean(dif), lo=np.percentile(dif, 2.5), hi=np.percentile(dif, 97.5)))
o = pd.DataFrame(out); o["resolved"] = o.lo > 0
t = o.groupby(["test", "Y", "X"]).agg(dR2=("dR2", "mean"), ci_halfwidth=("hi", lambda h: np.nan), resolved_frac=("resolved", "mean")).reset_index()
w = o.assign(hw=(o.hi - o.lo) / 2).groupby(["test", "Y", "X"]).hw.mean().values; t["ci_halfwidth"] = w
t.to_csv("results/summary/h5_floor.csv", index=False); print(t.round(3).to_string())
