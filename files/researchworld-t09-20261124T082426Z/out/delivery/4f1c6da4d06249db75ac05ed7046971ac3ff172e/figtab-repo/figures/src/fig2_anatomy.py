"""Fig. 2 (C1, C1b): variance follows leverage when the model is right; the network sandwich does not.
Reads results/summary/{e1,e1b,e9}.csv, REG-L rows with the correct (linear) model.
(a) sd(tau_hat) / sqrt(sigma_tot^2 mean(L/n)) against d: e1 (150 ER cells, coloured by n), e1b (32 cells on four families);
(b) coverage of the nominal 95% iid and network-sandwich intervals against d^2/n: e1, e1b, e9 (kappa = 0)."""
import os, sys
import numpy as np, pandas as pd
import matplotlib as mpl
sys.path.insert(0, os.path.dirname(__file__))
import figstyle as S

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
OUT = os.path.join(ROOT, "figures", "fig2_anatomy.pdf")
rd = lambda g: pd.read_csv(os.path.join(ROOT, "results", "summary", g + ".csv"))

S.apply()
fig, (a, b) = S.fig("text", aspect=0.382, ncols=2, gridspec_kw={"width_ratios": [1, 1.05]})

def correct(g):
    e = rd(g); e = e[(e.est == "REG-L") & (e["out.kappa"] == 0)].copy()
    e["grid"] = g
    return e
e1, e1b, e9 = correct("e1"), correct("e1b"), correct("e9")
for e in (e1, e1b):
    e["ratio"] = e.sd / e.sd_iid_pred
FAM = {"er": "ER", "sbm": "SBM", "ba": "BA", "ws": "WS"}

# (a) variance ratio against d
ns = sorted(e1["graph.n"].unique())
cm = mpl.colormaps["viridis"](np.linspace(0.0, 0.85, len(ns)))
rng = np.random.default_rng(0)
a.axhspan(1 - 1.96 / np.sqrt(2 * 399), 1 + 1.96 / np.sqrt(2 * 399), color="0.88", lw=0, zorder=0)
a.axhline(1, color="k", lw=0.7, zorder=1)
for i, n in enumerate(ns):
    x = e1[e1["graph.n"] == n]
    jit = np.exp((i - 2) * 0.045) * x["graph.d"]
    a.scatter(jit, x.ratio, s=7, color=cm[i], linewidths=0, alpha=0.9, label=f"{n}", zorder=2, clip_on=False)
for k, lab in FAM.items():
    x = e1b[e1b["graph.kind"] == k]
    a.scatter(x["graph.d"] * 1.0, x.ratio, s=14, marker=S.FAMILY_MARKERS[lab], facecolor="none",
              edgecolor=S.FAMILY_COLORS[lab], linewidths=0.8, label=lab, zorder=3, clip_on=False)
a.set_xscale("log"); a.set_xticks([5, 10, 20, 40, 80]); a.set_xticklabels(["5", "10", "20", "40", "80"]); a.minorticks_off()
a.set_ylim(0.76, 1.42); a.set_xlim(4.2, 95)
a.set_xlabel("mean degree $d$"); a.set_ylabel(r"sd$(\hat\tau)\,/\sqrt{\sigma^2 L/n}$")
h, l = a.get_legend_handles_labels()
a.legend(h, l, loc="upper left", ncols=3, fontsize=7.5, handletextpad=0.1, columnspacing=0.6, labelspacing=0.15,
         borderaxespad=0.1, title="filled: $n$ (ER); open: family", title_fontsize=7.5)
a.set_title("(a) variance, model correct", loc="left")
r = pd.concat([e1.ratio, e1b.ratio])
a.text(0.97, 0.04, f"median {r.median():.2f}, range {r.min():.2f}–{r.max():.2f}", transform=a.transAxes,
       ha="right", va="bottom", fontsize=7.5)

# (b) coverage against d^2/n
allc = pd.concat([e1, e1b, e9])
allc["x"] = allc["graph.d"] ** 2 / allc["graph.n"]
cI, cS = S.COLORS["reg"], S.COLORS["ht"]
b.axhspan(0.95 - 1.96 * np.sqrt(0.95 * 0.05 / 400), 0.95 + 1.96 * np.sqrt(0.95 * 0.05 / 400), color="0.88", lw=0, zorder=0)
b.axhline(0.95, color="k", lw=0.7, zorder=1)
b.scatter(allc.x, allc.cover_iid, s=6, marker="o", color=cI, alpha=0.45, linewidths=0, label="iid OLS", clip_on=False)
b.scatter(allc.x, allc.cover_sandwich, s=7, marker="^", color=cS, alpha=0.45, linewidths=0, label="network sandwich", clip_on=False)
edges = np.exp(np.linspace(np.log(allc.x.min()) - 1e-9, np.log(allc.x.max()) + 1e-9, 9))
allc["bin"] = pd.cut(allc.x, edges)
for col, c, mk in (("cover_iid", cI, "o"), ("cover_sandwich", cS, "^")):
    g = allc.groupby("bin", observed=True).agg(x=("x", "median"), y=(col, "median"))
    b.plot(g.x, g.y, color=c, lw=1.4, marker=mk, ms=3.5, mec="k", mew=0.3)
b.set_xscale("log"); b.set_xticks([0.01, 0.1, 1, 10]); b.set_xticklabels(["0.01", "0.1", "1", "10"]); b.minorticks_off(); b.set_ylim(0.0, 1.02); b.set_xlabel("$d^2/n$")
b.set_ylabel("coverage of nominal 95%")
b.legend(loc="lower left", fontsize=7.5, handletextpad=0.1, labelspacing=0.15, borderaxespad=0.1)
b.set_title("(b) intervals, model correct", loc="left")
fig.savefig(OUT)
print("min font pt", S.min_font_pt(fig), "->", OUT)
