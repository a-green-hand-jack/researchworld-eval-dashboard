"""Replace the geometric-mean rows of results/frontier_<board>.csv by those of results/frontier_<board>_geo.csv (rerun after the fix of the threshold scale
in invest_ext.depth_atmost_k; see log_test_ext.txt), check C(k) is non-increasing in k, and print the status counts.
   python code/merge_frontier.py <board>..."""
import sys, numpy as np, pandas as pd
from pathlib import Path
R = Path(__file__).parent.parent / "results"
for b in sys.argv[1:]:
    a = pd.read_csv(R / f"frontier_{b}.csv"); g = pd.read_csv(R / f"frontier_{b}_geo.csv")
    a = pd.concat([a[a.rule != "geo"], g], ignore_index=True)
    a = a.sort_values(["cap", "rank_mean", "rule", "k"], kind="stable", key=lambda s: s.map({r: i for i, r in enumerate(a[s.name].unique())}) if s.name == "rule" else s)
    # C(k) is non-increasing (a plan with k-1 tasks is feasible for k): a larger value at k than at k-1 is MILP gap noise (mip_rel_gap 1e-6); take the running minimum
    bad = 0; a["depth_milp"] = a.depth
    for _, h in a.groupby(["cap", "rank_mean", "rule"]):
        h = h[h.status == "ok"].sort_values("k"); v = h.depth.values
        if len(v) > 1 and np.any(np.diff(v) > 1e-4 * (1 + np.abs(v[:-1]))): bad += 1       # beyond the 1e-4 relative gap: a real violation
        a.loc[h.index, "depth"] = np.minimum.accumulate(v)
    a.to_csv(R / f"frontier_{b}.csv", index=False)
    print(b, len(a), a.status.value_counts().to_dict(), "curves non-monotone beyond 1e-4 relative:", bad, "| rows lowered by the running minimum:", int((a.depth < a.depth_milp - 1e-12).sum()))
