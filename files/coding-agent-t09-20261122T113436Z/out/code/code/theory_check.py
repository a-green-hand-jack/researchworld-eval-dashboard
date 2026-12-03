"""Compare closed-form predictions with simulation.
(1) leverage: ell = n c'(X'X)^{-1}c for the `frac` regression, predicted from graph+design only:
      ell_pred = (1/(p q)) * (1 + (1-abar)^2 / (kbar - abar^2)),
    abar = mean_i share of i's (observed) neighbours in i's own randomisation cluster, kbar = mean_i sum_k share_ik^2.
    Bernoulli: abar=0, kbar=mean(1/d_i)  ->  ell = (1 + d_H)/(p q).
(2) projection bias of `frac` under Bernoulli(p), response s(g): beta_g = Cov(g, s(g))/Var(g) with g_i ~ Bin(d_i,p)/d_i independent;
      bias_pred = gamma (beta_g - 1)   (direct effect is recovered exactly because z is independent of g).
usage: python theory_check.py out_csv [summary_csv]"""
import sys, os, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, scipy.sparse as sp
from scipy.stats import binom
from gate import dgp, runner

raw = "/work/results/raw"; out = sys.argv[1]
S = pd.read_csv(sys.argv[2] if len(sys.argv) > 2 else "/work/results/summary.csv")
rows = []
for mp in sorted(glob.glob(f"{raw}/*.meta.json")):
    m = json.load(open(mp)); name = m["name"]
    if m["spec"].get("edge_q", 0) > 0: continue   # graph-error cells: true != observed graph, formulas not applicable
    w = dgp.World(m["spec"]); n = w.n; d = np.asarray(w.Aobs.sum(1)).ravel()
    for di, des in enumerate(m["designs"]):
        cid, K, _, _, cut = runner.design_info(w, des); p = des["p"]; q = 1 - p
        C = sp.csr_matrix((np.ones(n), (np.arange(n), cid)), shape=(n, K))
        Cn = (w.Aobs @ C).tocsr(); Cn = sp.diags(1 / np.maximum(d, 1)) @ Cn
        a = np.asarray(Cn[np.arange(n), cid]).ravel()
        kap = np.asarray(Cn.multiply(Cn).sum(1)).ravel()
        ab, kb = a.mean(), kap.mean()
        ell_pred = (1 / (p * q)) * (1 + (1 - ab) ** 2 / (kb - ab ** 2))
        s = S[(S.world == name) & (S.design == des["kind"]) & (S.p == p) & (S.estimator == "frac")]
        ell_emp = float(s.mean_lev.mean() * n)
        rec = dict(world=name, design=des["kind"], p=p, n=n, abar=ab, kbar=kb, ell_pred=ell_pred, ell_emp=ell_emp,
                   vif_pred=(1 - ab) ** 2 / (kb - ab ** 2), harm_deg=1 / np.mean(1 / np.maximum(d, 1)))
        # projection bias under Bernoulli for nonlinear responses
        if des["kind"] == "bernoulli":
            for form, sfun in [("concave", dgp.s_concave), ("threshold", dgp.s_thresh), ("lin_frac", lambda g: g)]:
                num = 0.0; vg = 0.0; mg = 0.0; ms = 0.0
                for dd, cnt in zip(*np.unique(d[d > 0].astype(int), return_counts=True)):
                    k = np.arange(dd + 1); pm = binom.pmf(k, dd, p); g = k / dd
                    Eg, Es, Egs, Egg = (pm * g).sum(), (pm * sfun(g)).sum(), (pm * g * sfun(g)).sum(), (pm * g * g).sum()
                    num += cnt * Egs; vg += cnt * Egg; mg += cnt * Eg; ms += cnt * Es
                N = (d > 0).sum()
                cov = num / N - (mg / N) * (ms / N); var = vg / N - (mg / N) ** 2
                rec[f"beta_g_{form}"] = cov / var
        rows.append(rec)
pd.DataFrame(rows).to_csv(out, index=False); print("wrote", out, len(rows))
