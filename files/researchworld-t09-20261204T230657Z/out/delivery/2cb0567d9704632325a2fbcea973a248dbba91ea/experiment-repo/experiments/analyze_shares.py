"""Pre-specified-margin shares per feature map (C1, C2), leverage ratios, variance excess under degree-dependent baselines,
best-map tables and the oracle criterion for C3. Reads results/core_*.csv, results/oracle_*.csv.
Writes results/summary_c1c2_shares.csv, summary_leverage_ratio.csv, summary_var_ratio_main.csv, summary_c3_best_map.csv,
summary_c3_oracle_criterion.csv; prints the numbers the paper quotes."""
import glob
import os

import numpy as np
import pandas as pd
from scipy.stats import norm

R = os.path.join(os.path.dirname(__file__), "..", "results")
rd = lambda f: pd.read_csv(f, keep_default_na=False, na_values=[""])
df = pd.concat([rd(f) for f in sorted(glob.glob(f"{R}/core_*.csv")) if "quick" not in f], ignore_index=True)
pd.set_option("display.width", 250)
print("expected share of |z|>3 under a correct model:", round(2 * norm.sf(3), 4))

# ---------------- C1: variance ratio within 1 +/- 0.05 (null block, iid noise) ----------------
nl = df[df.block == "null"].copy()
nl["ratio"] = nl.sd ** 2 / nl.th_var_iid
nl["se_ratio"] = 2 * nl.se_sd / nl.sd * nl.ratio
nl["within"] = (nl.ratio - 1).abs() <= 0.05
nl["within_mc"] = (nl.ratio - 1).abs() <= np.maximum(0.05, 2 * nl.se_ratio)
c1 = nl.groupby("est").agg(cells=("ratio", "size"), share_within_005=("within", "mean"), share_within_005_or_2se=("within_mc", "mean"),
                           min_ratio=("ratio", "min"), max_ratio=("ratio", "max"), mean_ratio=("ratio", "mean")).reset_index()
c1.insert(0, "claim", "C1 null variance ratio, margin 1+-0.05")
print("\nC1 null block: variance ratio sim/leverage law, share within the 5% margin, per feature map")
print(c1.round(3).to_string())
print("by graph (all maps):\n", nl.groupby("graph").agg(share_within_005=("within", "mean"), mean_ratio=("ratio", "mean"), min=("ratio", "min"), max=("ratio", "max")).round(3).to_string())
print("MC SE of one ratio at R=2000: median", nl.se_ratio.median().round(3), "(a 0.05 margin is about 1.5 SE; the share inside it is limited by MC noise)")

# sigma=0 heterogeneity-only: sandwich ratio
ht = df[(df.block == "het") & df.est.isin(["frac", "count", "frac_int", "both", "frac_quad", "count_dm", "frac_deg", "count_deg"]) & df.th_var_sw.notna()].copy()
ht["ratio"] = ht.sd ** 2 / ht.th_var_sw
ht["within"] = (ht.ratio - 1).abs() <= 0.05
c1h = ht.groupby("est").agg(cells=("ratio", "size"), share_within_005=("within", "mean"), min_ratio=("ratio", "min"), max_ratio=("ratio", "max"),
                           median_ratio=("ratio", "median")).reset_index()
c1h.insert(0, "claim", "C1 sigma=0 sandwich ratio, margin 1+-0.05")
print("\nsigma=0 heterogeneity-only block: variance ratio sim / independence sandwich, per feature map")
print(c1h.round(3).to_string())
print(ht.groupby(["graph", "est"]).ratio.agg(["median", "min", "max"]).round(2).unstack(0).to_string())

