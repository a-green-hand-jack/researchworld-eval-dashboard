"""E5: typical-case perturbations of the same claim set: random removal of k votes, random label noise at
rate p (changed label uniform over the other two), compared with the worst-case budgets of E2.
Writes results/e5/<dataset>.csv (one row per claim x perturbation level: flip probability)."""
import argparse, os, time
import numpy as np, pandas as pd
from fliplib import bt, claims, registry, flip, meta

ap = argparse.ArgumentParser()
ap.add_argument("--dataset", required=True)
ap.add_argument("--lam", type=float, default=0.1)
ap.add_argument("--R", type=int, default=1000)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--out", default="results/e5")
ap.add_argument("--noise", default="0.01,0.02,0.05,0.1,0.2,0.34")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
v = registry.get(a.dataset)
d, C, M = v.design(); K = d.K; n = int(C.sum())
s0, N0 = bt.sN(C)
beta0 = bt.fit(d, s0, N0, a.lam)
cs = claims.claim_set(beta0, K)
isp = np.array([c["type"] in ("adj", "pair") for c in cs])
A = np.array([c["A"] for c in cs]); B = np.array([c["B"] for c in cs])
ntop = np.where(~isp)[0]
tops = [claims.make_claim(cs[i]) for i in ntop]


def flipped(beta):
    th = beta[:K]
    f = np.zeros(len(cs), bool)
    f[isp] = (th[A[isp]] - th[B[isp]]) <= flip.EPS
    for i, cl in zip(ntop, tops):
        f[i] = cl.margin(beta, K)[0] <= flip.EPS
    return f


rng = np.random.default_rng([a.seed, 17])
flat = C.reshape(-1).astype(np.int64)
ks = sorted(set(int(x) for x in np.unique(np.round(np.geomspace(1, n / 2, 22)))))
rows = []
t0 = time.time()
for k in ks:
    cnt = np.zeros(len(cs))
    for r in range(a.R):
        rem = rng.multivariate_hypergeometric(flat, k, method="marginals" if len(flat) > 200 else "count")
        cc = (flat - rem).reshape(-1, 3).astype(float)
        s, N = bt.sN(cc)
        cnt += flipped(bt.fit(d, s, N, a.lam, beta0))
    for i, c in enumerate(cs):
        rows.append(dict(pert="remove_random", level=k, claim=i, flipprob=cnt[i] / a.R))
for p in [float(x) for x in a.noise.split(",")]:
    cnt = np.zeros(len(cs))
    for r in range(a.R):
        cc = C.copy()
        ch = rng.binomial(C.astype(np.int64), p)  # changed votes per cell
        to1 = rng.binomial(ch, 0.5)               # of which go to the "next" other cell
        to2 = ch - to1
        new = C - ch
        for o in range(3):
            new[:, (o + 1) % 3] += to1[:, o]
            new[:, (o + 2) % 3] += to2[:, o]
        s, N = bt.sN(new)
        cnt += flipped(bt.fit(d, s, N, a.lam, beta0))
    for i, c in enumerate(cs):
        rows.append(dict(pert="label_noise", level=p, claim=i, flipprob=cnt[i] / a.R))
df = pd.DataFrame(rows)
cl = pd.DataFrame(cs); cl["claim"] = np.arange(len(cs)); cl["dataset"] = a.dataset; cl["n"] = n
df = df.merge(cl, on="claim")
df["R"] = a.R; df["lam"] = a.lam; df["seed"] = a.seed; df["rev"] = meta.rev(); df["snapshot"] = meta.snapshot(C)
df.to_csv(f"{a.out}/{a.dataset.replace(':', '_')}.csv", index=False)
print(a.dataset, "done", time.time() - t0, "s", len(df), "rows", flush=True)
