"""Fig. 1 (claim C0): the design cloud sits far from the corners; a regression through it has the tangent, not the secant, slope.
Left : illustrative concave response h(g) = (exp(-3g) - 1)/(exp(-3) - 1) on the fraction scale g; secant (corner to corner), tangent at p,
       and the least-squares line over the Binomial(d, p) exposure law (d = 10, p = 0.5) -- the line the REG-L estimator fits.
       All lines and the bias come from netgate.theory.exact_bernoulli / h_fun, nothing is drawn by hand.
Right: exposure fraction g = (treated neighbours)/degree under Bernoulli(0.5) on ER, BA, Stanford3 and ego-Facebook, exact for the empirical
       degree distribution (mixture of Binomial(deg, .5)/deg); legend gives the corner distance Z1 of exact_bernoulli (feature set L).
Inputs: graphs from netgate.graphs (ER and BA seeded, n = 4000; the two public graphs in DATA_DIR, default ../code/data/raw); no results table.
Run from figures/: PYTHONPATH=../code/src python3 make_fig1_corner.py"""
import os
import numpy as np
from scipy.stats import binom
from figlib import *
from netgate import graphs as G
from netgate.theory import exact_bernoulli
from netgate.outcomes import h_fun, h_prime

G.RAW = os.environ.get("DATA_DIR", str(ROOT / "code" / "data" / "raw"))
apply_style()
P, D, KIND, PAR = 0.5, 10, "exp", -3.0

fig = new_fig(2.15)
gs = fig.add_gridspec(1, 2, width_ratios=[1, 1.15])
ax = fig.add_subplot(gs[0, 0])
g = np.linspace(0, 1, 201)
k = np.arange(D + 1); gk = k / D; w = binom.pmf(k, D, P)
hk = h_fun(KIND, PAR, gk)
slope = np.cov(gk, hk, aweights=w)[0, 1] / np.cov(gk, aweights=w)       # least-squares slope over the Binomial law
icpt = (w * hk).sum() - slope * (w * gk).sum()
bias = exact_bernoulli(np.full(2000, D), P, KIND, PAR, 0.0, 1.0)["bias"]       # includes z; same g slope since z is independent of g
assert abs((slope - 1.0) - bias) < 1e-6, (slope - 1, bias)
ax.plot(g, h_fun(KIND, PAR, g), color=BLACK, lw=1.2, label=r"response $h$")
ax.plot(g, g, color=BLUE, lw=1.0, ls="--", label="secant (slope 1)")
ax.plot(g, h_fun(KIND, PAR, np.array([P])) + h_prime(KIND, PAR, np.array([P])) * (g - P), color=ORANGE, lw=1.0, ls=":", label=r"tangent at $p$ (slope %.2f)" % h_prime(KIND, PAR, np.array([P]))[0])
ax.plot(g, icpt + slope * g, color=VERMILION, lw=1.0, label="regression fit (slope %.2f)" % slope)
ax.plot([P], h_fun(KIND, PAR, np.array([P])), "o", color=BLACK, ms=3)
ax.bar(gk, 0.55 * w / w.max() * 0.35, width=0.07, bottom=0.0, color=GREY, alpha=0.55, lw=0, zorder=0)
ax.text(0.99, 0.30, "exposure law\nBinomial$(%d, %.1f)$" % (D, P), color="#444444", fontsize=MIN_PT, ha="right", va="bottom")
ax.set_xlim(-0.03, 1.03); ax.set_ylim(-0.03, 1.42)
ax.set_xlabel(r"neighbour treated fraction $g$"); ax.set_ylabel(r"normalised response")
ax.legend(loc="upper left", bbox_to_anchor=(0.0, 1.02), handlelength=1.8, ncol=1)
panel_label(ax, "(a)", x=0.0, y=1.0)

axr = fig.add_subplot(gs[0, 1])
rng = np.random.default_rng(1)
specs = [("ER, $d=20$", "er:n=4000,d=20", BLUE, "-"), ("BA, $m=10$", "ba:n=4000,m=10", GREEN, "--"),
         ("Stanford3", "stanford3", VERMILION, "-."), ("ego-Facebook", "ego", PINK, ":")]
edges = np.linspace(0, 1, 26); ctr = 0.5 * (edges[1:] + edges[:-1])
for name, spec, col, ls in specs:
    gr = G.make(spec, 7)
    deg = gr.deg.astype(int); deg = deg[deg > 0]
    mass = np.zeros(len(ctr))
    for d in np.unique(deg):
        kk = np.arange(d + 1); pk = binom.pmf(kk, d, P) * (deg == d).mean()
        mass += np.bincount(np.clip(np.digitize(kk / d, edges) - 1, 0, len(ctr) - 1), weights=pk, minlength=len(ctr))
    z1 = exact_bernoulli(deg, P, KIND, PAR, 0.0, 1.0)["Z1"]
    axr.step(np.r_[edges[:-1], 1], np.r_[mass, mass[-1]] / (edges[1] - edges[0]), where="post", color=col, ls=ls, lw=1.0,
             label="%s, $Z=%.1f$" % (name, z1))
axr.axvline(0, color=BLACK, lw=0.6, zorder=0); axr.axvline(1, color=BLACK, lw=0.6, zorder=0)
axr.text(0.02, 0.5, "corner $g=0$", rotation=90, transform=axr.get_xaxis_transform(), fontsize=MIN_PT, va="center", ha="left")
axr.text(0.98, 0.5, "corner $g=1$", rotation=90, transform=axr.get_xaxis_transform(), fontsize=MIN_PT, va="center", ha="right")
axr.set_xlim(-0.03, 1.03); axr.set_ylim(0, 10.5)
axr.set_xlabel(r"neighbour treated fraction $g$ (Bernoulli(0.5))"); axr.set_ylabel("share of units (density)")
axr.legend(loc="upper left", handlelength=1.8)
panel_label(axr, "(b)", x=0.0, y=1.0)
save(fig, "fig1_corner", max_h_in=2.2)
