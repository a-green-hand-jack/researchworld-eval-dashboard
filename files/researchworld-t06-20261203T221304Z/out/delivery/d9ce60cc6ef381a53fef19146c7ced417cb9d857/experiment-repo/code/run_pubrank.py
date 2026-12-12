"""Published-rank claims (Arena rule: rank_m = 1 + #{j : CI_lo(theta_j) > CI_hi(theta_m)}, 95% percentile vote-bootstrap CIs).
For each model m: smallest k (exact-verified upper bound) that changes the status of some pair (j above m strictly <-> not),
CIs held rigid in the search; then the attacked data are re-bootstrapped (B_VER draws, same y/w) and the published rank of m recomputed.
usage: run_pubrank.py DATASET OUT.csv NMODELS"""
import sys
import numpy as np, pandas as pd
from lbstab import bt, attacks as A
import run_claims as rc

name, out, nmod = sys.argv[1], sys.argv[2], int(sys.argv[3])
B, B_VER, NCAND = 200, 100, 5
V = rc.load(name); at = A.Attacker(V); b = at.beta_hat; P = V.P
Bv = bt.bootstrap_betas(V, B, rc.SEED, beta0=b)[:, :P]
lo, hi = np.percentile(Bv, 2.5, 0), np.percentile(Bv, 97.5, 0)
def pubrank(lo_, hi_): return 1 + np.array([(lo_ > hi_[m]).sum() for m in range(P)])
r0 = pubrank(lo, hi)
order = np.argsort(-b[:P])
rows = []
for m in order[:nmod]:
    cands = []
    for j in range(P):
        if j == m: continue
        c = (b[j] - lo[j]) + (hi[m] - b[m])
        if lo[j] > hi[m]:      # j strictly above m: bring theta_j - theta_m down to <= c
            a = bt.pair_vec(P, j, m); t = c
        else:                  # not strictly above: push theta_j - theta_m above c
            a = bt.pair_vec(P, m, j); t = -c - 1e-9
        st, _, psi = A.claim_stats(V, b, *(j, m) if lo[j] > hi[m] else (m, j))
        cands.append((abs(float(a @ b) - t) / st["se_vote"], j, a, t))
    cands.sort(key=lambda x: x[0])
    for fam in ("remove", "flip_pooled"):
        best = None
        for zq, j, a, t in cands[:NCAND]:
            at.t = t
            kl, _ = at.linear(a, fam); ko = at.oneshot(a, fam, V.N // 3, kl); kg, _ = at.greedy(a, fam, V.N // 3)
            kk = [k for k in (ko, kg) if k is not None]
            if kk and (best is None or min(kk) < best[0]):
                at.greedy(a, fam, V.N // 3); best = (min(kk), j, zq, kl, ko, kg, at.last)
        at.t = 0.0
        row = dict(dataset=name, model=V.names[m], rank_point=int(np.sum(b[:P] > b[m]) + 1), rank_published=int(r0[m]), family=fam,
                   n_cands=NCAND, k_best=best[0] if best else None)
        if best:
            k, j, zq, kl, ko, kg, last = best
            y, w = last
            rng = np.random.default_rng(rc.SEED + 900 + int(m))
            vb = np.empty((B_VER, P))
            for r in range(B_VER):
                vb[r] = bt.fit(V, y=y, w=w * np.bincount(rng.integers(0, V.N, V.N), minlength=V.N), beta0=b)[:P]
            lo2, hi2 = np.percentile(vb, 2.5, 0), np.percentile(vb, 97.5, 0)
            r1 = pubrank(lo2, hi2)
            row.update(j_critical=V.names[j], z_margin=zq, k_lin=kl, k_oneshot=ko, k_greedy=kg, rank_published_after=int(r1[m]),
                       published_rank_changed=bool(r1[m] != r0[m]), n_models_status_changed=int(np.sum((lo2 > hi2[m]) != (lo > hi[m]))))
        rows.append(row); print(row, flush=True)
pd.DataFrame(rows).to_csv(out, index=False)
