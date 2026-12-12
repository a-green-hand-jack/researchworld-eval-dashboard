"""Robustness to the factor rank (design choice): skill of the factor-model imputer with the design selectors for a fixed rank r in {2,4,8,16}
vs the cross-validated rank (main run), mteb_eng LOFO.  Family-cluster bootstrap CIs; also design-vs-random gap per rank.
Output results/tables/rank_sweep.csv.     python3 src/analyze_rank_sweep.py [--B 1000]"""
import argparse, glob, os, re, sys
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze import load, Boot, ci
ap = argparse.ArgumentParser(); ap.add_argument("--B", type=int, default=1000); a = ap.parse_args()
rows = []
for p in sorted(glob.glob("results/raw/*__lofo__z_r[0-9]*.records.parquet")) + ["results/raw/mteb_eng__lofo__z.records.parquet"]:
    b = os.path.basename(p).split("__")
    tag = b[2].replace(".records.parquet", "")
    rk = int(tag[3:]) if tag.startswith("z_r") else -1       # -1 = cross-validated rank of the main run
    g = load(p)
    bt = Boot(g[g.imp.isin(["fa", "fa1"]) & g.sel.isin(["random", "D", "A", "Aout", "practitioner"])], a.B)
    for k in sorted(set(g.k)):
        for sel in ["random", "D", "A", "Aout", "practitioner"]:
            for imp in ["fa"]:
                s = bt.skill((sel, imp, k))
                if s is None:
                    continue
                d = bt.diff((sel, imp, k), ("random", imp, k)) if sel != "random" else None
                rows.append(dict(board=b[0], rank=rk, sel=sel, k=k, skill=s[0], lo=ci(s[1])[0], hi=ci(s[1])[1],
                                 vs_random=d[0] if d else None, vs_random_lo=ci(d[1])[0] if d else None, vs_random_hi=ci(d[1])[1] if d else None, n_fam=bt.F))
pd.DataFrame(rows).to_csv("results/tables/rank_sweep.csv", index=False)
print(len(rows))
