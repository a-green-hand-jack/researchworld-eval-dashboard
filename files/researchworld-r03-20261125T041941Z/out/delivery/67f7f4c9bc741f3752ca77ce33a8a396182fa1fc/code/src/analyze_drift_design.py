"""Drift-aware design (Brief rev. 4, P1 / item 5): A-greedy with the K-term penalty (Aout_drift) vs plain Aout on the temporal and window splits.
tau2 doses 0.01, 0.03, 0.1 (z units; the window-pair estimates are tau2_ls 0.0106 / 0.0172 on mteb_eng / mteb_wide for B2, 0 to 0.004 on OLB).
skill = 1 - SSE/SSE0 pooled over test rows; contrast Aout_drift - Aout by the family-cluster paired bootstrap.  Output results/tables/drift_design.csv.
python3 src/analyze_drift_design.py [--B 2000]
"""
import argparse, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze import load, Boot

ap = argparse.ArgumentParser(); ap.add_argument("--B", type=int, default=2000); a = ap.parse_args()
RAW = "results/raw"
CASES = [("mteb_eng", "temporal", "z"), ("mteb_wide", "temporal", "z"), ("olb_all62", "temporal", "z"), ("mteb_eng", "window", "z_w50"), ("mteb_wide", "window", "z_w50")]
rows = []
for board, split, base in CASES:
    pb = f"{RAW}/{board}__{split}__{base}.records.parquet"
    gb = load(pb); gb = gb[gb.sel == "Aout"]
    for tau in ["0.01", "0.03", "0.1"]:
        p = f"{RAW}/{board}__{split}__z_dd{tau}.records.parquet"
        if not os.path.exists(p):
            continue
        g = load(p)
        bt = Boot(pd.concat([gb, g[g.sel == "Aout_drift"]]), a.B, seed=1)
        for imp in ["fa", "ens"]:
            for k in [3, 5, 10]:
                s0, s1 = bt.skill(("Aout", imp, k)), bt.skill(("Aout_drift", imp, k))
                if s0 is None or s1 is None:
                    continue
                v = bt.diff(("Aout_drift", imp, k), ("Aout", imp, k))
                rows.append(dict(board=board, split=split, tau2=float(tau), imp=imp, k=k, skill_Aout=s0[0], skill_Aout_drift=s1[0], diff=v[0],
                                 diff_lo=np.percentile(v[1], 2.5), diff_hi=np.percentile(v[1], 97.5), n_fam=bt.F))
T = pd.DataFrame(rows); T.to_csv("results/tables/drift_design.csv", index=False)
pd.set_option("display.width", 200)
print(T.round(3).to_string())
