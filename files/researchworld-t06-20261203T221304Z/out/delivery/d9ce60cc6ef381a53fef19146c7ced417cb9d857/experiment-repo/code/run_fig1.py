"""Curves for Fig. 1: margin (gap, logit units) vs k for one Arena-55k claim: random removal / random flip (mean, 5-95% band, R draws, exact refit),
one-shot (influence-ranked at the original fit, exact refit at each k) and sequential-greedy (exact refit at each batch) removal / flip.
usage: run_fig1.py OUT.csv 'MODEL_I' 'MODEL_J' [R]"""
import sys
import numpy as np, pandas as pd
from lbstab import bt, attacks as A, noise
import run_claims as rc

out, mi, mj = sys.argv[1], sys.argv[2], sys.argv[3]; R = int(sys.argv[4]) if len(sys.argv) > 4 else 100
V = rc.load("arena55k"); at = A.Attacker(V); b = at.beta_hat
ix = {n: k for k, n in enumerate(V.names)}; i, j = ix[mi], ix[mj]
st, a, psi = A.claim_stats(V, b, i, j)
Bv = bt.bootstrap_betas(V, 200, rc.SEED, cluster=False, beta0=b)
gb = Bv[:, :V.P]
se_i, se_j = float(gb[:, i].std(ddof=1)), float(gb[:, j].std(ddof=1)); se_gap = float((gb @ a[:V.P]).std(ddof=1))
rows = []
common = dict(dataset="arena55k", i=mi, j=mj, gap=st["gap"], se_vote=st["se_vote"], z_vote=st["z_vote"], N=V.N,
              margin_ci_nonoverlap_individual=1.96 * (se_i + se_j), margin_ci_excludes_zero_gap=1.96 * se_gap)
for fam, rname in (("remove", "removal"), ("flip_pooled", "flip")):
    kl, _ = at.linear(a, fam); kg, traj = at.greedy(a, fam, V.N // 3)
    kmax = int(2 * (kg or 200))
    rows.append(dict(common, action=f"greedy_{rname}", k=0, margin_mean=st["gap"], verified_exact_refit=True))
    for k, g in traj: rows.append(dict(common, action=f"greedy_{rname}", k=k, margin_mean=g, verified_exact_refit=True))
    # one-shot: rank by the influence gains at the original fit, exact refit at each k
    y0, w0, mod0 = V.y, np.ones(V.N), np.zeros(V.N, bool)
    g, yn = at._gains(fam, a, y0, w0, b, mod0)
    order = np.argsort(-g); order = order[np.isfinite(g[order]) & (g[order] > 0)]
    ks = sorted({int(x) for x in np.unique(np.geomspace(1, min(kmax, len(order)), 25).round())})
    for k in ks:
        yy, ww, mm = at._apply(fam, y0, w0, mod0, order[:k], yn)
        rows.append(dict(common, action=f"oneshot_{rname}", k=k, margin_mean=float(a @ bt.fit(V, y=yy, w=ww, beta0=b)), verified_exact_refit=True))
    for k in sorted({int(x) for x in np.unique(np.geomspace(1, kmax, 14).round())}):
        gs = noise.random_change(V, b, a, fam, k, R, rc.SEED + k)
        rows.append(dict(common, action=f"rand_{rname}", k=k, margin_mean=gs.mean(), margin_q05=np.quantile(gs, .05), margin_q95=np.quantile(gs, .95), R=R,
                         verified_exact_refit=True))
    print(fam, "k_greedy", kg, "k_lin", kl, flush=True)
    pd.DataFrame(rows).to_csv(out, index=False)
