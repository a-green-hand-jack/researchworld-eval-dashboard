"""E1 (certified reference on the MT-Bench designs, 6 models): certified lower bound on k* for every claim of E2, by the
spatial branch and bound of fliplib/certify.py, next to the best verified witness of E2 (an upper bound).
Claim A-above-B (pair, adj): one set S=[B].  top1: min over S=[j], j != A.  top-k: min over S = every k-subset of the other models
(A leaves the top k iff k others reach A).  A claim's bound is the minimum over its sets of the bound of the set.
lb = k_ub  -> certified optimal.  lb < k_ub -> certified: no flip with fewer than lb votes (gap k_ub - lb).
Writes results/e1_certify/<dataset>__<adv>.csv"""
import argparse, itertools, os, time
import numpy as np, pandas as pd
from fliplib import flip, claims, registry, meta
from fliplib.certify import Certifier

ap = argparse.ArgumentParser()
ap.add_argument("--dataset", required=True)
ap.add_argument("--adv", default="remove")
ap.add_argument("--lam", type=float, default=0.1)
ap.add_argument("--node-limit", type=int, default=20000)
ap.add_argument("--time-limit", type=float, default=120.0, help="seconds per (claim, competitor set)")
ap.add_argument("--rho-cap", type=float, default=5.0, help="largest trust-region radius (l2) the search may use")
ap.add_argument("--max-claims", type=int, default=0)
ap.add_argument("--out", default="results/e1_certify")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
v = registry.get(a.dataset)
d, C, M = v.design()
inst = flip.Instance(d, C, a.lam, a.adv)
assert not d.use_home
e2 = pd.read_csv(f"results/e2/{a.dataset.replace(':', '_')}__{a.adv}.csv")
cert = Certifier(inst)
K = d.K
REV = meta.rev()
rows = []
t00 = time.time()
sel = e2 if not a.max_claims else e2.iloc[:a.max_claims]
for _, r in sel.iterrows():
    typ, A, B, k = r["type"], int(r["A"]), int(r["B"]), int(r["k"])
    kub = int(min(r["kstar"], r["oneshot"] if np.isfinite(r["oneshot"]) else np.inf))
    others = [j for j in range(K) if j != A]
    if typ in ("pair", "adj"):
        sets = [[B]]
    elif typ == "top1":
        sets = [[j] for j in others]
    else:
        sets = [list(s) for s in itertools.combinations(others, k)]
    t0 = time.time()
    res = []
    for S in sets:
        res.append(cert.certify(A, S, kub, node_limit=a.node_limit, time_limit=a.time_limit, rho_cap=a.rho_cap))
    lb = min(x["lb"] for x in res)
    status = "certified_optimal" if lb >= kub else "lower_bound"
    rows.append(dict(dataset=a.dataset, adv=a.adv, type=typ, A=A, B=B, k=k, rankA=int(r["rankA"]), rankB=int(r["rankB"]), n=int(C.sum()), K=K,
                     k_ub=kub, lb=int(lb), gap=kub - int(lb), lb_over_ub=lb / kub, status=status, n_sets=len(sets),
                     n_sets_closed=sum(x["status"] in ("certified", "bound") for x in res), budget_T=min(x["T"] for x in res),
                     rho=max(x["rho"] for x in res), nodes=sum(x["nodes"] for x in res), seconds=time.time() - t0,
                     lam=a.lam, rho_cap=a.rho_cap, node_limit=a.node_limit, rev=REV))
    print(f"{a.dataset} {a.adv} {typ} A={A} B={B} k={k} k_ub={kub} lb={lb} {status} sets={len(sets)} T={rows[-1]['budget_T']} {time.time()-t0:.1f}s", flush=True)
df = pd.DataFrame(rows)
df.to_csv(f"{a.out}/{a.dataset.replace(':', '_')}__{a.adv}.csv", index=False)
print(f"done {time.time()-t00:.0f}s; certified optimal {int((df.status == 'certified_optimal').sum())}/{len(df)}; median lb/ub {df.lb_over_ub.median():.3f}")
