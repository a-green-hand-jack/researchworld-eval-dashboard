"""E3/E6/T5: robustness grid of the verdict (cap family x currency), reachable share R_f(B) and per-target headline matrix.
Usage: analyze_robustness.py RAWFILE OUTPREFIX"""
import sys, os, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze_main as A

raw, outp = sys.argv[1], sys.argv[2]
df = pd.read_csv(raw); LD = A.current_leader_flags(df)
grid, reach = [], []
for cap in sorted(df.cap.unique()):
    for cur in ["raw", "sd"]:
        col = "points" if cur == "raw" else "sdcost"
        C = A.cost_matrix(df, cap=cap, cur=cur, col=col)
        s, rho = A.verdict_stats(C, leaders=LD)
        row = dict(board=df.board.iloc[0], variant=df.variant.iloc[0], cap=cap, currency=cur, **{k: v for k, v in s.items() if k != "cheapest"},
                   verdict=A.decide(s), n_infeasible_cells=int(C.isna().sum().sum()), n_cells=int(C.size))
        grid.append(row)
        top = np.nanmax(C.values[np.isfinite(C.values)]) if np.isfinite(C.values).any() else 1
        Bs = np.unique(np.round(np.concatenate([[0, 0.5, 1, 2, 5, 10, 20, 30, 50, 100], np.linspace(0, top, 25)]), 3))
        for r in C.columns:
            x = C[r].values
            for Bv in Bs:
                reach.append(dict(board=df.board.iloc[0], cap=cap, currency=cur, rule=r, budget=Bv, share_reaching_first=float(np.mean(x <= Bv)), count=int(np.sum(x <= Bv))))
pd.DataFrame(grid).to_csv(outp + "_robustness.csv", index=False)
pd.DataFrame(reach).to_csv(outp + "_reachable.csv", index=False)
H = A.cost_matrix(df, cap="B", cur="raw"); H.insert(0, "rank_official", [int(df[df.target == t].rank_official.iloc[0]) for t in H.index])
H.to_csv(outp + "_headline_matrix.csv")
print(pd.DataFrame(grid).round(3).to_string())
