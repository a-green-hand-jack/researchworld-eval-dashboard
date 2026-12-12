"""E5 summaries: how far do naive developers fall from the exact optimum?  Usage: analyze_e5.py E5DIR E1DIR OUTDIR
Per board, rule and cap (10 points / free): feasible share of each strategy (exact, greedy, hardest-first, random), and over the targets where the exact optimum is
feasible and the strategy reaches first: median ratio K_strategy / K_exact and depth_strategy / depth_exact (cluster bootstrap CI over families), plus the free
uniform-boost depth ratio (E1 `depth_uniform`).  Targets already first (K_exact = 0) are dropped."""
import sys, os, glob, math
import numpy as np, pandas as pd
from stats_utils import cluster_boot, family_of
e5dir, e1dir, out = sys.argv[1:4]; os.makedirs(out, exist_ok=True)
rows = []
for f in sorted(glob.glob(f"{e5dir}/e5_*.csv")):
    D = pd.read_csv(f); board = D.board.iloc[0]
    D["fam"] = [family_of(board, m) for m in D.target]
    for (rule, B), g in D.groupby(["rule", "B"]):
        g = g[(g.K_exact > 0)]
        ex = g[np.isfinite(g.K_exact)]
        r = dict(board=board, rule=rule, B=B, n_targets=len(g), feasible_exact=len(ex) / max(len(g), 1))
        for s in ["greedy", "hardest", "random"]:
            okk = ex[np.isfinite(ex[f"K_{s}"])]
            r[f"feasible_{s}"] = len(okk) / max(len(ex), 1); r[f"n_paired_{s}"] = len(okk)
            if len(okk) >= 3:
                kr = (okk[f"K_{s}"] / okk.K_exact).values; dr = (okk[f"depth_{s}"] / okk.depth_exact.replace(0, np.nan)).values
                for nm, v in [("K_ratio", kr), ("depth_ratio", dr)]:
                    v = np.asarray(v, float); m = np.isfinite(v)
                    if m.sum() >= 3:
                        c = cluster_boot(v[m], okk.fam.values[m], stat=np.median)
                        r[f"{s}_{nm}_med"], r[f"{s}_{nm}_lo"], r[f"{s}_{nm}_hi"] = c if len(c) == 3 else (np.median(v[m]), np.nan, np.nan)
        if "depth_greedy_opt" in ex:
            okk = ex[np.isfinite(ex.K_greedy)]
            if len(okk) >= 3: r["greedy_depth_with_best_amounts_ratio_med"] = float(np.nanmedian(okk.depth_greedy_opt / okk.depth_exact.replace(0, np.nan)))
        rows.append(r)
R = pd.DataFrame(rows); R.to_csv(f"{out}/e5_strategies.csv", index=False)
# uniform boost vs optimal depth (free caps), from E1
U = []
for f in sorted(glob.glob(f"{e1dir}/e1_*_own.csv")):
    d = pd.read_csv(f); d = d[(d.official_rank >= 2) & (d.official_rank <= 30)]
    d = d[np.isfinite(d.depth_free) & np.isfinite(d.depth_uniform) & (d.depth_free > 0)]
    if len(d) < 3: continue
    d["fam"] = [family_of(d.board.iloc[0], m) for m in d.target]
    c = cluster_boot((d.depth_uniform / d.depth_free).values, d.fam.values, stat=np.median)
    U.append(dict(board=d.board.iloc[0], rule=d.rule.iloc[0], n=len(d), uniform_over_optimal_med=c[0], lo=c[1], hi=c[2]))
pd.DataFrame(U).to_csv(f"{out}/e5_uniform_multiplier.csv", index=False)
with pd.option_context("display.width", 250, "display.max_columns", 40):
    print(R.round(2).to_string()); print(pd.DataFrame(U).round(2).to_string())
