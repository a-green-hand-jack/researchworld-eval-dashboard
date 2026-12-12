"""Fig. 2 (C1, variance law). Reads core_*.csv (null and het blocks) via data.py."""
import os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import style, data

style.apply()
df = data.core()
FM = {"frac": "fraction", "count": "count", "both": "both", "count_dm": "count_demeaned"}
GM = {g: "o" for g in ["er", "rr", "ba", "sbm", "ws", "egofb", "stanford3"]}

nl = df[(df.block == "null") & df.est.isin(FM)].copy()
nl["var_sim"] = nl.sd ** 2
nl["ratio"] = nl.var_sim / nl.th_var_iid
nl["ratio_se"] = 2 * nl.se_sd / nl.sd * nl.ratio

W, H = style.WIDTH_IN, 2.5
fig = plt.figure(figsize=(W, H))
def pos(l, w, bt=0.55, h=1.75):
    return [l / W, bt / H, w / W, h / H]
a = fig.add_axes(pos(0.6, 1.7)); b = fig.add_axes(pos(3.0, 0.95)); c = fig.add_axes(pos(4.55, 0.85))
# A: predicted vs simulated SD
lo, hi = 0.015, 1.0
a.plot([lo, hi], [lo, hi], color="0.4", lw=0.8, zorder=1)
for g, m in GM.items():
    for e, name in FM.items():
        s = nl[(nl.graph == g) & (nl.est == e)]
        a.scatter(np.sqrt(s.th_var_iid), s.sd, s=14, marker=m, color=style.COLOR[name], lw=0.3,
                  edgecolor="white", zorder=3)
a.set_xscale("log"); a.set_yscale("log"); a.set_xlim(lo, hi); a.set_ylim(lo, hi)
a.set_xlabel("predicted SD of $\\hat\\tau$"); a.set_ylabel("simulated SD of $\\hat\\tau$")
a.set_xticks([0.03, 0.1, 0.3, 1]); a.set_xticklabels(["0.03", "0.1", "0.3", "1"]); a.set_yticks([0.03, 0.1, 0.3, 1]); a.set_yticklabels(["0.03", "0.1", "0.3", "1"]); a.minorticks_off()
style.panel_label(a, "A")
# legend: feature maps (colour) once, below
hs = [plt.Line2D([], [], marker="o", ls="", color=style.COLOR[n], label=n.replace("_", "-")) for n in FM.values()]
a.legend(handles=hs, frameon=False, loc="lower right", fontsize=style.MIN_PT, handletextpad=0.1, borderaxespad=0,
         labelspacing=0.15)

# B: ratio of simulated to predicted variance, per graph; range over degree sweep
order = ["ws", "er", "rr", "sbm", "ba", "egofb", "stanford3"]
for i, g in enumerate(order):
    for j, (e, name) in enumerate(FM.items()):
        s = nl[(nl.graph == g) & (nl.est == e)]
        if s.empty: continue
        y = i + (j - 1.5) * 0.17
        b.plot([s.ratio.min(), s.ratio.max()], [y, y], color=style.COLOR[name], lw=1.4, solid_capstyle="butt")
        b.scatter(s.ratio, [y] * len(s), s=6, color=style.COLOR[name], zorder=3)
b.axvline(1, color="0.4", lw=0.8)
b.set_yticks(range(len(order))); b.set_yticklabels([{"egofb": "ego-FB", "stanford3": "Stanford3"}.get(g, data.GRAPH_LABEL[g]) for g in order]); b.invert_yaxis()
b.set_xlabel("simulated / predicted\nvariance"); b.set_xlim(0.9, 1.15)
b.set_xticks([0.9, 1.0, 1.1])
style.panel_label(b, "B")

# C: sigma = 0 (heterogeneity only): simulated variance / variance of the independence formula
ht = df[(df.block == "het") & df.est.isin(["frac", "count"])].copy()
ht["ratio"] = ht.sd ** 2 / ht.th_var_sw
ht["dn"] = ht.dbar / ht.n
for g, m in GM.items():
    for e in ("frac", "count"):
        s = ht[(ht.graph == g) & (ht.est == e)].groupby("dn").ratio.mean().reset_index()
        name = FM[e]
        c.scatter(s.dn, s.ratio, s=14, marker=m, color=style.COLOR[name], lw=0.3, edgecolor="white", zorder=3)
c.axhline(1, color="0.4", lw=0.8)
c.text(0.0016, 0.83, "count", color=style.COLOR["count"], fontsize=style.MIN_PT)
c.text(0.0016, 1.45, "fraction", color=style.COLOR["fraction"], fontsize=style.MIN_PT)
c.set_xscale("log"); c.set_xlabel("$\\bar d / n$"); c.set_ylabel("simulated / formula\nvariance, $\\sigma=0$")
c.set_yscale("log"); c.set_yticks([0.8, 1, 1.5, 2]); c.set_yticklabels(["0.8", "1", "1.5", "2"]); c.set_ylim(0.78, 2.1); c.minorticks_off()
c.set_xticks([0.002, 0.01, 0.05]); c.set_xticklabels(["0.002", "0.01", "0.05"]); c.set_xlim(0.0012, 0.07)
style.panel_label(c, "C")
out = sys.argv[1] if len(sys.argv) > 1 else "out/fig2_variance_law.pdf"
os.makedirs(os.path.dirname(out), exist_ok=True)
fig.savefig(out)
print("fig2:", data.provenance(), "| null cells", len(nl), "| ratio range %.3f-%.3f" % (nl.ratio.min(), nl.ratio.max()),
      "| het cells", len(ht))
