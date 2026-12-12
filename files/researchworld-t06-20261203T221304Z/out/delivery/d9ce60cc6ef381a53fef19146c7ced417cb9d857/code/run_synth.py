"""Synthetic design grid. usage: run_synth.py OUT.csv chunk/nchunks. Each cell: 3 data seeds; claims = all pairs among the
fitted top 8; families remove, flip_pooled (exact-verified k); columns as run_claims plus the cell parameters and tie rate."""
import sys, itertools
import numpy as np, pandas as pd
from lbstab import bt, attacks as A, synthetic as S
out, ch = sys.argv[1], sys.argv[2]
c, n = map(int, ch.split("/"))
grid = list(itertools.product([2000, 8000, 32000], [6, 20, 60], [0.0, 0.5, 1.0], [0.0, 1.0], [0.5]))
rows = []
for gi, (N, P, nu, alpha, sigma) in enumerate(grid):
    if gi % n != c: continue
    for seed in range(3):
        V = S.make(P, N, sigma=sigma, alpha=alpha, nu=nu, seed=1000 * gi + seed)
        at = A.Attacker(V); b = at.beta_hat
        order = np.argsort(-b[:P]); top = order[:min(8, P)]
        Bv = bt.bootstrap_betas(V, 100, 5, beta0=b)
        for r in range(len(top)):
            for s in range(r + 1, len(top)):
                i, j = top[r], top[s]
                st, a, psi = A.claim_stats(V, b, i, j)
                for fam in ("remove", "flip_pooled"):
                    kl, _ = at.linear(a, fam); ko = at.oneshot(a, fam, V.N // 3, kl); kg, _ = at.greedy(a, fam, V.N // 3)
                    cands = [k for k in (ko, kg) if k is not None]
                    rows.append(dict(dataset=f"synth_N{N}_P{P}_nu{nu}_a{alpha}", cell=gi, seed=seed, N_=N, P_=P, nu=nu, alpha=alpha, sigma=sigma,
                                     tie_rate=float(np.mean(V.y == 0.5)), i=V.names[i], j=V.names[j], true_gap=float(V.theta[i] - V.theta[j]),
                                     family=fam, unit="vote", k_lin=kl, k_oneshot=ko, k_greedy=kg, k_best=min(cands) if cands else None,
                                     se_boot_vote=float(np.std(Bv @ a, ddof=1)), **st))
        print(gi, seed, len(rows), flush=True)
pd.DataFrame(rows).to_csv(out, index=False)
