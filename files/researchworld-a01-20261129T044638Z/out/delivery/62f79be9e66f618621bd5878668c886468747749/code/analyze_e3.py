"""E3: price-vs-B curves (infeasible share, median depth among feasible targets, median breadth) and breadth-depth frontiers C_A(k)
from the E1 files.  Usage: analyze_e3.py E1DIR OUTDIR.  Targets: official ranks 2..30 (own-leader mode).  Frontier values are relative to the free depth
(the B->inf, k->m limit) so that curves of different rules and boards are comparable; absolute values stay in the E1 files."""
import sys, os, glob, re
import numpy as np, pandas as pd
from stats_utils import cluster_boot, family_of

e1dir, outdir = sys.argv[1], sys.argv[2]; os.makedirs(outdir, exist_ok=True)
D = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{e1dir}/e1_*_own.csv"))], ignore_index=True)
D = D[(D.official_rank >= 2) & (D.official_rank <= 30)].copy()
D["family"] = [family_of(b, t) for b, t in zip(D.board, D.target)]
rows = []
for (b, r), d in D.groupby(["board", "rule"]):
    for c in [c for c in d.columns if re.fullmatch(r"depth@[\d.]+", c) and d[c].notna().any()]:
        B = float(c.split("@")[1]); k = d[f"K@{c.split('@')[1]}"]
        feas = np.isfinite(d[c]) & np.isfinite(k)
        x = d[c][feas].values
        row = dict(board=b, rule=r, B_points=B, n=len(d), share_infeasible=float(1 - feas.mean()), K_med=float(np.median(k[feas])) if feas.any() else np.nan,
                   depth_med=float(np.median(x)) if feas.any() else np.nan)
        if feas.sum() > 3: row["depth_lo"], row["depth_hi"] = cluster_boot(x, d.family.values[feas.values], np.median, B=500)[1:]
        rows.append(row)
pd.DataFrame(rows).sort_values(["board", "rule", "B_points"]).to_csv(f"{outdir}/e3_price_vs_B.csv", index=False)
fr = []
for (b, r), d in D.groupby(["board", "rule"]):
    fc = [c for c in d.columns if c.startswith("front@") and d[c].notna().any()]
    if not fc: continue
    m = max(int(c.split("@")[1]) for c in fc)
    for c in fc:
        k = int(c.split("@")[1]); ok = np.isfinite(d[c]) & (d.depth_free > 0.01) & np.isfinite(d.depth_free)
        ratio = (d[c][ok] / d.depth_free[ok]).values
        fr.append(dict(board=b, rule=r, k=k, k_frac=k / m, share_feasible=float(np.isfinite(d[c]).mean()), n=int(ok.sum()),
                       excess_med=float(np.median(ratio)) if ok.any() else np.nan, excess_q25=float(np.quantile(ratio, .25)) if ok.any() else np.nan,
                       excess_q75=float(np.quantile(ratio, .75)) if ok.any() else np.nan, depth_med=float(np.median(d[c][ok])) if ok.any() else np.nan))
pd.DataFrame(fr).sort_values(["board", "rule", "k"]).to_csv(f"{outdir}/e3_frontier.csv", index=False)
F = pd.DataFrame(fr)
print(F[F.board == "helm"].pivot(index="k", columns="rule", values="excess_med").round(2).to_string())
