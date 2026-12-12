"""Design controls. usage: run_controls.py CONTROL OUT.csv [R]
  label    : MT-Bench label-source contrast on identical items: human (all votes), gpt4, gpt4 restricted to items with human votes,
             human restricted to items in the gpt4 set, human with ONE random vote per item (R draws)
  mt_sub   : MT-Bench human randomly subsampled to N=1367 votes (R draws)   [match to arena_mapped6]
  ar_map6  : Arena-55k restricted to the 6 models that mirror the MT-Bench set (full: N=1367)
  ar_best6 : Arena-55k restricted to the 6 best-connected models, subsampled to N=3355 and N=1367 (R draws each)
All: all 15 pairs, families remove / flip_pooled, vote unit, exact-verified k (same pipeline as run_claims)."""
import sys
import numpy as np, pandas as pd
from lbstab import data, bt, attacks as A
import run_claims as rc

MT6 = ["gpt-4-0314", "claude-1", "gpt-3.5-turbo-0314", "vicuna-13b", "alpaca-13b", "llama-13b"]
BEST6 = ["claude-1", "claude-2.1", "gpt-3.5-turbo-0613", "gpt-4-0314", "gpt-4-0613", "gpt-4-1106-preview"]


def table(V, label, extra):
    at = A.Attacker(V)
    rc.G.update(name=label, V=V, at=at, Bv=None, Bc=None)
    rows = []
    for ci, cl in enumerate(rc.claim_list(V, at.beta_hat, "all")):
        for r in rc.one((ci, cl, ["remove", "flip_pooled"], 0, ["vote"], 0)):
            r.update(extra); rows.append(r)
    return rows


ctrl, out = sys.argv[1], sys.argv[2]
R = int(sys.argv[3]) if len(sys.argv) > 3 else 100
rows = []
if ctrl == "label":
    H, G = data.mtbench("human"), data.mtbench("gpt4")
    hk, gk = data.mtbench_items("human"), data.mtbench_items("gpt4")
    gset, hset = set(gk), set(hk)
    rows += table(H, "human_all", dict(variant="human_all", draw=0))
    rows += table(G, "gpt4_all", dict(variant="gpt4_all", draw=0))
    rows += table(G.subset([n for n, k in enumerate(gk) if k in hset]), "gpt4_on_human_items", dict(variant="gpt4_on_human_items", draw=0))
    rows += table(H.subset([n for n, k in enumerate(hk) if k in gset]), "human_on_gpt4_items", dict(variant="human_on_gpt4_items", draw=0))
    byitem = {}
    for n, k in enumerate(hk): byitem.setdefault(k, []).append(n)
    for d in range(R):
        rng = np.random.default_rng(rc.SEED + 500 + d)
        idx = [rng.choice(v) for v in byitem.values()]
        rows += table(H.subset(idx), "human_one_per_item", dict(variant="human_one_per_item", draw=d))
        print("draw", d, flush=True)
elif ctrl == "mt_sub":
    H = data.mtbench("human")
    for d in range(R):
        rng = np.random.default_rng(rc.SEED + 600 + d)
        rows += table(H.subset(rng.choice(H.N, 1367, replace=False)), "mtbench_human_N1367", dict(variant="mtbench_human_N1367", draw=d))
        print("draw", d, flush=True)
elif ctrl == "ar_map6":
    rows += table(data.arena55k(models=MT6), "arena_mapped6", dict(variant="arena_mapped6", draw=0))
elif ctrl == "ar_best6":
    A6 = data.arena55k(models=BEST6)
    for Nn in (3355, 1367):
        for d in range(R):
            rng = np.random.default_rng(rc.SEED + 700 + d)
            rows += table(A6.subset(rng.choice(A6.N, Nn, replace=False)), f"arena_best6_N{Nn}", dict(variant=f"arena_best6_N{Nn}", draw=d))
            print(Nn, d, flush=True)
pd.DataFrame(rows).to_csv(out, index=False)
