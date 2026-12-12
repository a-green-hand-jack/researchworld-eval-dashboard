"""Rank-rule claims (`rule`, see fliplib/rule.py) for the top --top models by point estimate: rule rank, flip budget under the exact rule,
cluster-bootstrap z and probability of the cheapest separation, bootstrap check of the rule.  Writes results/rule/<dataset>__<adv>.csv"""
import argparse, os, time
import numpy as np, pandas as pd
from fliplib import bt, flip, registry, meta, rule

ap = argparse.ArgumentParser()
ap.add_argument("--dataset", required=True)
ap.add_argument("--adv", default="remove")
ap.add_argument("--lam", type=float, default=0.1)
ap.add_argument("--top", type=int, default=10)
ap.add_argument("--cand", type=int, default=6, help="competitors B tried per A (cheapest first-order cost)")
ap.add_argument("--boot", type=int, default=200)
ap.add_argument("--chk", type=int, default=100, help="bootstrap replicates of the check at the witness")
ap.add_argument("--rounds", type=int, default=4)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--out", default="results/rule")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
v = registry.get(a.dataset)
d, C, M = v.design()
K, n = d.K, int(C.sum())
inst = flip.Instance(d, C, a.lam, a.adv)
REV, SNAP = meta.rev(), meta.snapshot(C)
th0 = inst.beta0[:K]
se0 = rule.sandwich_se(d, C, a.lam, inst.beta0)
rk0 = rule.rule_ranks(th0, se0)
# cluster bootstrap of theta: z, p_boot and percentile-CI rule ranks
rng = np.random.default_rng([a.seed, 1])
TH = np.empty((a.boot, K))
for b in range(a.boot):
    w = rng.multinomial(M.shape[0], np.full(M.shape[0], 1.0 / M.shape[0])).astype(float)
    cnt = (M.T @ w).reshape(-1, 3)
    TH[b] = bt.fit(d, *bt.sN(cnt), a.lam, inst.beta0)[:K]
lo, hi = np.percentile(TH, 2.5, axis=0), np.percentile(TH, 97.5, axis=0)
rk_boot = 1 + (lo[None, :] > hi[:, None]).sum(1)
order = np.argsort(-th0)
rows, t0 = [], time.time()
for A in order[:a.top]:
    S = np.where(th0 - rule.Z * se0 > th0[A] + rule.Z * se0[A])[0]
    others = [j for j in range(K) if j != A and j not in set(S)]
    base = rule_rank = int(rk0[A])
    cost = []
    for j in others:
        delta = rule.Z * (se0[A] + se0[j])
        cost.append(inst.first_order_k(rule.SepClaim(A, j, delta))[0])
    cands = [others[i] for i in np.argsort(cost, kind="stable")[:a.cand]]
    best = dict(k=np.inf, B=-1, verified=False, rounds=0, kfo=np.inf, m=None)
    for j in cands:
        delta = rule.Z * (se0[A] + se0[j])
        for rd in range(1, a.rounds + 1):
            cl = rule.SepClaim(A, j, delta)
            r = flip.solve_claim(inst, cl, relax=True)
            if not np.isfinite(r["k"]) or r["m"] is None:
                break
            m = np.round(r["m"])
            Cn = rule.counts_after(inst, m)
            bn, sen = rule.fit_se(inst, Cn)
            rkn = rule.rule_ranks(bn[:K], sen)
            if rkn[A] > base:  # exact rule: A's rank got worse
                if r["k"] < best["k"]:
                    best = dict(k=r["k"], B=j, verified=True, rounds=rd, kfo=r["kfo"], m=m, Cn=Cn, kfo_sep=r["kfo"])
                break
            delta = rule.Z * (sen[A] + sen[j]) * 1.0000001  # SEs at the witness state
    row = dict(dataset=a.dataset, adv=a.adv, type="rule", nameA=v.names[A], rankA=int(np.where(order == A)[0][0]) + 1, rule_rank=base,
               rule_rank_boot_full=int(rk_boot[A]), n_sep_above=len(S), n=n, K=K, se_A=se0[A], se_A_boot=TH[:, A].std(ddof=1), lam=a.lam, boot=a.boot, seed=a.seed, rev=REV, snapshot=SNAP)
    if best["B"] >= 0:
        j = best["B"]
        g = TH[:, A] - TH[:, j]
        delta = rule.Z * (se0[A] + se0[j])
        sd = g.std(ddof=1)
        # bootstrap check at the witness: percentile-CI rule on iid cell resamples of the perturbed counts
        Cn = best["Cn"]
        rg = np.random.default_rng([a.seed, 2, int(A)])
        TT = np.empty((a.chk, K))
        pc = (Cn / Cn.sum()).reshape(-1)
        for b in range(a.chk):
            TT[b] = bt.fit(d, *bt.sN(rg.multinomial(int(Cn.sum()), pc).astype(float).reshape(-1, 3)), a.lam, inst.beta0)[:K]
        l2, h2 = np.percentile(TT, 2.5, axis=0), np.percentile(TT, 97.5, axis=0)
        rk_after_boot = 1 + (l2[None, :] > h2[A]).sum()
        row.update(kstar=best["k"], verified=best["verified"], rounds=best["rounds"], B_name=v.names[j], kfo=best["kfo"], eps=best["k"] / n,
                   delta=delta, margin=th0[A] - th0[j] + delta, sd_boot=sd, z=(th0[A] - th0[j] + delta) / sd,
                   p_boot=float(((g + delta) > 0).mean()), rule_rank_boot_after=int(rk_after_boot),
                   ratio=best["k"] / (((th0[A] - th0[j] + delta) / sd) * np.sqrt(n)) if (th0[A] - th0[j] + delta) > 0 else np.nan)
    rows.append(row)
    print(a.dataset, a.adv, v.names[A], "rule rank", base, "k*", row.get("kstar"), f"{time.time()-t0:.0f}s", flush=True)
pd.DataFrame(rows).to_csv(f"{a.out}/{a.dataset.replace(':', '_')}__{a.adv}.csv", index=False)
