"""E4: observable design quantities per pair/adjacent claim and what they say about rho = z sqrt(n)/k* (= 1/ratio).
Quantities are computed from the vote counts and the fitted Hessian, not from the influence ranking of the solver.
Writes results/tables/f6_predictors.csv and results/tables/e4_models.csv (leave-one-dataset-out regression)."""
import os, sys
import numpy as np, pandas as pd
from scipy.stats import spearmanr
sys.path.insert(0, os.path.dirname(__file__))
from common import *
from fliplib import bt, registry

e2 = pd.read_csv("results/tables/e2_claims.csv", keep_default_na=False, na_values=[""])
e2 = e2[(e2.claim_type.isin(["pair", "adj"])) & e2.supported & (e2.adv == "remove") & (e2.z > 0) & (e2.k_star > 0)]
assert len(e2), "no supported pair/adjacent claims"
rows = []
for ds, g in e2.groupby("dataset"):
    v = registry.get(ds)
    d, C, M = v.design()
    s, N = bt.sN(C)
    lam = float(g.lam.iloc[0])
    beta = bt.fit(d, s, N, lam)
    p = bt.sigmoid(d.eta(beta))
    assert int(tot_check := C.sum()) == int(g.n.iloc[0]), (ds, tot_check, g.n.iloc[0])
    H = d.hessian(N * p * (1 - p), lam)
    K = d.K
    ev = np.linalg.eigvalsh(H[:K, :K])
    Hinv = np.linalg.inv(H)
    key = lambda a, b: np.minimum(a, b) * K + np.maximum(a, b)
    gk = key(d.ga, d.gb)
    nA = np.bincount(d.ga, N, K) + np.bincount(d.gb, N, K)
    tot = C.sum()
    tie_g = C[:, 2].sum() / tot
    pair_tot = {}
    for kk, nn in zip(gk, N):
        pair_tot[kk] = pair_tot.get(kk, 0) + nn
    cov10 = float(np.mean([x >= 10 for x in pair_tot.values()]) * len(pair_tot) / (K * (K - 1) / 2))
    cluster_size = len(v) / M.shape[0]
    for _, r in g.iterrows():
        a, b = int(r.A), int(r.B)
        sel = gk == key(a, b)
        nab = N[sel].sum()
        tieab = C[sel, 2].sum() / nab if nab > 0 else np.nan
        grad = np.zeros(d.P); grad[a] = 1; grad[b] = -1  # margin theta_A - theta_B
        var_iid = float(grad @ Hinv @ grad)
        rows.append(dict(dataset=ds, family=r.family, design=r.design, claim_id=r.claim_id, claim_type=r.claim_type, n=int(tot), K=K,
                         rho=r.z * np.sqrt(r.n) / r.k_star, k_star=r.k_star, z=r.z, eps_star=r.eps_star,
                         n_AB=nab, share_AB=nab / tot, n_A=nA[a], n_B=nA[b], tie_AB=tieab, tie_share=tie_g, pair_coverage_ge10=cov10,
                         votes_per_cluster=cluster_size, hess_lambda_min=ev.min(), hess_cond=ev.max() / ev.min(), var_iid_margin=var_iid))
f6 = pd.DataFrame(rows)
f6.to_csv("results/tables/f6_predictors.csv", index=False)
print("f6", f6.shape)
# rank correlations (all supported pair/adj claims) and leave-one-dataset-out regression of log rho
pred = ["share_AB", "tie_AB", "tie_share", "pair_coverage_ge10", "votes_per_cluster", "hess_cond", "var_iid_margin", "n_AB"]
sc = []
for c in pred:
    x = f6[[c, "rho"]].dropna()
    if x[c].nunique() > 1:
        sc.append(dict(predictor=c, spearman=spearmanr(x[c], x.rho)[0], n=len(x)))
out = pd.DataFrame(sc)
# leave-one-dataset-out R^2 of log(rho) on log-predictors (family-level holdout, fitted on the other families)
X = pd.DataFrame({"log_share_AB": np.log(f6.share_AB.clip(lower=1e-9)), "tie_AB": f6.tie_AB.fillna(f6.tie_share), "tie_share": f6.tie_share,
                  "log_cond": np.log(f6.hess_cond), "log_var": np.log(f6.var_iid_margin), "log_n": np.log(f6.n), "log_vpc": np.log(f6.votes_per_cluster)})
y = np.log(f6.rho.clip(lower=1e-9))
res = []
for fam in f6.family.unique():
    te = (f6.family == fam).values
    if te.all() or (~te).sum() < 20:
        continue
    Xtr = np.c_[np.ones((~te).sum()), X[~te].values]; Xte = np.c_[np.ones(te.sum()), X[te].values]
    w = np.linalg.lstsq(Xtr, y[~te].values, rcond=None)[0]
    pr = Xte @ w
    ss = ((y[te] - y[te].mean()) ** 2).sum()
    res.append(dict(heldout_family=fam, n=int(te.sum()), r2_heldout=1 - ((y[te] - pr) ** 2).sum() / ss, r2_train_mean_only=1 - ((y[te] - y[~te].mean()) ** 2).sum() / ss,
                    rmse_log_rho=float(np.sqrt(((y[te] - pr) ** 2).mean())), sd_log_rho=float(y[te].std())))
pd.concat([out.assign(kind="spearman"), pd.DataFrame(res).assign(kind="leave_one_family_out")], ignore_index=True).to_csv("results/tables/e4_models.csv", index=False)
print(out.round(3).to_string()); print(pd.DataFrame(res).round(3).to_string())
