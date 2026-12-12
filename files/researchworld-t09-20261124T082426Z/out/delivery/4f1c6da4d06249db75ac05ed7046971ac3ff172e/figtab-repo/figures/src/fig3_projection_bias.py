"""Fig. 3 (C2): the bias floor is the exact projection bias and does not shrink with n.
Reads results/summary/{e2,e2b}.csv (ER; e2: n=2000, R=200, 320 cells; e2b: d=20, p=1/4, sigma=0.5, R=200).
(a) measured bias of REG-L vs the exact finite-d projection bias over all e2 cells;
(b) convex response (kappa=1): REG-L bias and sd against n; (c) threshold response: bias of REG-L, REG-Q, REG-O against n."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
import figstyle as S

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
OUT = os.path.join(ROOT, "figures", "fig3_projection_bias.pdf")
e = pd.read_csv(os.path.join(ROOT, "results", "summary", "e2.csv"))
e = e[e.est == "REG-L"]

S.apply()
fig, (a, b, cp) = S.fig("text", aspect=0.364, ncols=3, gridspec_kw={"width_ratios": [1.15, 1, 1]})
SH = {"convex": ("o", S.COLORS["reg"]), "concave": ("s", S.COLORS["flex"]), "thresh": ("^", S.COLORS["ht"])}
NAME = {"convex": "convex", "concave": "concave", "thresh": "threshold"}
for sh, (mk, c) in SH.items():
    x = e[e["out.shape"] == sh]
    a.errorbar(x.bias_pred, x.bias, yerr=1.96 * x.bias_se, ls="", marker=mk, ms=2.8, color=c, mec="none",
               elinewidth=0.4, alpha=0.75, label=NAME[sh], zorder=3)
lim = (-1.1, 1.5)
a.plot(lim, lim, color="k", lw=0.7, zorder=0)
a.set_xlim(lim); a.set_ylim(lim); a.set_aspect("equal")
a.set_xlabel("exact projection bias"); a.set_ylabel(r"measured bias of $\hat\tau$")
a.legend(loc="upper left", handletextpad=0.1, labelspacing=0.2, borderaxespad=0.1)
z = (e.bias - e.bias_pred) / np.hypot(e.bias_se, e.bias_pred_se)
print(f"median |gap| {np.median((e.bias - e.bias_pred).abs()):.3f}; |z|>2 in {np.mean(z.abs() > 2):.1%} of {len(e)} cells (stated in the caption)")
rr = e.bias.abs() / e.sd   # bias-to-sd ratio of REG-L at n = 2000 in each e2 cell (for the text; not drawn)
print(f"|bias|/sd over {len(e)} e2 cells: >1 in {np.mean(rr > 1):.0%}, >2 in {np.mean(rr > 2):.0%}, <0.5 in {np.mean(rr < 0.5):.0%}; "
      f">1 by p: " + ", ".join(f"{p}: {np.mean(rr[e['design.p'] == p] > 1):.0%}" for p in sorted(e['design.p'].unique())))
a.set_title("(a) all 320 cells", loc="left")

m = pd.read_csv(os.path.join(ROOT, "results", "summary", "e2b.csv"))
m = m[m["out.sigma"] == 0.5]
EST = {"REG-L": (S.COLORS["reg"], "o", "-", "REG-L"), "REG-Q": (S.COLORS["ht"], "^", "-.", "REG-Q"),
       "REG-O": (S.COLORS["flex"], "D", "--", "REG-O")}
def series(ax, shape, ests, label=None):
    for est in ests:
        col, mk, ls, lab = EST[est]
        y = m[(m["out.shape"] == shape) & (m.est == est)].sort_values("graph.n")
        n = y["graph.n"].values
        ax.plot(n, y.bias_pred, color=col, lw=0.8, ls=":")
        ax.errorbar(n, y.bias, yerr=1.96 * y.bias_se, color=col, marker=mk, ms=3, ls=ls, lw=1.0, capsize=1.5,
                    elinewidth=0.7, label=label or lab)
    ax.axhline(0, color="0.5", lw=0.5, zorder=0)
    ax.set_xscale("log"); ax.set_xticks([250, 1000, 4000]); ax.set_xticklabels(["250", "1000", "4000"]); ax.minorticks_off()
    ax.set_xlabel("units $n$")

# (b) convex: bias flat, sd falls (REG-L)
series(b, "convex", ["REG-L"], label="bias")
y = m[(m["out.shape"] == "convex") & (m.est == "REG-L")].sort_values("graph.n")
sdse = y.sd / np.sqrt(2 * (y.n_rep - 1))
b.errorbar(y["graph.n"], y.sd, yerr=1.96 * sdse, color="0.25", marker="s", ms=2.8, ls="--", lw=1.0, capsize=1.5,
           elinewidth=0.7, mfc="none", label="sd")
b.plot(y["graph.n"], y.sd.iloc[0] * np.sqrt(y["graph.n"].iloc[0] / y["graph.n"]), color="0.25", lw=0.6, ls=":")
b.set_ylim(-0.7, 0.55)
b.set_ylabel(r"bias and sd of $\hat\tau$ (GATE $=2$)")
b.legend(loc="upper right", handletextpad=0.2, labelspacing=0.15, borderaxespad=0.1)
b.set_title(r"(b) convex, REG-L", loc="left")
# (c) threshold: three fits
series(cp, "thresh", ["REG-Q", "REG-L", "REG-O"])
cp.set_ylim(-0.4, 1.9)
cp.legend(loc="center right", bbox_to_anchor=(1.0, 0.55), handletextpad=0.2, labelspacing=0.15, borderaxespad=0.1)
cp.set_title(r"(c) threshold: bias", loc="left")
fig.savefig(OUT)
print("min font pt", S.min_font_pt(fig), "->", OUT)