# ---------------- C2: bias within max(0.02|GATE|, 2 MC SE) of the exact projection ----------------
m = df[df.th_bias.notna() & df.block.isin(["main", "psweep"]) & (df.sigma > 0)].copy()
m["z"] = (m.bias - m.th_bias) / m.se_bias
m["margin"] = np.maximum(0.02 * m.gate.abs(), 2 * m.se_bias)
m["within"] = (m.bias - m.th_bias).abs() <= m.margin
m["abs3"] = m.z.abs() > 3
tab = []
for key, g in [("all", m)] + [(f"block={b}", g) for b, g in m.groupby("block")]:
    for est, h in [("ALL", g)] + list(g.groupby("est")):
        tab.append(dict(claim="C2 bias vs exact projection", subset=key, est=est, cells=len(h), share_within_margin=h.within.mean(), share_abs_z_gt3=h.abs3.mean(),
                        median_abs_err=(h.bias - h.th_bias).abs().median(), max_abs_err=(h.bias - h.th_bias).abs().max()))
c2 = pd.DataFrame(tab)
print("\nC2: share of cells within max(0.02|GATE|, 2 SE) of the exact projection bias, and |z|>3 share, per feature map (sigma>0, main+psweep)")
print(c2.round(4).to_string())
fail = m[~m.within].groupby(["est", "graph"]).size().unstack(fill_value=0)
print("cells outside the margin by feature map x graph:\n", fail.to_string())
print("cells outside the margin by mean degree level (all maps):", m[~m.within].groupby(pd.cut(m[~m.within].dbar, [0, 8, 15, 30, 60, 120, 1000])).size().to_dict())
pd.concat([c1, c1h, c2], ignore_index=True).to_csv(f"{R}/summary_c1c2_shares.csv", index=False)
print("table sizes by block for the Fig. 3 reconciliation:", m.groupby("block").size().to_dict(), "; main, frac+count+frac_quad:", len(m[(m.block == "main") & m.est.isin(["frac", "count", "frac_quad"])]))

# ---------------- leverage ratio count/frac (null block, exact leverage law) ----------------
lv = nl.pivot_table(index=["graph", "dbar"], columns="est", values="th_var_iid")
lv["count_over_frac"] = lv["count"] / lv["frac"]
lv["both_over_frac"] = lv["both"] / lv["frac"]
lv = lv.reset_index()
lv.to_csv(f"{R}/summary_leverage_ratio.csv", index=False)
print("\nLeverage (predicted variance) ratio count/frac, null block, by graph (min over degrees .. max)")
print(lv.groupby("graph").count_over_frac.agg(["min", "median", "max"]).round(3).to_string())
print(lv[lv.graph.isin(["ba", "er", "ws", "rr", "sbm", "stanford3", "egofb"])][["graph", "dbar", "count_over_frac", "both_over_frac"]].round(3).to_string())

# ---------------- simulated variance / iid-noise law under non-null baselines ----------------
mm = df[(df.block == "main") & (df.est == "frac") & df.mech.isin(["linear", "sat", "convex"]) & df.th_var_iid.notna()].copy()
mm["ratio"] = mm.sd ** 2 / mm.th_var_iid
vr = mm.groupby(["graph", "beta_deg"]).ratio.agg(["median", "min", "max", "count"]).reset_index()
vr.to_csv(f"{R}/summary_var_ratio_main.csv", index=False)
print("\nfraction map, main block, mechanisms linear/sat/convex: sim variance / iid-noise leverage law (the law is a floor when baselines depend on degree)")
print(vr.round(2).to_string())
for mp in ("frac_deg",):
    q = df[(df.block == "main") & (df.est == mp) & df.mech.isin(["linear", "sat", "convex"]) & df.th_var_iid.notna()].copy()
    q["ratio"] = q.sd ** 2 / q.th_var_iid
    print(f"{mp}: median ratio by graph x beta_deg\n", q.groupby(["graph", "beta_deg"]).ratio.median().round(2).unstack().to_string())

# ---------------- C3: medians by map; best map by RMSE with a tie rule ----------------
MAPS = ["frac", "count", "both", "count_dm", "frac_deg", "count_deg", "frac_int", "frac_quad"]
c3 = df[(df.block == "main") & (df.sigma > 0) & df.est.isin(MAPS)].copy()
c3["bias2"] = c3.bias ** 2
c3["var"] = c3.sd ** 2
CURV = ["linear", "sat", "convex", "thresh", "thresh75"]
rows = []
for name, sub in [("all 7 one-hop mechanisms", c3), ("curvature mechanisms only (linear, sat, convex, thresh, thresh75)", c3[c3.mech.isin(CURV)])]:
    for (bd, e), g in sub.groupby(["beta_deg", "est"]):
        rows.append(dict(mechanisms=name, beta_deg=bd, est=e, cells=len(g), median_bias2=g.bias2.median(), median_var=g["var"].median(),
                         share_bias2_gt_var=(g.bias2 > g["var"]).mean(), median_rmse=g.rmse.median()))
