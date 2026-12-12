"""R5 unit robustness.  Usage: analyze_r5.py R5DIR OUTDIR.  For every board and unit: median free depth and B* per rule (with cluster-bootstrap CI over families),
the rule ordering by median depth, Kendall tau of the per-target price ordering between units (per rule), and sign agreement of the paired
(rule vs mean) comparisons across units."""
import sys, os, glob, itertools
import numpy as np, pandas as pd
from scipy.stats import kendalltau
from stats_utils import cluster_boot, family_of

r5dir, outdir = sys.argv[1], sys.argv[2]; os.makedirs(outdir, exist_ok=True)
D = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{r5dir}/r5_*.csv"))], ignore_index=True)
D["family"] = [family_of(b, t) for b, t in zip(D.board, D.target)]
UNITS = ["points", "sigma", "headroom", "points_g2"]
rows = []
for (b, u, r), d in D.groupby(["board", "unit", "rule"]):
    x = d.depth.values.astype(float); ok = np.isfinite(x)
    e, lo, hi = cluster_boot(x[ok], d.family.values[ok], np.median, B=1000) if ok.sum() > 2 else (np.nan,) * 3
    bs = d.Bstar.values.astype(float); okb = np.isfinite(bs)
    rows.append(dict(board=b, unit=u, rule=r, n=len(d), depth_med=e, depth_lo=lo, depth_hi=hi, Bstar_med=float(np.median(bs[okb])) if okb.any() else np.nan))
T = pd.DataFrame(rows); T.to_csv(f"{outdir}/r5_medians.csv", index=False)
# ordering of rules by median depth per (board, unit)
O = T.pivot_table(index=["board", "rule"], columns="unit", values="depth_med")[UNITS].groupby(level=0).rank()
O.to_csv(f"{outdir}/r5_rule_ranks.csv")
agree = []
for b, d in D.groupby("board"):
    W = {u: d[d.unit == u].pivot_table(index="target", columns="rule", values="depth", aggfunc="first") for u in UNITS}
    for r in W["points"].columns:
        if r == "mean": continue
        sgn = {u: np.sign(np.log(W[u]["mean"] / W[u][r])) for u in UNITS}      # +1: rule cheaper than mean
        for u in UNITS[1:]:
            ok = np.isfinite(W["points"][r]) & np.isfinite(W[u][r])
            tau = kendalltau(W["points"][r][ok], W[u][r][ok])[0]
            agree.append(dict(board=b, rule=r, unit=u, tau_vs_points=tau, share_rule_cheaper_than_mean_points=float((sgn["points"] > 0).mean()),
                              share_rule_cheaper_than_mean_unit=float((sgn[u] > 0).mean()), sign_agreement=float((sgn["points"] == sgn[u]).mean())))
A = pd.DataFrame(agree); A.to_csv(f"{outdir}/r5_agreement.csv", index=False)
pd.set_option("display.width", 250)
print(O.round(1).unstack(0).to_string()); print(A.round(2).to_string())
