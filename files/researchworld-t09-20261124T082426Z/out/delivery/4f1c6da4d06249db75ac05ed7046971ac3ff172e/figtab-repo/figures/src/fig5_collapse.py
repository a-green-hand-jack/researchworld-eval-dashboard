"""Fig. 5 (C4): the error is a function of the corner coordinates (Z0, Z1) built from the right degree summary.
Reads results/summary/e4.csv (REG-L, Bernoulli, R=200, 261 cells) and c4_variance.csv, c4_bias_loo.csv.
(a,b) sd(tau_hat) sqrt(n)/sigma_tot vs Z0+Z1 = sqrt(d/(p(1-p))) on the correctly specified linear response, identity line, harmonic-mean (a) vs mean (b) degree;
(c) normalised bias of the threshold response (kappa=.5) vs harmonic-mean degree, one curve per p."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
import figstyle as S

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
OUT = os.path.join(ROOT, "figures", "fig5_collapse.pdf")
rd = lambda g: pd.read_csv(os.path.join(ROOT, "results", "summary", g + ".csv"))
d = rd("e4"); d = d[d.est == "REG-L"].copy()
d["fam"] = d["graph.kind"].map({"er": "ER", "sbm": "SBM", "ba": "BA", "ws": "WS", "stanford3": "Stanford3", "egofb": "ego-Facebook"})
d["p"] = d["design.p"]
d["sig_tot"] = np.sqrt(d["out.sigma"].fillna(0) ** 2 + d["out.sigma_alpha"].fillna(0) ** 2)
va = rd("c4_variance"); bi = rd("c4_bias_loo")

S.apply()
fig, axs = S.fig("text", aspect=0.40, ncols=3, gridspec_kw={"width_ratios": [1, 1, 1.05]})
a, b, c = axs
lin = d[d["out.kappa"] == 0].copy()
lin["y"] = lin.sd * np.sqrt(lin.n_eff) / lin.sig_tot
FAMS = list(S.FAMILY_MARKERS)
for ax, stat, col, ttl in ((a, "harmonic", "d_hm", "(a) harmonic-mean $d$"), (b, "mean", "d_mean", "(b) mean $d$")):
    s = np.sqrt(lin.p * (1 - lin.p) / lin[col]); x = 1 / s
    for f in FAMS:
        m = lin.fam == f
        ax.scatter(x[m], lin.y[m], s=7, marker=S.FAMILY_MARKERS[f], color=S.FAMILY_COLORS[f], alpha=0.85,
                   linewidths=0.2, edgecolors="k", label=f, clip_on=False)
    lim = (1.5, 70)
    ax.plot(lim, lim, color="k", lw=0.7, zorder=0)
    ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlim(lim); ax.set_ylim(lim); ax.set_aspect("equal")
    ax.set_xlabel(r"$Z_0+Z_1$"); ax.set_title(ttl, loc="left")
    tk = [2, 5, 10, 20, 50]; ax.set_xticks(tk); ax.set_yticks(tk)
    ax.set_xticklabels([str(v) for v in tk]); ax.set_yticklabels([str(v) for v in tk]); ax.minorticks_off()
    r2 = va[(va.stat == stat) & (va.family == "all")].r2_identity.iloc[0]
    ax.text(0.97, 0.05, f"$R^2={r2:.2f}$", transform=ax.transAxes, ha="right", va="bottom")
a.set_ylabel(r"$\mathrm{sd}(\hat\tau)\sqrt{n}\,/\,\sigma$")
b.set_yticklabels([])

t = d[d["out.shape"] == "thresh"]
PC = {0.1: "#0072B2", 0.25: "#E69F00", 0.5: "#D55E00"}
for p, col in PC.items():
    for f in FAMS:
        m = (t.p == p) & (t.fam == f)
        c.scatter(t.d_hm[m], t.bias_norm[m], s=7, marker=S.FAMILY_MARKERS[f], color=col, alpha=0.85,
                  linewidths=0.2, edgecolors="k", clip_on=False)
    c.plot([], [], color=col, lw=2, label=f"$p={p:g}$")
c.axhline(0, color="0.5", lw=0.5, zorder=0)
c.set_xscale("log"); c.set_xticks([2, 5, 10, 20, 50]); c.set_xticklabels(["2", "5", "10", "20", "50"]); c.minorticks_off()
c.set_ylim(-0.62, 0.65); c.set_xlabel(r"$d_{\rm hm}$"); c.set_ylabel(r"bias$/(|\beta|+|\gamma|)$")
r_h = bi[(bi.resp == "thresh") & (bi.predictor == "Z:harmonic")].r2_heldout.iloc[0]
r_m = bi[(bi.resp == "thresh") & (bi.predictor == "Z:mean")].r2_heldout.iloc[0]
c.set_title("(c) threshold bias", loc="left")
c.text(0.03, 0.02, f"held-out-family $R^2$:\n{r_h:.2f} with $d_{{\\rm hm}}$, {r_m:.2f} with mean $d$", transform=c.transAxes, ha="left", va="bottom", fontsize=7.5)
c.legend(loc="upper left", handlelength=1.0, labelspacing=0.15, borderaxespad=0.1)
h, l = a.get_legend_handles_labels()
fig.legend(h, l, loc="outside lower center", ncols=6, handletextpad=0.1, columnspacing=1.0)
fig.savefig(OUT)
print("min font pt", S.min_font_pt(fig), "->", OUT)
