"""Fig. 5 (C4): RMSE of each estimator under each design on one setting; bar = RMSE, dark part = share of MSE from bias^2.
usage: fig5.py OUT.pdf [graph mech]   (default: BA, saturating mechanism)"""
import os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import style, data

style.apply()
out = sys.argv[1] if len(sys.argv) > 1 else "out/fig5_design_learner.pdf"
GRAPH, MECH = (sys.argv[2], sys.argv[3]) if len(sys.argv) > 3 else ("ba", "sat")
c = data.read("summary_c4_all")
c = c[(c.graph == GRAPH) & (c.mech == MECH)]
if c.empty:
    raise SystemExit(f"fig5: no C4 rows for {GRAPH}/{MECH}")
DES = [("bernoulli", "Bernoulli"), ("cluster", "cluster"), ("mixedp", "mixed-$p$"),
       ("stag1", "staggered\nsame $n$"), ("stagK", "staggered\n5$\\times$ data")]
ROWS = [("dm", "difference in means"), ("hajek", "Hajek exposure"), None,
        ("frac", "OLS, fraction"), ("frac_quad", "OLS, fraction + quad."), ("count_dm", "OLS, count (demeaned)"),
        ("spline_lin", "spline, linear tails"), None,
        ("gbm", "boosted trees"), ("rf", "random forest"), ("knn", "kNN"), None,
        ("oracle", "oracle (benchmark)")]
# recompute check: rmse^2 = bias^2 + sd^2 (R-1)/R for every plotted row
ok = c.dropna(subset=["rmse"])
dev = (ok.rmse ** 2 - ok.bias ** 2 - ok.sd ** 2 * (ok.R - 1) / ok.R).abs().max()
assert dev < 1e-9, f"fig5: rmse != sqrt(bias^2+var), max dev {dev}"
ypos, labs, y = {}, [], 0
for r in ROWS:
    if r is None: y += 0.5; continue
    ypos[r[0]] = y; labs.append((y, r[1])); y += 1
W, H = style.WIDTH_IN, 3.3
fig, axs = plt.subplots(1, len(DES), figsize=(W, H), sharey=True,
                        gridspec_kw={"wspace": 0.12, "left": 0.255, "right": 0.99, "bottom": 0.15, "top": 0.8})
XMAX = 0.9
nund = 0
for ax, (d, dl) in zip(axs, DES):
    t = c[c.design == d].set_index("est")
    for e, yy in ypos.items():
        if e not in t.index:
            ax.text(0.02, yy, "not run", fontsize=style.MIN_PT, va="center", color="0.35")
            continue
        r = t.loc[e]
        if not np.isfinite(r.rmse) or r.n_nan >= r.R * 0.5:
            nund += 1
            ax.text(0.02, yy, "undefined", fontsize=style.MIN_PT, va="center", color="0.35")
            continue
        fb = r.bias ** 2 / r.rmse ** 2
        ax.barh(yy, r.rmse * fb, color="0.2", height=0.7)
        ax.barh(yy, r.rmse * (1 - fb), left=r.rmse * fb, color="0.78", height=0.7)
        ax.errorbar(r.rmse, yy, xerr=r.se_rmse, color="k", lw=0.8, capsize=1.5, capthick=0.8)
    ax.set_xlim(0, XMAX); ax.set_xticks([0, 0.5]); ax.set_xticklabels(["0", "0.5"])
    ax.set_title(dl, fontsize=style.MIN_PT)
    ax.spines["left"].set_visible(False); ax.tick_params(axis="y", length=0)
    ax.axvline(0, color="k", lw=0.6)
axs[0].set_yticks([l[0] for l in labs]); axs[0].set_yticklabels([l[1] for l in labs]); axs[0].invert_yaxis()
fig.text(0.625, 0.02, "RMSE of $\\hat\\tau$ (true effect 1); bar = RMSE $\\pm$ MC SE", ha="center", fontsize=style.MIN_PT + 0.5)
hs = [plt.Rectangle((0, 0), 1, 1, color="0.2"), plt.Rectangle((0, 0), 1, 1, color="0.78")]
fig.legend(hs, ["share of MSE from bias$^2$", "share from variance"], loc="upper center", ncol=2, frameon=False,
           fontsize=style.MIN_PT, bbox_to_anchor=(0.625, 1.0))
os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
fig.savefig(out)
print("fig5:", data.provenance(), "| graph", GRAPH, "mech", MECH, "| n", int(c.n.iloc[0]), "dbar %.1f" % c.dbar.iloc[0],
      "| R", sorted(c.R.unique()), "| undefined cells", nund)
