"""Fig. 3 (C2): exact projection bias vs simulated bias; z-scores; rank correlations of cheap summaries."""
import os, sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.stats import norm
import style, data

style.apply()
df = data.core()
# every cell with an exact projection bias in blocks main+psweep, sigma > 0 (the subset of analysis_core.log);
# colour = feature-map family (fraction incl. its interacted/quadratic/degree-baseline variants, count incl. the degree variant)
FM = {"frac": "fraction", "frac_int": "fraction", "frac_quad": "fraction", "frac_deg": "fraction",
      "count": "count", "count_deg": "count", "count_dm": "count_demeaned", "both": "both"}
m = df[df.th_bias.notna() & df.block.isin(["main", "psweep"]) & (df.sigma > 0) & df.est.isin(FM)].copy()
m["z"] = (m.bias - m.th_bias) / m.se_bias
W, H = style.WIDTH_IN, 2.5
fig = plt.figure(figsize=(W, H))
pos = lambda l, w, bt=0.55, h=1.7: [l / W, bt / H, w / W, h / H]
a = fig.add_axes(pos(0.72, 1.5)); b = fig.add_axes(pos(2.5, 0.9)); c = fig.add_axes(pos(4.55, 0.9))

lim = (-7.5, 7.5)
a.plot(lim, lim, color="0.4", lw=0.8, zorder=1)
for name in dict.fromkeys(FM.values()):
    s = m[m.est.map(FM) == name]
    a.scatter(s.th_bias, s.bias, s=5, color=style.COLOR[name], lw=0, alpha=0.7, zorder=3, label=name.replace("_", "-"))
a.set_xscale("symlog", linthresh=0.2, linscale=0.5); a.set_yscale("symlog", linthresh=0.2, linscale=0.5)
a.set_xlim(*lim); a.set_ylim(*lim)
for ax_ in (a.xaxis, a.yaxis): ax_.set_ticks([-5, -1, 0, 1, 5]); ax_.set_ticklabels(["$-$5", "$-$1", "0", "1", "5"])
a.minorticks_off()
assert (m[["th_bias", "bias"]].abs().max() < 7.5).all(), "fig3: points outside axis"
a.set_xlabel("exact projection bias"); a.set_ylabel("simulated bias")
a.legend(frameon=True, facecolor="white", edgecolor="none", framealpha=0.85, loc="upper left", markerscale=2, handletextpad=0.1, labelspacing=0.15, borderaxespad=0)
style.panel_label(a, "A")

z = m.z.clip(-6, 6)
b.hist(z, bins=np.linspace(-6, 6, 49), density=True, color="0.65", lw=0)
xs = np.linspace(-6, 6, 200); b.plot(xs, norm.pdf(xs), color="k", lw=1)
b.set_xlabel("(simulated $-$ exact)\n/ MC SE"); b.set_yticks([]); b.spines["left"].set_visible(False)
b.text(1.0, 1.0, f"{len(m)} cells", transform=b.transAxes, ha="right", va="top",
       fontsize=style.MIN_PT)
style.panel_label(b, "B")

sm = data.summary("h2_summaries").dropna()
label = {"abs_kappa": "|κ|", "amp": "|κ|√d", "unc010": "uncov. 0.1", "unc025": "uncov. 0.25",
         "kappa_unc025": "|κ|·uncov.", "dbar": "degree d",
         "mech_label(in-sample mean)": "mech., in-sample",
         "mech_label x nominal d (leave-one-graph-out lookup)": "mech.×d, LOGO"}
sm = sm[sm.predictor.isin(label)].copy()
sm["lab"] = sm.predictor.map(label)
sm = sm.sort_values("spearman_with_abs_exact_bias")
cols = ["0.55" if "mech" in p or p in ("dbar",) else style.COLOR["fraction"] for p in sm.predictor]
c.barh(sm.lab, sm.spearman_with_abs_exact_bias, color=cols, height=0.65)
c.set_xlim(0, 1.05); c.set_xlabel("Spearman ρ with\n|exact bias|")
c.tick_params(axis="y", labelsize=style.MIN_PT)
style.panel_label(c, "C")
out = sys.argv[1] if len(sys.argv) > 1 else "out/fig3_projection_bias.pdf"
os.makedirs(os.path.dirname(out), exist_ok=True)
fig.savefig(out)
print("fig3:", data.provenance(), "| cells", len(m), "| median |z| %.2f" % m.z.abs().median(), "| frac |z|>3 %.3f" % (m.z.abs() > 3).mean())
print(sm[["predictor", "spearman_with_abs_exact_bias"]].to_string())
