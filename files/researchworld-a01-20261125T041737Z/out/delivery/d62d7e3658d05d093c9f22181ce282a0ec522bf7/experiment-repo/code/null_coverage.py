"""Coverage of the observed ratio R_t = CFP_Borda / CFP_mean by the two null bands (results/ratio.csv, results/ratio_null.csv -> results/null_coverage.csv).
Targets: mean-rank 2..20, field = all, points and z. For each null (colperm, factor) the band is the 2.5-97.5 percent band of R in the equal-count pi/g bin
(8 bins pooled over null replicates and targets) that contains the target's pi/g. A target whose pi/g lies outside the range of the bins (below the first lower edge or at/above the
last upper edge) is assigned to the nearest end bin and counted in n_outside_range; bins skipped for n < 5 are bridged by the nearest remaining bin. Counts: below (R < lo), inside (lo <= R <= hi), above (R > hi).
Targets with R undefined (CFP_mean = 0, or CFP undefined) are not counted: n_undefined. Usage: null_coverage.py"""
import os, json, subprocess, numpy as np, pandas as pd
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")
rt = pd.read_csv(os.path.join(R, "ratio.csv"), na_values="NA"); nl = pd.read_csv(os.path.join(R, "ratio_null.csv"), na_values="NA")
rt = rt[(rt.field == "all") & (rt.rank0 >= 2) & (rt.rank0 <= 20)]
rows = []
for (lb, unit), g in rt.groupby(["leaderboard", "unit"]):
    und = int((~np.isfinite(g.R) | ~np.isfinite(g.pi_over_g)).sum()); g = g[np.isfinite(g.R) & np.isfinite(g.pi_over_g)]
    for null in ("colperm", "factor"):
        b = nl[(nl.leaderboard == lb) & (nl.unit == unit) & (nl["null"] == null)].sort_values("x_lo").reset_index(drop=True)
        below = inside = above = outside = 0; ob = oi = oa = 0
        for _, r in g.iterrows():
            x = r.pi_over_g; k = b[(b.x_lo <= x) & (x < b.x_hi)]
            out = False
            if len(k) == 0:
                out = bool(x < b.x_lo.min() or x >= b.x_hi.max())
                d = np.where(x < b.x_lo, b.x_lo - x, np.where(x >= b.x_hi, x - b.x_hi, 0)); k = b.iloc[[int(np.argmin(d))]]
            lo, hi = float(k.lo.iloc[0]), float(k.hi.iloc[0])
            c = -1 if r.R < lo else (1 if r.R > hi else 0)
            below += c < 0; above += c > 0; inside += c == 0; outside += out
            if not out: ob += c < 0; oa += c > 0; oi += c == 0
        rows.append(dict(leaderboard=lb, unit=unit, null=null, n_targets=len(g), below=int(below), inside=int(inside), above=int(above), n_outside_range=int(outside),
                         below_in_range=int(ob), inside_in_range=int(oi), above_in_range=int(oa), n_undefined=und))
out = pd.DataFrame(rows); out.to_csv(os.path.join(R, "null_coverage.csv"), index=False); print(out.to_string())
m = json.load(open(os.path.join(R, "ratio_null.meta.json")))
m.update(generator="code/null_coverage.py", generator_commit=subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=R).stdout.strip(), note=__doc__.split("Usage")[0].strip())
json.dump(m, open(os.path.join(R, "null_coverage.meta.json"), "w"), indent=1)
