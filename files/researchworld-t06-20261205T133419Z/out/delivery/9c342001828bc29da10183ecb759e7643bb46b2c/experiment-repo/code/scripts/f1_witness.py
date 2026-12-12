"""F1 data: leaderboard scores with cluster-bootstrap intervals, and the flip witness (which cells, how many votes) of the
top1/topk/adjacent claims.  Writes results/f1/<dataset>__scores.csv and results/f1/<dataset>__<adv>__witness.csv"""
import argparse, os
import numpy as np, pandas as pd
from fliplib import bt, flip, claims, registry, meta

ap = argparse.ArgumentParser()
ap.add_argument("--dataset", required=True)
ap.add_argument("--lam", type=float, default=0.1)
ap.add_argument("--boot", type=int, default=500)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--out", default="results/f1")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
v = registry.get(a.dataset)
d, C, M = v.design()
K = d.K
inst0 = flip.Instance(d, C, a.lam, "remove")
th = inst0.beta0[:K]
rng = np.random.default_rng([a.seed, 5])
nc = M.shape[0]
TH = np.empty((a.boot, K)); RK = np.empty((a.boot, K))
for b in range(a.boot):
    w = rng.multinomial(nc, np.full(nc, 1.0 / nc)).astype(float)
    s, N = bt.sN((M.T @ w).reshape(-1, 3))
    TH[b] = bt.fit(d, s, N, a.lam, inst0.beta0)[:K]
    RK[b] = (-TH[b]).argsort().argsort() + 1
rank = (-th).argsort().argsort() + 1
tag = a.dataset.replace(":", "_")
cnt = np.bincount(np.concatenate([v.a, v.b]), minlength=K)
pd.DataFrame(dict(dataset=a.dataset, model=v.names, rank=rank, theta=th, ci_lo=np.percentile(TH, 2.5, 0), ci_hi=np.percentile(TH, 97.5, 0),
                  rank_lo=np.percentile(RK, 2.5, 0), rank_hi=np.percentile(RK, 97.5, 0), n_votes=cnt, boot=a.boot, lam=a.lam,
                  rev=meta.rev(), snapshot=meta.snapshot(C))).sort_values("rank").to_csv(f"{a.out}/{tag}__scores.csv", index=False)
OUT = ["win_first", "win_second", "tie"]
for adv in ("remove", "flip"):
    inst = flip.Instance(d, C, a.lam, adv)
    rows = []
    for c in claims.claim_set(inst.beta0, K, all_pairs=False):
        res = flip.solve_claim(inst, claims.make_claim(c), relax=True)
        m = res["m"]
        cl = res["claim_used"]
        for j in np.where(m > 0)[0]:
            g = inst.mg[j]; src = inst.msrc[j] % 3
            rows.append(dict(dataset=a.dataset, adv=adv, type=c["type"], topk_k=c["k"], rankA=c["rankA"], rankB=c["rankB"],
                             nameA=v.names[c["A"]], nameB=v.names[c["B"]] if c["B"] >= 0 else "", k_star=res["k"], verified=res["verified"],
                             competitors_in_witness="" if c["type"] not in ("top1", "topk") else ";".join(v.names[j2] for j2 in (cl.S if cl.S is not None else [])),
                             cell_first=v.names[d.ga[g]], cell_second=v.names[d.gb[g]], cell_home=int(d.gh[g]), source_outcome=OUT[src],
                             target_outcome="(removed)" if adv == "remove" else OUT[inst.mtgt[j] % 3], votes_moved=int(round(m[j])),
                             cell_votes=int(inst.cap[inst.msrc[j]])))
    pd.DataFrame(rows).to_csv(f"{a.out}/{tag}__{adv}__witness.csv", index=False)
    print(a.dataset, adv, "claims", len({(r['type'], r['topk_k'], r['rankA']) for r in rows}), flush=True)
