"""E6a-ii paired comparison on Arena-55k battles: crowd labels vs the labels of one LLM judge (potsawee/chatbot-arena-llm-judges) on the
*same* 49,938 battles (same models, same prompt clusters; only the label differs).  Run `e6a_arena_prep.py` first.
The claim list is fixed from the crowd fit on these battles (top-1, top-k k in 3,5,10, adjacent pairs i<=9, --pairs random pairs drawn with a
seed independent of the source), so every source evaluates the identical claims; a claim is solved only when it holds on that source's own fit
(`holds`; the share of pair claims that hold is the direction agreement of the two fits).  z, p_boot: cluster (prompt) bootstrap, B=--boot with the
same bootstrap seed for every source; k*: best verified witness (`solve_claim`, relaxation included).
Writes <--out>/<source>__<adv>.csv; source is `crowd` or a judge name."""
import argparse, os, time
import numpy as np, pandas as pd
from fliplib import bt, flip, claims, data, meta

ap = argparse.ArgumentParser()
ap.add_argument("--source", required=True)
ap.add_argument("--adv", default="remove")
ap.add_argument("--lam", type=float, default=0.1)
ap.add_argument("--boot", type=int, default=200)
ap.add_argument("--pairs", type=int, default=300)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--notie", action="store_true", help="tie-handled variant: keep only the battles on which the crowd and all 17 judges give a decision (no tie in any label set); the cell counts then carry no tie cell for any source")
ap.add_argument("--out", default=None)
a = ap.parse_args()
a.out = a.out or ("results/e6a_arena_notie" if a.notie else "results/e6a_arena")
os.makedirs(a.out, exist_ok=True)
df = pd.read_parquet(os.path.join(os.environ.get("FLIP_CACHE", "votes_cache"), "arena55k_judges.parquet"))
if a.notie:
    lab = [c for c in df.columns if c not in ("id", "model_a", "model_b", "cluster")]
    df = df[(df[lab] != 2).all(axis=1)].reset_index(drop=True)
    print("no-tie battles:", len(df))
names = sorted(set(df.model_a) | set(df.model_b))
ix = {m: i for i, m in enumerate(names)}


def votes(col):
    return data.Votes(names, df.model_a.map(ix), df.model_b.map(ix), df[col].values, cluster=df.cluster.values, label=f"arena55k_judge[{col}]")


# claim list from the crowd fit (identical for every source)
vc = votes("crowd")
dc, Cc, _ = vc.design()
b0 = bt.fit(dc, *bt.sN(Cc), a.lam)
cs = [c for c in claims.claim_set(b0, dc.K, all_pairs=True) if c["type"] != "pair"]
allp = [c for c in claims.claim_set(b0, dc.K, all_pairs=True) if c["type"] == "pair"]
sel = np.random.default_rng(12345).choice(len(allp), a.pairs, replace=False)
cs += [allp[i] for i in sorted(sel)]
cs = [dict(c, nameA=names[c["A"]], nameB=names[c["B"]] if c["B"] >= 0 else "") for c in cs]

v = vc if a.source == "crowd" else votes(a.source)
d, C, M = v.design()
assert d.K == dc.K
inst = flip.Instance(d, C, a.lam, a.adv)
n = int(C.sum())
holds = np.array([claims.make_claim(c).holds(inst.beta0, d.K) for c in cs])
G = claims.bootstrap_margins(d, M, a.lam, cs, a.boot, np.random.default_rng(a.seed + 1), inst.beta0)
g0 = claims.margins(cs, inst.beta0, d.K)
sd = G.std(0, ddof=1)
pb = (G > flip.EPS).mean(0)
rows, t0 = [], time.time()
for i, c in enumerate(cs):
    row = dict(source=a.source, nameA=c["nameA"], nameB=c["nameB"], type=c["type"], k=c["k"], rankA_crowd=c["rankA"], rankB_crowd=c["rankB"],
               n=n, K=d.K, holds=bool(holds[i]), margin=g0[i], sd_boot=sd[i], z=g0[i] / sd[i], p_boot=pb[i],
               tie_share=float(C[:, 2].sum() / n), adv=a.adv, lam=a.lam, boot=a.boot, seed=a.seed, rev=meta.rev(), snapshot=meta.snapshot(C))
    if holds[i]:
        r = flip.solve_claim(inst, claims.make_claim(c), relax=True)
        row.update(kstar=r["k"], verified=r["verified"], eps=r["k"] / n, ratio=r["k"] / (row["z"] * np.sqrt(n)) if row["z"] > 0 else np.nan, kfo=r["kfo"])
    rows.append(row)
    if (i + 1) % 50 == 0:
        print(a.source, i + 1, len(cs), f"{time.time()-t0:.0f}s", flush=True)
pd.DataFrame(rows).to_csv(f"{a.out}/{a.source}__{a.adv}.csv", index=False)
print("done", time.time() - t0, "holds", int(holds.sum()), "of", len(cs))
