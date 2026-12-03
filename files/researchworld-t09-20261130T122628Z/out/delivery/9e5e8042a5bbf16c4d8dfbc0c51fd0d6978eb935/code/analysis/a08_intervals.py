"""C8 / PREREG 'Intervals': coverage of four 95% intervals against the bias-to-SE ratio |bias| / SD (E8; R = 200 replicates per cell, so one coverage has MC SE ~ 1.5 points).
Expectation fixed before the run: coverage near 95% when the model is right; below ~0.9 once |bias|/SE >= 1."""
from common import *

d = add_gid(load("e08"))
METHODS = {"HC1 sandwich": "se_hc", "cluster-robust": "se_cl", "unit bootstrap": "boot_u", "cluster bootstrap": "boot_c"}
d["ratio"] = d.bias.abs() / d.sd
bins = [0, .25, .5, 1, 2, np.inf]
d["bin"] = pd.cut(d.ratio, bins, right=False, labels=["<0.25", "0.25-0.5", "0.5-1", "1-2", ">=2"])
out = dict(n_rows=len(d), n_cells=int(d.cell.nunique()), R=int(d.R.max()), estimators=sorted(d.estimator.unique().tolist()))
rows = []
for m, k in METHODS.items():
    for b, g in d.groupby("bin", observed=True):
        med, lo, hi = boot_ci(g["cover_" + k].values, g.gid.values, np.mean, B=1000)
        rows.append(dict(method=m, bin=str(b), n=len(g), mean_cover=med, lo=lo, hi=hi, mean_width=float(g["width_" + k].mean()),
                         share_ge_0p92=float((g["cover_" + k] >= .92).mean()), share_lt_0p9=float((g["cover_" + k] < .9).mean())))
tab = pd.DataFrame(rows)
tab.to_csv(os.path.join(OUT, "e08_coverage_by_bias_ratio.csv"), index=False)
out["coverage_by_bias_ratio"] = rows
# the two readings of the expectation, pooled
v = {}
for m, k in METHODS.items():
    lowb, highb = d[d.ratio < .25], d[d.ratio >= 1]
    a = boot_ci(lowb["cover_" + k].values, lowb.gid.values, np.mean, B=1000)
    b = boot_ci(highb["cover_" + k].values, highb.gid.values, np.mean, B=1000)
    v[m] = dict(low_bias=dict(mean=a[0], ci=[a[1], a[2]], n=len(lowb)), high_bias=dict(mean=b[0], ci=[b[1], b[2]], n=len(highb)),
                near95_when_unbiased=bool(a[1] >= .92 and a[2] <= .98), below_0p9_when_ratio_ge_1=bool(b[2] < .9))
out["expectation"] = v
# by estimator / dependence / design among low-bias cells, and coverage deficit versus rho
sub = d[d.ratio < .25]
out["low_bias_by"] = {c: {str(k): {m: float(g["cover_" + kk].mean()) for m, kk in METHODS.items()} for k, g in sub.groupby(c, dropna=False)}
                      for c in ("design_type", "rho", "estimator", "graph_kind")}
out["all_by_rho_design"] = {f"rho={r}|{t}": {m: float(g["cover_" + kk].mean()) for m, kk in METHODS.items()} for (r, t), g in d.groupby(["rho", "design_type"])}
out["width_ratio_boot_over_hc"] = float((d.width_boot_u / d.width_se_hc).median())
save("c8_intervals.json", out)
print(tab.round(3).to_string()); print(json.dumps({k: out[k] for k in ("expectation", "low_bias_by", "all_by_rho_design", "width_ratio_boot_over_hc")}, indent=1, default=float))
