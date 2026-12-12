"""E6a-i paired comparison: MT-Bench human votes vs GPT-4 judgments on the *same battles* (question, turn, model pair).
Both label sources are restricted to the battles present in both. The claims are "A above B" for every unordered pair
of the 6 models, oriented as in the human fit, plus the human top-1 and top-k (k=3) claims; each is evaluated in both sources
(`holds`: true on that source's own fit). k* is the best verified witness, z and p_boot use the question-cluster bootstrap.
variant `all`: every human vote on a shared battle (human n > GPT-4 n, since a battle has several human votes);
variant `one_vote`: one randomly drawn human vote per battle (--reps draws), so both sources have exactly one label per battle.
Writes <--out>/e6a_claims.csv and <--out>/e6a_agreement.csv (delivered: --out results/e6a_remove and results/e6a_flip)"""
import argparse, os, time
import numpy as np, pandas as pd
from fliplib import bt, flip, claims, registry, meta

ap = argparse.ArgumentParser()
ap.add_argument("--adv", default="remove")
ap.add_argument("--lam", type=float, default=0.1)
ap.add_argument("--boot", type=int, default=500)
ap.add_argument("--reps", type=int, default=20)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--out", default="results/e6a")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
H, Gp = registry.get("mt_human"), registry.get("mt_gpt4")
assert H.names == Gp.names
names = np.array(H.names)


def keys(v):
    return pd.Series([f"{q}|{t}|{names[x]}|{names[y]}" for q, t, x, y in zip(v.meta.question_id, v.meta.turn, v.a, v.b)])


kh, kg = keys(H), keys(Gp)
shared = set(kh) & set(kg)
mh, mg = kh.isin(shared).values, kg.isin(shared).values
print(f"human votes {len(H)} on {kh.nunique()} battles; gpt4 votes {len(Gp)} on {kg.nunique()} battles; shared battles {len(shared)}", flush=True)
assert kg[mg].is_unique


def eval_source(v, label, cs, rng, seed):
    d, C, M = v.design()
    inst = flip.Instance(d, C, a.lam, a.adv)
    n = int(C.sum())
    nm = {x: i for i, x in enumerate(v.names)}
    cl = [dict(c, A=nm[c["nameA"]], B=nm[c["nameB"]] if c["nameB"] else -1) for c in cs]
    holds = np.array([claims.make_claim(c).holds(inst.beta0, d.K) for c in cl])
    G = claims.bootstrap_margins(d, M, a.lam, cl, a.boot, np.random.default_rng(seed), inst.beta0)
    g0 = claims.margins(cl, inst.beta0, d.K)
    sd = G.std(0, ddof=1); pb = (G > flip.EPS).mean(0)
    rows = []
    for i, c in enumerate(cl):
        row = dict(source=label, nameA=c["nameA"], nameB=c["nameB"], type=c["type"], k=c["k"], n=n, K=d.K, holds=bool(holds[i]),
                   margin=g0[i], sd_boot=sd[i], z=g0[i] / sd[i], p_boot=pb[i], tie_share=float(C[:, 2].sum() / n))
        if holds[i]:
            r = flip.solve_claim(inst, claims.make_claim(c), relax=True)
            row.update(kstar=r["k"], verified=r["verified"], eps=r["k"] / n, ratio=r["k"] / (row["z"] * np.sqrt(n)) if row["z"] > 0 else np.nan, kfo=r["kfo"])
        rows.append(row)
    return rows


def claim_list(v):
    d, C, _ = v.design()
    b0 = bt.fit(d, *bt.sN(C), a.lam)
    cs = [c for c in claims.claim_set(b0, d.K, all_pairs=True) if c["type"] in ("top1", "pair") or (c["type"] == "topk" and c["k"] == 3)]
    return [dict(c, nameA=v.names[c["A"]], nameB=v.names[c["B"]] if c["B"] >= 0 else "") for c in cs]


allrows, agree = [], []
t0 = time.time()
for variant in ("all", "one_vote"):
    for rep in range(1 if variant == "all" else a.reps):
        rng = np.random.default_rng([a.seed, rep])
        hm = mh.copy()
        if variant == "one_vote":  # one random human vote per battle
            idx = np.where(mh)[0]
            perm = rng.permutation(idx)
            first = pd.Series(perm).groupby(kh.values[perm]).first().values
            hm = np.zeros(len(H), bool); hm[first] = True
        Hs, Gs = H.subset(hm, "mt_human∩gpt4"), Gp.subset(mg, "mt_gpt4∩human")
        cs = claim_list(Hs)
        for src, v in (("human", Hs), ("gpt4", Gs)):
            for r in eval_source(v, src, cs, rng, a.seed + 1 + rep):
                allrows.append(dict(variant=variant, rep=rep, **r, lam=a.lam, adv=a.adv, boot=a.boot, seed=a.seed, rev=meta.rev()))
        # label agreement on shared battles (human majority vs GPT-4, non-tie human majority and non-tie GPT-4 labels)
        hk = pd.DataFrame({"k": kh.values[hm], "w": (Hs.code == 0).astype(float) - (Hs.code == 1)})
        hk = hk.groupby("k").w.sum()
        gk = pd.Series(np.where(Gs.code == 0, 1.0, np.where(Gs.code == 1, -1.0, 0.0)), index=kg.values[mg])
        j = pd.concat([np.sign(hk).rename("h"), gk.rename("g")], axis=1, join="inner")
        nt = (j.h != 0) & (j.g != 0)
        agree.append(dict(variant=variant, rep=rep, battles=len(j), both_decisive=int(nt.sum()), agreement_decisive=float((j.h[nt] == j.g[nt]).mean()),
                          human_tie_share=float((j.h == 0).mean()), gpt4_tie_share=float((j.g == 0).mean())))
        print(variant, rep, f"{time.time()-t0:.0f}s", flush=True)
pd.DataFrame(allrows).to_csv(f"{a.out}/e6a_claims.csv", index=False)
pd.DataFrame(agree).to_csv(f"{a.out}/e6a_agreement.csv", index=False)
print("done", time.time() - t0)
