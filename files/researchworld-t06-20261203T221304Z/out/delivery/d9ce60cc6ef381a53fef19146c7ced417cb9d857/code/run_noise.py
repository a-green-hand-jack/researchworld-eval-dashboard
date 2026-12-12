"""Noise yardsticks per (claim, action, k) for the contract table noise.csv.
usage: run_noise.py DATASET OUT.csv CLAIMS [--R 50] [--chunk a/b] [--B 200]
Claims: 'all' / 'allK' / 'adjacent' as run_claims, or 'sample:N' = the 20 adjacent top claims + N random pairs with z_vote >= 1 (fixed seed).
Actions: rand_removal / rand_flip (flip_pooled: k random votes get a random different outcome) at k = f * k_best, f in {0.5, 1, 2} (capped at N/3), k_best from the
claim tables (results/*), R random draws with exact refit: mean and 5/50/95% quantiles of the claim margin (gap, logit units; reversal = margin <= 0), p_reversal;
bootstrap: B vote-bootstrap refits, margin quantiles, p_reversal = share of draws with gap <= 0 (k = NA). order_shuffle: not applicable (BT-MLE is
permutation-invariant); rand_insert is delivered by the platform-insertion budget table (results/insertion)."""
import argparse
import numpy as np, pandas as pd
from lbstab import bt, attacks as A, noise
import run_claims as rc
import analysis_load as L

ap = argparse.ArgumentParser()
ap.add_argument("dataset"); ap.add_argument("out"); ap.add_argument("claims")
ap.add_argument("--R", type=int, default=50); ap.add_argument("--B", type=int, default=200); ap.add_argument("--chunk", default=None)
a_ = ap.parse_args()
V = rc.load(a_.dataset); at = A.Attacker(V); b = at.beta_hat
tab = L.load(); tab = tab[(tab.dataset == a_.dataset) & (tab.unit == "vote")]
if a_.claims.startswith("sample:"):
    n = int(a_.claims[7:]); rng = np.random.default_rng(20261204)
    adj = rc.claim_list(V, b, "adjacent20")
    allp = [c for c in rc.claim_list(V, b, "all")]
    names = V.names
    ok = {(r.i, r.j) for r in tab[(tab.family == "remove") & (tab.z_vote >= 1)].itertuples()}
    pool = [c for c in allp if (names[c[0]], names[c[1]]) in ok and c not in adj]
    claims = adj + [pool[k] for k in rng.choice(len(pool), min(n, len(pool)), replace=False)]
else:
    claims = rc.claim_list(V, b, a_.claims)
if a_.chunk:
    c, n = map(int, a_.chunk.split("/")); claims = claims[c::n]
Bv = bt.bootstrap_betas(V, a_.B, rc.SEED, cluster=False, beta0=b)
rows = []
for ci, (i, j) in enumerate(claims):
    st, a, psi = A.claim_stats(V, b, i, j)
    base = dict(dataset=a_.dataset, i=V.names[i], j=V.names[j], gap=st["gap"], se_vote=st["se_vote"], z_vote=st["z_vote"], N=V.N, R=a_.R)
    g = Bv[:, :V.P] @ a[:V.P]
    rows.append(dict(base, action="bootstrap", k=np.nan, f_kbest=np.nan, margin_mean=g.mean(), margin_sd=g.std(ddof=1), margin_q05=np.quantile(g, .05), margin_q50=np.median(g), margin_q95=np.quantile(g, .95),
                     p_reversal=float(np.mean(g <= 0)), R=a_.B))
    for fam, act in (("remove", "rand_removal"), ("flip_pooled", "rand_flip")):
        t = tab[(tab.i == V.names[i]) & (tab.j == V.names[j]) & (tab.family == fam)]
        if len(t) == 0 or t.k_best.isna().all():
            kb = None
            kl, _ = at.linear(a, fam)
            kg, _ = at.greedy(a, fam, V.N // 3)
            kb = kg
        else:
            kb = int(t.k_best.iloc[0])
        if kb is None: continue
        for f in (0.5, 1, 2):
            k = max(1, min(int(round(f * kb)), V.N // 3))
            gs = noise.random_change(V, b, a, fam, k, a_.R, rc.SEED + 31 * ci + int(10 * f))
            rows.append(dict(base, action=act, k=k, f_kbest=f, k_best=kb, margin_mean=gs.mean(), margin_sd=gs.std(ddof=1), margin_q05=np.quantile(gs, .05), margin_q50=np.median(gs),
                             margin_q95=np.quantile(gs, .95), p_reversal=float(np.mean(gs <= 0)),
                             k_noise_equiv_analytic=(V.N / 2 if fam == "remove" else np.nan)))
    print(ci, len(rows), flush=True)
    pd.DataFrame(rows).to_csv(a_.out, index=False)
