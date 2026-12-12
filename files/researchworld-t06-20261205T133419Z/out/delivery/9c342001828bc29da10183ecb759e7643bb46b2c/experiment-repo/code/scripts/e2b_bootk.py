"""E2b: cluster-bootstrap distribution of the flip budget.  For each claim (true on the full data) resample
clusters B times, refit, and whenever the claim still holds solve its flip budget with iterative influence +
exact refit (`greedy`, no relaxation) on the resampled counts.  Reports the percentile interval of k* over the
replicates where the claim holds, the number of such replicates, and the same for the first-order budget.
Writes results/e2b/<dataset>__<adv>.csv"""
import argparse, os, time
import numpy as np, pandas as pd
from fliplib import bt, flip, claims, registry, meta

ap = argparse.ArgumentParser()
ap.add_argument("--dataset", required=True)
ap.add_argument("--adv", default="remove")
ap.add_argument("--lam", type=float, default=0.1)
ap.add_argument("--boot", type=int, default=100)
ap.add_argument("--pairs", type=int, default=60, help="random pair claims besides top1/topk/adj")
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--out", default="results/e2b")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
rng = np.random.default_rng([a.seed, 3])
v = registry.get(a.dataset)
d, C, M = v.design()
n = int(C.sum())
inst = flip.Instance(d, C, a.lam, a.adv)
cs = claims.claim_set(inst.beta0, d.K, all_pairs=True)
pi = [i for i, c in enumerate(cs) if c["type"] == "pair"]
drop = set(rng.permutation(pi)[a.pairs:].tolist())
cs = [c for i, c in enumerate(cs) if i not in drop]
cl = [claims.make_claim(c) for c in cs]
kg = np.full((a.boot, len(cs)), np.nan)   # greedy budget at replicate (nan: claim false in the replicate)
kf = np.full((a.boot, len(cs)), np.nan)   # first-order budget
nc = M.shape[0]
t0 = time.time()
for b in range(a.boot):
    w = rng.multinomial(nc, np.full(nc, 1.0 / nc)).astype(float)
    cnt = (M.T @ w).reshape(-1, 3)
    ib = flip.Instance(d, cnt, a.lam, a.adv)
    for i, c in enumerate(cl):
        if not c.holds(ib.beta0, d.K):
            continue
        r = flip.solve_claim(ib, c, relax=False)
        kg[b, i] = r["greedy"]; kf[b, i] = r["kfo"]
    if (b + 1) % 10 == 0:
        print(f"{a.dataset} {a.adv} rep {b+1}/{a.boot} {time.time()-t0:.0f}s", flush=True)
# point estimates with the same solver
rows = []
SNAP = meta.snapshot(C); REV = meta.rev()
for i, (c, cc) in enumerate(zip(cs, cl)):
    r = flip.solve_claim(inst, cc, relax=False)
    x = kg[:, i]; ok = np.isfinite(x) & np.isfinite(x)
    xo = x[ok]; fo = kf[:, i][np.isfinite(kf[:, i])]
    q = (lambda arr, p: float(np.percentile(arr, p)) if len(arr) else np.nan)
    rows.append(dict(dataset=a.dataset, adv=a.adv, **c, n=n, kstar_point=r["greedy"], kfo_point=r["kfo"], n_boot=a.boot,
                     n_boot_holds=int(ok.sum()), p_hold=ok.mean(), k_lo=q(xo, 2.5), k_med=q(xo, 50), k_hi=q(xo, 97.5),
                     kfo_lo=q(fo, 2.5), kfo_med=q(fo, 50), kfo_hi=q(fo, 97.5), lam=a.lam, seed=a.seed, rev=REV, snapshot=SNAP))
tag = a.dataset.replace(":", "_")
pd.DataFrame(rows).to_csv(f"{a.out}/{tag}__{a.adv}.csv", index=False)
print("done", time.time() - t0, flush=True)
