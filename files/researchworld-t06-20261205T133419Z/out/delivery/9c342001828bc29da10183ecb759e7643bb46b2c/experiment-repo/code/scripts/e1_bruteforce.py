"""E1 (exact reference): every solver against the exhaustive optimum on small random designs, where the optimum is
computable by enumerating all integer removal vectors in increasing size.  Instances: 3 models/3 groups (counts 1-8 per
cell) and 4 models/6 groups (counts 0-3).  Claim: rank-1 above rank-2 (pair), true on the full data.  Instances whose
best witness exceeds --kmax are skipped (reported count).  Adversary: remove.  Writes results/e1_bruteforce.csv"""
import argparse, itertools, time
import numpy as np, pandas as pd
from fliplib import bt, flip, meta

ap = argparse.ArgumentParser()
ap.add_argument("--n", type=int, default=120)
ap.add_argument("--kmax", type=int, default=8)
ap.add_argument("--seed", type=int, default=1)
ap.add_argument("--out", default="results/e1_bruteforce.csv")
a = ap.parse_args()


def compositions(total, caps):
    n = len(caps)
    def rec(i, left):
        if i == n - 1:
            if left <= caps[i]:
                yield (left,)
            return
        for x in range(min(left, caps[i]) + 1):
            for rest in rec(i + 1, left - x):
                yield (x,) + rest
    yield from rec(0, total)


def brute(inst, cl, kmax):
    caps = [int(c) for c in inst.cap]
    for k in range(kmax + 1):
        for m in compositions(k, caps):
            if inst.exact(np.array(m, float), cl)[0] <= flip.EPS:
                return k
    return np.inf


rng = np.random.default_rng(a.seed)
designs = {"3m3g": (bt.Design(3, [0, 0, 1], [1, 2, 2]), 1, 9), "4m6g": (bt.Design(4, [0, 0, 0, 1, 1, 2], [1, 2, 3, 2, 3, 3]), 0, 4)}
rows, skipped = [], 0
t0 = time.time()
for name, (d, lo, hi) in designs.items():
    cnt = 0
    while cnt < a.n // 2:
        C = rng.integers(lo, hi, size=(d.G, 3)).astype(float)
        if C.sum() < 8:
            continue
        inst = flip.Instance(d, C, 0.1, "remove")
        o = np.argsort(-inst.beta0[:d.K])
        cl = flip.PairClaim(o[0], o[1])
        kg, m = inst.greedy(cl, 0.0, return_m=True)
        if not np.isfinite(kg) or kg > a.kmax:
            skipped += kg > a.kmax if np.isfinite(kg) else 0
            continue
        if kg == 0:
            continue
        bf = brute(inst, cl, int(kg))
        res = flip.solve_claim(inst, cl, relax=True, rng=np.random.default_rng([a.seed, cnt]))
        kos, kfo = inst.one_shot(cl)
        rows.append(dict(design=name, inst=cnt, n=int(C.sum()), exact=bf, kfo=kfo, oneshot=kos, greedy_batch=inst.greedy(cl, 0.25),
                         greedy_single=kg, relax=res["relax"], solve_k=res["k"], rand_med=res["rand_med"], rand_min=res["rand_min"],
                         verified=res["verified"], rev=meta.rev()))
        cnt += 1
df = pd.DataFrame(rows)
df.to_csv(a.out, index=False)
print(f"done {time.time()-t0:.0f}s, {len(df)} instances, skipped (k>kmax) {skipped}")
for c in ["oneshot", "greedy_batch", "greedy_single", "relax", "solve_k", "rand_med"]:
    print(c, "optimal in", (df[c] == df.exact).mean().round(3), "mean excess", (df[c] - df.exact).mean().round(3), "max", (df[c] - df.exact).max())
assert (df[["oneshot", "greedy_batch", "greedy_single", "relax", "solve_k"]].values >= df.exact.values[:, None]).all(), "a witness below the exhaustive optimum"
