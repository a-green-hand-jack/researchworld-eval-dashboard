"""Dataset bootstrap for the uncertainty of the design statistics (median kappa, tau, ratio): resample votes (or clusters),
refit, re-run the claims among the fitted top-12 (all pairs), exact-verified k. usage: run_boot.py DATASET OUT.csv B unit [first]"""
import sys
import numpy as np, pandas as pd
from lbstab import bt, attacks as A
import run_claims as rc
name, out, B, unit = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
first = int(sys.argv[5]) if len(sys.argv) > 5 else 0
V0 = rc.load(name)
rows = []
for b in range(first, first + B):
    rng = np.random.default_rng(rc.SEED + 100 + b)
    if unit == "cluster":
        ncl = V0.cluster.max() + 1
        cl = rng.integers(0, ncl, ncl)
        order = np.argsort(V0.cluster, kind="stable")
        starts = np.searchsorted(V0.cluster[order], np.arange(ncl + 1))
        idx = np.concatenate([order[starts[c]:starts[c + 1]] for c in cl])
    else:
        idx = rng.integers(0, V0.N, V0.N)
    V = V0.subset(idx)
    if unit == "cluster":   # relabel clusters so duplicates of one cluster are distinct clusters (not needed for the vote-unit SE)
        V.cluster = None
    at = A.Attacker(V)
    ordr = np.argsort(-at.beta_hat[:V.P])[:12]
    for r in range(len(ordr)):
        for s in range(r + 1, len(ordr)):
            i, j = ordr[r], ordr[s]
            st, a, psi = A.claim_stats(V, at.beta_hat, i, j)
            if st["z_vote"] < 2: continue
            for fam in ("remove", "flip_pooled"):
                kl, _ = at.linear(a, fam); ko = at.oneshot(a, fam, V.N // 3, kl); kg, _ = at.greedy(a, fam, V.N // 3)
                c = [k for k in (ko, kg) if k is not None]
                rows.append(dict(dataset=name, boot=b, unit=unit, i=V.names[i], j=V.names[j], family=fam, k_lin=kl, k_oneshot=ko, k_greedy=kg,
                                 k_best=min(c) if c else None, **st))
    print("boot", b, len(rows), flush=True)
    pd.DataFrame(rows).to_csv(out, index=False)
