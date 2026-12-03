"""A5: compact price map, board x rule x cap, top-30 challengers (rank_mean 2..31 by the mean).
   python code/price_map.py -> results/tables/T10_price_map.csv
Caps: top-1 (the leader's score), rel 0.05 (tight), rel 0.2 (generous).  Per cell: feasible share, median and IQR of k/m and of the depth among
feasible targets (breadth and depth statuses 'ok'); a rule that is infeasible for a target has no price there, so read depth next to feasible_share."""
import numpy as np, pandas as pd
from pathlib import Path
R = Path(__file__).parent.parent / "results"
FILES = {"helm57": "grid_helm57_full", "ollfine": "grid_ollfine_N100_full_clean", "ollbbh24": "grid_ollbbh24_N100_full_clean", "oll6raw": "grid_oll6raw_N100_full_clean"}
CAPS = ["('top', 1)", "('rel', 0.05)", "('rel', 0.2)"]; RULES = ["min", "geo", "mean", "quad", "max", "q25", "median", "q75", "borda", "plurality", "condorcet", "copeland"]
rows = []
for b, f in FILES.items():
    g = pd.read_csv(R / f"{f}.csv"); g = g[(g.rank_mean >= 2) & (g.rank_mean <= 31) & g.cap.isin(CAPS)]
    for (cap, rule), h in g.groupby(["cap", "rule"]):
        n = len(h); feas = h.breadth_status == "ok"; ok = h[feas]; kf = ok.breadth / ok.m; dd = ok.depth[ok.depth_status == "ok"]
        q = lambda s: np.nanquantile(s, [.25, .5, .75]) if len(s) else [np.nan] * 3
        rows.append(dict(board=b, m=int(h.m.iloc[0]), cap=cap, rule=rule, n=n, n_limit=int(((h.breadth_status != "ok") & (h.breadth_status != "infeasible")).sum()), feasible_share=feas.mean(),
                         kfrac_q25=q(kf)[0], kfrac_med=q(kf)[1], kfrac_q75=q(kf)[2], depth_q25=q(dd)[0], depth_med=q(dd)[1], depth_q75=q(dd)[2]))
out = pd.DataFrame(rows); out = out.sort_values(["board", "cap", "rule"], key=lambda s: s.map({r: i for i, r in enumerate(RULES)}) if s.name == "rule" else s)
out.to_csv(R / "tables" / "T10_price_map.csv", index=False)
pd.set_option("display.width", 200)
print(out.pivot_table(index=["board", "rule"], columns="cap", values=["feasible_share", "kfrac_med", "depth_med"], observed=True).round(2).to_string())
