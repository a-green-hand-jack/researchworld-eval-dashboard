"""E1b: what the MMLU-subject block is worth on olb_all62 (57 MMLU subjects + ARC, HellaSwag, TruthfulQA, Winogrande, GSM8K), LOFO, same 300 test rows in all variants.
variants (candidates -> targets):
  nosub    {arc, hellaswag, truthfulqa}                   -> {winogrande, gsm8k}      (cross-benchmark, no subject)
  withsub  {57 subjects, arc, hellaswag, truthfulqa}      -> {winogrande, gsm8k}      (does the subject block add to the cross-benchmark prediction?)
  sub2rest {57 subjects}                                  -> {arc, hellaswag, truthfulqa, winogrande, gsm8k}   (subjects only, to the five other benchmarks)
  rest2sub {five other benchmarks}                        -> {57 subjects}            (within-MMLU targets from non-MMLU candidates)
Skill (vs the history-mean predictor), family-cluster paired bootstrap CIs; contrasts withsub - nosub (same targets, same rows) and design - random per variant.
Output results/tables/e1b.csv, e1b_contrast.csv.     python3 src/analyze_e1b.py [--B 2000]"""
import argparse, os, sys
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze import load, Boot, ci
ap = argparse.ArgumentParser(); ap.add_argument("--B", type=int, default=2000); a = ap.parse_args()
V = ["nosub", "withsub", "sub2rest", "rest2sub"]
SELS = ["random", "practitioner", "D", "A", "Aout", "greedy_reg", "kmedoids", "pivqr", "high_var"]
rows, con = [], []
boots = {}
for v in V:
    p = f"results/raw/olb_all62__lofo__z_E1b_{v}.records.parquet"
    if not os.path.exists(p):
        continue
    g = load(p)
    g = g[g.sel.isin(SELS) & g.imp.isin(["fa", "mean"])]
    boots[v] = Boot(g, a.B)
    bt = boots[v]
    for sel in sorted(set(g.sel)):
        for k in sorted(set(g.k)):
            s = bt.skill((sel, "fa", k))
            if s is None:
                continue
            lo, hi = ci(s[1])
            d = bt.diff((sel, "fa", k), ("random", "fa", k)) if sel != "random" else None
            rows.append(dict(board="olb_all62", variant=v, sel=sel, imp="fa", k=k, skill=s[0], lo=lo, hi=hi,
                             vs_random=d[0] if d else None, vs_random_lo=ci(d[1])[0] if d else None, vs_random_hi=ci(d[1])[1] if d else None,
                             n_rows=g.row.nunique(), n_fam=bt.F))
if "nosub" in boots and "withsub" in boots:
    b0, b1 = boots["nosub"], boots["withsub"]
    b1.W, b1.fams, b1.F = b0.W, b0.fams, b0.F
    fi = {f: i for i, f in enumerate(b0.fams)}
    b1.tab = b1.g.assign(fi=b1.g.fam.map(fi)).groupby(["sel", "imp", "k", "fi"])[["sse", "sse0", "nt", "nat_sse"]].sum()
    b1.cache = {}
    for sel in ["random", "D", "Aout", "greedy_reg"]:
        for k in sorted(set(b0.g.k)):
            x, y = b0.skill((sel, "fa", k)), b1.skill((sel, "fa", k))
            if x is None or y is None:
                continue
            con.append(dict(board="olb_all62", contrast="withsub_minus_nosub", sel=sel, k=k, diff=y[0] - x[0], lo=ci(y[1] - x[1])[0], hi=ci(y[1] - x[1])[1], n_fam=b0.F))
pd.DataFrame(rows).to_csv("results/tables/e1b.csv", index=False)
pd.DataFrame(con).to_csv("results/tables/e1b_contrast.csv", index=False)
print(len(rows), len(con))