med = pd.DataFrame(rows)
print("\nC3 medians per feature map (main block)")
print(med.round(4).to_string())
med.to_csv(f"{R}/summary_c3_medians.csv", index=False)
print("graphs in the main block:", sorted(c3.graph.unique()), "| mechanisms:", sorted(c3.mech.unique()))

# best map by RMSE, cells with mean degree >= 15, six mechanisms of the main panel; a map ties the winner if its RMSE is within
# 2 SE of the RMSE difference (sqrt(se_a^2 + se_b^2)); ties counted for every tying map
hd = c3[(c3.dbar >= 15) & c3.mech.isin(["linear", "count", "sat", "convex", "thresh75", "interact"])].copy()
res = []
for key, g in hd.groupby(["graph", "dbar", "mech", "beta_deg"]):
    g = g.set_index("est")
    best = g.rmse.idxmin()
    tie = [e for e in g.index if g.rmse[e] - g.rmse[best] <= 2 * np.hypot(g.se_rmse[e], g.se_rmse[best])]
    res.append(dict(graph=key[0], dbar=key[1], mech=key[2], beta_deg=key[3], best=best, tied="|".join(sorted(tie)), n_tied=len(tie)))
bm = pd.DataFrame(res)
bm.to_csv(f"{R}/summary_c3_best_map.csv", index=False)
print("\nbest map by RMSE, cells with mean degree >= 15 (%d cells per beta_deg)" % (len(bm) // 2))
print(bm.groupby("beta_deg").best.value_counts().unstack(0, fill_value=0).to_string())
tc = pd.Series([e for t, b in zip(bm.tied, bm.beta_deg) for e in t.split("|")]).groupby([b for t, b in zip(bm.tied, bm.beta_deg) for _ in t.split("|")]).value_counts().unstack(0, fill_value=0)
print("maps within 2 SE of the best (ties counted for every tying map):\n", tc.to_string())
print("share of cells where the winner is unique:", (bm.n_tied == 1).groupby(bm.beta_deg).mean().round(3).to_dict())

# winner counts over the cells the paper reports: (graph, n, mean degree, mechanism), mean degree >= 15, sigma > 0, all nine
# estimators (eight maps and dm) run (random-regular ran only six, so it is excluded); winner = smallest RMSE; margin =
# runner-up RMSE / winner RMSE; near tie = margin < 1.05
d9 = df[(df.block == "main") & (df.sigma > 0) & (df.dbar >= 15)].copy()
cellk = ["graph", "n", "dbar", "mech", "beta_deg"]
d9 = d9[d9.groupby(cellk).est.transform("nunique") == 9]
wr = []
for key, g in d9.groupby(cellk):
    r = g.set_index("est").rmse.sort_values()
    gi = g.set_index("est")
    nt = int(sum(gi.rmse[e] - gi.rmse[r.index[0]] <= 2 * np.hypot(gi.se_rmse[e], gi.se_rmse[r.index[0]]) for e in gi.index))   # incl. the winner
    wr.append(dict(zip(cellk, key), winner=r.index[0], runner_up=r.index[1], margin=r.iloc[1] / r.iloc[0], n_within_2se=nt))
wr = pd.DataFrame(wr)
wc = wr.groupby("beta_deg").winner.value_counts().unstack(0, fill_value=0)
print("\nwinner by RMSE among nine estimators, cells with mean degree >= 15 (graphs: %s; mechanisms: %s)" % (sorted(wr.graph.unique()), sorted(wr.mech.unique())))
print("cells per beta_deg:", wr.groupby("beta_deg").size().to_dict())
print(wc.to_string())
ws_ = wr.groupby("beta_deg").agg(cells=("margin", "size"), median_margin=("margin", "median"), share_below_1p05=("margin", lambda x: (x < 1.05).mean()),
                                  share_unique_winner_2se=("n_within_2se", lambda x: (x == 1).mean()))
print(ws_.round(3).to_string())
wc.to_csv(f"{R}/summary_c3_winner_counts.csv")
ws_.to_csv(f"{R}/summary_c3_winner_margins.csv")

# ---------------- C3 oracle criterion ----------------
fo = sorted(glob.glob(f"{R}/oracle_*.csv"))
if fo:
    od = pd.concat([rd(f) for f in fo], ignore_index=True)
    od["bias2"] = od.bias ** 2
    od["var"] = od.sd ** 2
    prac = [e for e in MAPS if e in set(od.est)]
    rows = []
    for key, g in od.groupby(["graph", "dbar", "mech", "beta_deg"]):
        g = g.set_index("est")
        orc_name = "oracle_deg" if g.rmse["oracle_deg"] <= g.rmse["oracle"] else "oracle"
        orc = g.rmse[orc_name]
        for b in (0.01, 0.0225, 0.0625):   # bound on variance and on bias^2: sd or |bias| of at most .1, .15, .25
            ok = [e for e in prac if g.rmse[e] <= 1.5 * orc and g["var"][e] <= b and g.bias2[e] <= b]
            near = [e for e in prac if g.rmse[e] <= 1.5 * orc]
            rows.append(dict(graph=key[0], dbar=key[1], mech=key[2], beta_deg=key[3], bound=b, oracle=orc_name, rmse_oracle=orc,
                             oracle_var=g["var"][orc_name], oracle_bias2=g.bias2[orc_name],
                             oracle_both_cheap=bool(g["var"][orc_name] <= b and g.bias2[orc_name] <= b),
                             rmse_oracle_shape_only=g.rmse["oracle"], rmse_oracle_deg=g.rmse["oracle_deg"],
                             n_maps_within_1p5x=len(near), maps_within_1p5x="|".join(near), n_both_cheap=len(ok), both_cheap="|".join(ok),
                             best_map=g.loc[prac, "rmse"].idxmin(), best_rmse=g.loc[prac, "rmse"].min()))
    oc = pd.DataFrame(rows)
    oc.to_csv(f"{R}/summary_c3_oracle_criterion.csv", index=False)
    print("\nC3 oracle criterion (ER, BA; sat, convex, thresh75; n=3000). A cell has 'no cheap map' if no practical map is within 1.5x of the best oracle-specified RMSE with variance and bias^2 both below the bound.")
    t = oc.assign(none=oc.n_both_cheap == 0, none_within=oc.n_maps_within_1p5x == 0)
    print(t.groupby(["bound", "beta_deg", pd.cut(t.dbar, [0, 8, 15, 30, 60, 120, 1000])], observed=True).agg(
        cells=("none", "size"), share_no_cheap_map=("none", "mean"), share_oracle_itself_cheap=("oracle_both_cheap", "mean"),
        share_no_map_within_1p5x=("none_within", "mean")).round(2).to_string())
    print("median variance of the best oracle-specified regression by mean degree (sd = sqrt):", oc[oc.bound == 0.01].groupby(pd.cut(oc[oc.bound == 0.01].dbar, [0, 8, 15, 30, 60, 120, 1000]), observed=True).oracle_var.median().round(3).to_dict())
    print("oracle (shape only) vs oracle_deg RMSE: median ratio by beta_deg", (od[od.est == "oracle"].set_index(["graph", "dbar", "mech", "beta_deg"]).rmse / od[od.est == "oracle_deg"].set_index(["graph", "dbar", "mech", "beta_deg"]).rmse).groupby("beta_deg").median().round(2).to_dict())
    print("bias of oracle regressions (shape only) at beta_deg=.5: median", od[(od.est == "oracle") & (od.beta_deg == .5)].bias.median().round(3), "| oracle_deg", od[(od.est == "oracle_deg") & (od.beta_deg == .5)].bias.median().round(3))
