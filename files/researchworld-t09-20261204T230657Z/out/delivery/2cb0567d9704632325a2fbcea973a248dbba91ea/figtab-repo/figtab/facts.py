"""Recomputes, from the result files, the facts the figures' captions must keep true (printed; figures/README.md quotes them),
and checks that nothing falls outside an axis range. usage: facts.py"""
import numpy as np
import pandas as pd, pandas as pd
import data

df = data.core()
FM = ["frac", "count", "both", "count_dm"]
nl = df[(df.block == "null") & df.est.isin(FM)].copy()
nl["ratio"] = nl.sd ** 2 / nl.th_var_iid
print("Fig2A cells", len(nl), "outside SD axis (0.015-1):", int(((np.sqrt(nl.th_var_iid) < .015) | (np.sqrt(nl.th_var_iid) > 1) | (nl.sd < .015) | (nl.sd > 1)).sum()))
print("Fig2B ratio range per feature map:", nl.groupby("est").ratio.agg(["min", "median", "max"]).round(3).to_dict("index"), "| outside .9-1.15:", int(((nl.ratio < .9) | (nl.ratio > 1.15)).sum()))
print("   graph-mean ratio, median over graphs, per map:", nl.groupby(["est", "graph"]).ratio.mean().groupby("est").median().round(3).to_dict())
ht = df[(df.block == "het") & df.est.isin(["frac", "count"])].copy()
ht["ratio"] = ht.sd ** 2 / ht.th_var_sw
g = ht.assign(dn=ht.dbar / ht.n).groupby(["graph", "est", "dn"]).ratio.mean().reset_index()
print("Fig2C ratio (sigma=0) range per map:", g.groupby("est").ratio.agg(["min", "median", "max"]).round(2).to_dict("index"), "| outside x .0012-.07:", int(((g.dn < .0012) | (g.dn > .07)).sum()), "outside y .78-2.1:", int(((g.ratio < .78) | (g.ratio > 2.1)).sum()), "| max",
      g.sort_values("ratio").tail(2)[["graph", "est", "ratio"]].values.tolist())
FM3 = ["frac", "frac_int", "frac_quad", "frac_deg", "count", "count_deg", "count_dm", "both"]
m = df[df.th_bias.notna() & df.block.isin(["main", "psweep"]) & (df.sigma > 0) & df.est.isin(FM3)].copy()
m["z"] = (m.bias - m.th_bias) / m.se_bias
print("Fig3 cells", len(m), "| frac |z|>3:", round((m.z.abs() > 3).mean() * 100, 1), "% | by map:", (m.assign(a=m.z.abs() > 3).groupby("est").a.mean() * 100).round(1).to_dict(), "| |z|>6 clipped:", int((m.z.abs() > 6).sum()),
      "| outside bias axis (+-7.5):", int(((m.th_bias.abs() > 7.5) | (m.bias.abs() > 7.5)).sum()), "| max |exact bias| by map:", m.groupby("est").th_bias.apply(lambda s: s.abs().max()).round(2).to_dict())
s = df[(df.block == "main") & (df.mech == "sat") & (df.p == 0.5) & (df.sigma > 0) & df.est.isin(FM + ["dm"]) & df.graph.isin(["er", "ba"])]
print("Fig4 points", len(s), "| bias<0.01:", int((s.bias.abs() < .01).sum()), "| outside sd axis (.03-2.5):", int(((s.sd < .03) | (s.sd > 2.5)).sum()), "| outside bias axis (<=10):", int((s.bias.abs() > 10).sum()))
orc = pd.concat([data.read("oracle_er"), data.read("oracle_ba")], ignore_index=True)
orc = orc[(orc.mech == "sat") & (orc.p == 0.5) & (orc.sigma > 0) & orc.est.isin(["oracle", "oracle_deg"])]
print("Fig4 oracle (flat: oracle, degree-dep: oracle_deg) |bias| <0.01 drawn at the floor:", int((orc[((orc.beta_deg == 0) & (orc.est == "oracle")) | ((orc.beta_deg == .5) & (orc.est == "oracle_deg"))].bias.abs() < .01).sum()), "of 24 | max SD", round(orc.sd.max(), 2), "| oracle SD vs fraction SD at d=160, ER flat:", round(orc[(orc.graph == "er") & (orc.est == "oracle") & (orc.beta_deg == 0)].sd.max(), 2), "vs", round(s[(s.graph == "er") & (s.est == "frac") & (s.beta_deg == 0)].sd.max(), 2))
c = data.read("summary_c4_all")
for (gr, me), t in c.groupby(["graph", "mech"]):
    p = t.pivot(index="est", columns="design", values="rmse").round(3)
    print(f"Fig5 {gr}/{me} RMSE (R={sorted(t.R.unique())}), max bar {np.nanmax(p.values):.2f} (axis 0.9):\n{p.to_string()}")
a = data.read("summary_c5_auc")
for k, t in a.groupby(["target", "scheme"]):
    print("Fig6", k, "trivial %.3f (%.3f-%.3f)" % tuple(t[t.predictors.str.startswith("trivial (")][["auc", "auc_lo", "auc_hi"]].iloc[0]), "| SE-only %.3f (%.3f-%.3f)" % tuple(t[t.predictors == "bootstrap/HC SE only"][["auc", "auc_lo", "auc_hi"]].iloc[0]),
          "| best %.3f %s" % (t.auc.max(), t.loc[t.auc.idxmax(), "predictors"]))
p = data.read("summary_c6_public")
p = p[(p.mech == "sat") & (p.p == 0.5) & (p.sigma == 1.0) & p.est.isin(["frac", "count"]) & p.th_bias.notna()]
p = p.assign(z=(p.bias - p.th_bias) / p.se_bias)
print("Tab3 (all sat, both sweeps) cells", len(p), "|z|>3:", int((p.z.abs() > 3).sum()), "| |z| max %.1f" % p.z.abs().max(), "by est:", p.assign(a=p.z.abs() > 3).groupby("est").a.sum().to_dict())
for g, t in p[(p.sweep_kind == "keep") & (p.est == "count")].groupby(["graph", "beta_deg"]):
    t = t.sort_values("dbar"); print("   count OLS bias along thinning", g, t.bias.round(3).tolist())

bmap = data.read("summary_c5_auc_by_map")
bmap = bmap[(bmap.scheme == "leave-one-mechanism-out") & bmap.target.isin(["|err|>0.25", "|cell bias|>0.15"]) & bmap.predictors.isin(["trivial (mean degree, p)", "bootstrap/HC SE only", "model disagreement"])]
for tg, t in bmap.groupby("target"):
    print("Fig6 per map, held-out mechanism, target", tg, "(base rate by map:", t.groupby("feature_map").base_rate.first().round(2).to_dict(), ")")
    for (fm, pr), r in t.groupby(["feature_map", "predictors"]):
        r = r.iloc[0]; print("   %-10s %-26s %.2f (%.2f-%.2f)" % (fm, pr, r.auc, r.auc_lo, r.auc_hi))
