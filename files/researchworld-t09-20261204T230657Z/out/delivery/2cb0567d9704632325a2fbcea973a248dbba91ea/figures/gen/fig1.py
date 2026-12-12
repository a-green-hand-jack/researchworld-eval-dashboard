"""Fig. 1 (concept, computed in closed form; no simulation).
A: exposure law of a unit of degree d under Bernoulli(p) vs the endpoints 0 and 1 the GATE needs.
B: an example concave exposure-response h, the linear (OLS) fit over the unit's exposure law, and the
   endpoint errors that fit makes. h is an illustrative choice stated in the figure, not a result."""
import sys
import numpy as np
from scipy.stats import binom
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import style

style.apply()
P = 0.5
DEGS = [4, 16, 64, 256]
K = 3.0
h = lambda f: (1 - np.exp(-K * f)) / (1 - np.exp(-K))   # h(0)=0, h(1)=1: effect 1
D_B = 64

fig, (a, b) = plt.subplots(1, 2, figsize=(style.WIDTH_IN, 2.2),
                           gridspec_kw={"width_ratios": [1, 1], "wspace": 0.38, "left": 0.05, "right": 0.99, "bottom": 0.24, "top": 0.9})
# A: smoothed pmf-as-density of f = Binomial(d,p)/d
grey = plt.cm.Greys(np.linspace(0.45, 0.95, len(DEGS)))
for d, c in zip(DEGS, grey):
    k = np.arange(d + 1)
    a.plot(k / d, binom.pmf(k, d, P) * d, color=c)
    xl = 0.5 + 0.75 / np.sqrt(d)
    a.text(xl + 0.02, binom.pmf(round(d * xl), d, P) * d + (0.3 if d == 4 else 0.05 * d ** 0.5 / 4),
           f"d={d}", fontsize=style.MIN_PT, color=c, ha="left", va="bottom")
for x in (0, 1):
    a.axvline(x, color=style.COLOR["count"], lw=1.2, ls="--")
a.text(0.02, 0.97, "needed:\nall control", transform=a.transAxes, color=style.COLOR["count"],
       fontsize=style.MIN_PT, va="top")
a.text(0.95, 0.97, "needed:\nall treated", transform=a.transAxes, color=style.COLOR["count"],
       fontsize=style.MIN_PT, va="top", ha="right")
a.set_xlabel("treated fraction of neighbours, $f$")
a.set_ylabel("density of $f$ across draws")
a.set_xlim(-0.03, 1.03); a.set_ylim(0, None); a.set_yticks([])
style.panel_label(a, "A"); a.yaxis.set_label_coords(-0.04, 0.5)

# B: OLS over the exposure law of a unit with degree D_B
k = np.arange(D_B + 1); f = k / D_B; w = binom.pmf(k, D_B, P)
X = np.c_[np.ones_like(f), f]
beta = np.linalg.solve(X.T @ (w[:, None] * X), X.T @ (w * h(f)))
g = lambda x: beta[0] + beta[1] * x
xs = np.linspace(0, 1, 200)
b.plot(xs, h(xs), color="k", label="true $h(f)$")
b.plot(xs, g(xs), color=style.COLOR["fraction"], label="linear fit", lw=1.2)
cov = (w > 1e-3)
b.axvspan(f[cov].min(), f[cov].max(), color="0.88", zorder=0)
b.text(0.5, 0.04, "data\n($d=%d$)" % D_B, ha="center", fontsize=style.MIN_PT, color="0.35")
for x, ha in ((0, "left"), (1, "right")):
    b.annotate("", xy=(x, g(x)), xytext=(x, h(x)),
               arrowprops=dict(arrowstyle="<->", color=style.COLOR["count"], lw=1.2, shrinkA=0, shrinkB=0))
    b.text(x + (0.03 if x == 0 else -0.03), (g(x) + h(x)) / 2, "error", color=style.COLOR["count"],
           fontsize=style.MIN_PT, ha=ha, va="center")
b.legend(frameon=False, loc="lower right", bbox_to_anchor=(1.02, 0.12), handlelength=1.4)
b.set_xlabel("treated fraction of neighbours, $f$"); b.set_ylabel("outcome")
b.set_xlim(-0.03, 1.03)
style.panel_label(b, "B")
out = sys.argv[1] if len(sys.argv) > 1 else "out/fig1.pdf"
import os; os.makedirs(os.path.dirname(out), exist_ok=True)
fig.savefig(out)
print("fig1: endpoint errors  at f=0: %.4f  at f=1: %.4f  (h(f)=(1-exp(-%g f))/(1-exp(-%g)), d=%d, p=%g)"
      % (g(0) - h(0), g(1) - h(1), K, K, D_B, P))
