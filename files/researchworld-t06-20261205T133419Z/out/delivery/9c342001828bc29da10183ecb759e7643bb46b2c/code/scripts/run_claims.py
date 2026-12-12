"""E2 driver: pre-specified claim set on one dataset/subset, one adversary class.
For every claim true on the full data: cluster-bootstrap margin SD (z) and probability, and
flip-budget witnesses from each solver.  Writes results/e2/<dataset>__<adv>.csv"""
import argparse, os, time, json, subprocess
import numpy as np, pandas as pd
from fliplib import bt, flip, claims, registry, meta

ap = argparse.ArgumentParser()
ap.add_argument("--dataset", required=True)
ap.add_argument("--adv", default="remove")
ap.add_argument("--lam", type=float, default=0.1)
ap.add_argument("--boot", type=int, default=200)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--relax-pairs", type=int, default=60, help="number of random pair claims also given the relaxation")
ap.add_argument("--no-pairs", action="store_true")
ap.add_argument("--pair-sample", type=int, default=0, help="if >0, only this many random pair claims (robustness grids)")
ap.add_argument("--random-baseline", action="store_true", help="E1: random-supporting baseline on claims that get the relaxation")
ap.add_argument("--max-claims", type=int, default=0, help="pilot only")
ap.add_argument("--out", default="results/e2")
ap.add_argument("--tag", default="", help="suffix of the output file (robustness runs)")
a = ap.parse_args()

os.makedirs(a.out, exist_ok=True)
rng = np.random.default_rng(a.seed)
v = registry.get(a.dataset)
d, C, M = v.design()
inst = flip.Instance(d, C, a.lam, a.adv)
n = int(C.sum())
REV, SNAP = meta.rev(), meta.snapshot(C)
cs = claims.claim_set(inst.beta0, d.K, all_pairs=not a.no_pairs)
if a.pair_sample:
    pi = [i for i, c in enumerate(cs) if c["type"] == "pair"]
    drop = set(rng.permutation(pi)[a.pair_sample:].tolist())
    cs = [c for i, c in enumerate(cs) if i not in drop]
if a.max_claims:
    cs = [cs[i] for i in rng.permutation(len(cs))[:a.max_claims]]
t0 = time.time()
G = claims.bootstrap_margins(d, M, a.lam, cs, a.boot, np.random.default_rng(a.seed + 1), inst.beta0)
g0 = claims.margins(cs, inst.beta0, d.K)
sd = G.std(0, ddof=1)
pb = (G > flip.EPS).mean(0)
Gi = claims.bootstrap_margins_iid(d, C, a.lam, cs, a.boot, np.random.default_rng(a.seed + 2), inst.beta0)
sd_iid = Gi.std(0, ddof=1)
pb_iid = (Gi > flip.EPS).mean(0)
print(f"{a.dataset} {a.adv}: n={n} K={d.K} claims={len(cs)} bootstrap {time.time()-t0:.1f}s", flush=True)
pair_idx = [i for i, c in enumerate(cs) if c["type"] == "pair"]
relax_pairs = set(rng.permutation(pair_idx)[:a.relax_pairs].tolist())
rows = []
for i, c in enumerate(cs):
    t = time.time()
    cl = claims.make_claim(c)
    do_relax = c["type"] != "pair" or i in relax_pairs
    r = flip.solve_claim(inst, cl, relax=do_relax, rng=np.random.default_rng([a.seed, 99, i]) if (a.random_baseline and do_relax) else None)
    z = g0[i] / sd[i] if sd[i] > 0 else np.nan
    rows.append(dict(dataset=a.dataset, adv=a.adv, **c, nameA=v.names[c["A"]],
                     nameB=v.names[c["B"]] if c["B"] >= 0 else "", n=n, K=d.K, margin=g0[i], sd_boot=sd[i], z=z, sd_iid=sd_iid[i], z_iid=g0[i] / sd_iid[i], p_iid=pb_iid[i],
                     p_boot=pb[i], kfo=r["kfo"], oneshot=r["oneshot"], greedy=r["greedy"], relax=r["relax"] if do_relax else np.nan,
                     relax_cont=r["relax_cont"] if do_relax else np.nan, rand_med=r.get("rand_med", np.nan), rand_min=r.get("rand_min", np.nan),
                     t_greedy=r["t_greedy"], t_oneshot=r["t_oneshot"], t_relax=r["t_relax"], t_rand=r.get("t_rand", np.nan),
                     verified_greedy=r["verified_greedy"], verified_relax=r["verified_relax"], relax_run=do_relax, kstar=r["k"], verified=r["verified"],
                     eps=r["k"] / n, ratio=r["k"] / (z * np.sqrt(n)) if z > 0 else np.nan,
                     seconds=time.time() - t, lam=a.lam, seed=a.seed, boot=a.boot, rev=REV, snapshot=SNAP))
    if (i + 1) % 50 == 0:
        print(f"  {i+1}/{len(cs)} {time.time()-t0:.0f}s", flush=True)
df = pd.DataFrame(rows)
tag = a.dataset.replace(":", "_") + a.tag
df.to_csv(f"{a.out}/{tag}__{a.adv}.csv", index=False)
print("done", time.time() - t0, "s; verified all:", bool(df.verified.all()), flush=True)
