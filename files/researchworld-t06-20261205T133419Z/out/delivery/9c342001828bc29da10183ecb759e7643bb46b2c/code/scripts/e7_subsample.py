"""E7 (scaling in n) and E6 (matched n across designs): flip budgets on random subsamples of the votes.
--claims fixed:   the population claims (top1/topk/adj + --pairs random pairs of the full-data fit, mapped by model
                  name); a claim is evaluated in a subsample only if it holds there (column `holds`).
--claims derived: the claim set is re-derived from each subsample's own fit (top1/topk/adj + --pairs pairs).
Each (fraction or n, replicate) is a simple random sample of votes without replacement (votes of a cluster are
sampled independently); z and p_boot use the cluster bootstrap of the subsample (B=--boot).
Writes results/e7/<tag>.csv"""
import argparse, os, time
import numpy as np, pandas as pd
from fliplib import bt, flip, claims, registry, meta

ap = argparse.ArgumentParser()
ap.add_argument("--dataset", required=True)
ap.add_argument("--adv", default="remove")
ap.add_argument("--claims", default="fixed", choices=["fixed", "derived"])
ap.add_argument("--fracs", default="")
ap.add_argument("--ns", default="")
ap.add_argument("--reps", type=int, default=20)
ap.add_argument("--pairs", type=int, default=40)
ap.add_argument("--boot", type=int, default=60)
ap.add_argument("--lam", type=float, default=0.1)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--out", default="results/e7")
ap.add_argument("--tag", default="")
ap.add_argument("--shard", default="0/1", help="i/m: process every m-th (level, rep) task")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
v = registry.get(a.dataset)
N = len(v)
levels = [("frac", float(x)) for x in a.fracs.split(",") if x] + [("n", int(x)) for x in a.ns.split(",") if x]
si, sm = [int(x) for x in a.shard.split("/")]
REV = meta.rev()


def pair_sample(cs, rng, m):
    pi = [i for i, c in enumerate(cs) if c["type"] == "pair"]
    keep = set(rng.permutation(pi)[:m].tolist())
    return [c for i, c in enumerate(cs) if c["type"] != "pair" or i in keep]


pop = None
if a.claims == "fixed":
    d0, C0, _ = v.design()
    b0 = bt.fit(d0, *bt.sN(C0), a.lam)
    cs0 = pair_sample(claims.claim_set(b0, d0.K), np.random.default_rng([a.seed, 7]), a.pairs)
    pop = [dict(c, nameA=v.names[c["A"]], nameB=v.names[c["B"]] if c["B"] >= 0 else "") for c in cs0]
rows = []
t0 = time.time()
task = 0
for li, (kind, lev) in enumerate(levels):
    nsub = int(round(lev * N)) if kind == "frac" else int(lev)
    reps = 1 if nsub >= N else a.reps
    for r in range(reps):
        task += 1
        if (task - 1) % sm != si:
            continue
        rng = np.random.default_rng([a.seed, li, r])
        mask = np.zeros(N, bool)
        mask[rng.choice(N, nsub, replace=False)] = True
        sv = v.subset(mask) if nsub < N else v
        d, C, M = sv.design()
        n = int(C.sum())
        inst = flip.Instance(d, C, a.lam, a.adv)
        if a.claims == "fixed":
            ix = {nm: i for i, nm in enumerate(sv.names)}
            cs = []
            for c in pop:
                if c["nameA"] in ix and (c["B"] < 0 or c["nameB"] in ix):
                    cs.append(dict(c, A=ix[c["nameA"]], B=ix[c["nameB"]] if c["B"] >= 0 else -1))
            keep = []
            for c in cs:
                keep.append(claims.make_claim(c).holds(inst.beta0, d.K))
        else:
            cs = pair_sample(claims.claim_set(inst.beta0, d.K), rng, a.pairs)
            keep = [True] * len(cs)
        hold = [c for c, k in zip(cs, keep) if k]
        if not hold:
            continue
        G = claims.bootstrap_margins(d, M, a.lam, hold, a.boot, np.random.default_rng([a.seed, li, r, 1]), inst.beta0)
        g0 = claims.margins(hold, inst.beta0, d.K)
        sd = G.std(0, ddof=1); pb = (G > flip.EPS).mean(0)
        for i, c in enumerate(hold):
            res = flip.solve_claim(inst, claims.make_claim(c), relax=True)
            rows.append(dict(dataset=a.dataset, adv=a.adv, mode=a.claims, level_kind=kind, level=lev, rep=r, n_sub=n, K=d.K,
                             **{k: c[k] for k in ("type", "k", "rankA", "rankB")},
                             nameA=sv.names[c["A"]], nameB=sv.names[c["B"]] if c["B"] >= 0 else "",
                             margin=g0[i], sd_boot=sd[i], z=g0[i] / sd[i] if sd[i] > 0 else np.nan, p_boot=pb[i],
                             kfo=res["kfo"], greedy=res["greedy"], kstar=res["k"], verified=res["verified"],
                             eps=res["k"] / n, ratio=res["k"] / (g0[i] / sd[i] * np.sqrt(n)) if g0[i] > 0 and sd[i] > 0 else np.nan,
                             lam=a.lam, boot=a.boot, seed=a.seed, rev=REV, snapshot=meta.snapshot(C)))
        print(f"{a.dataset} {kind}={lev} rep {r} n={n} claims={len(hold)} {time.time()-t0:.0f}s", flush=True)
tag = a.tag or (a.dataset.replace(":", "_") + f"__{a.claims}__{a.adv}")
pd.DataFrame(rows).to_csv(f"{a.out}/{tag}{'' if sm == 1 else f'__s{si}'}.csv", index=False)
print("done", time.time() - t0, flush=True)
