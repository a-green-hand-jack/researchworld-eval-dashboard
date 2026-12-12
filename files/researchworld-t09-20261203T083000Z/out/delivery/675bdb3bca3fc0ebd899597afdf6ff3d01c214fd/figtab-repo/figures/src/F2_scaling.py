"""F2 (E2): SD of the estimate vs n (left) and vs mean degree (right), log-log, ER graphs, i.i.d. baseline, correct model."""
import numpy as np
from common import *

setup()
c = cells("E2")
sc = pd.read_csv(os.path.join(RES, "summary", "E2_scaling.csv"))
c = c[(c.graph == "er") & (c.s_base == "iid")]
fig, axes = plt.subplots(1, 2, figsize=(FULL, 2.35))
NS, DS = [500, 1000, 2000, 4000, 8000], [4, 8, 16, 32, 64]
shade = {0: 0.45, 1: 0.7, 2: 1.0}
def line(ax, x, d, est, lab, alpha, ls="-"):
    _, col, mk = STYLE[est]
    sd = d.sd.to_numpy(); N = d.n_rep.to_numpy()
    err = 1.96 * sd / np.sqrt(2 * (N - 1))                 # large-sample 95% interval of an SD from N replicates
    ax.errorbar(x, sd, yerr=err, color=col, marker=mk, ms=3.5, lw=1, alpha=alpha, capsize=1.5, label=lab, ls=ls)
ax = axes[0]
for k, d in enumerate([4, 16, 64]):
    s = c[(c.deg_nom == d)]
    r = s[s.est == "reg_frac"].sort_values("n_nom")
    line(ax, r.n_actual, r, "reg_frac", "Regression, $d=%d$" % d, shade[k])
    r = s[s.est == "dm"].sort_values("n_nom")
    line(ax, r.n_actual, r, "dm", "Diff. in means" if k == 0 else None, shade[k], ls="--")
xs = np.array([450, 9000.]); ax.plot(xs, 0.03 * (xs / 500) ** -0.5, color="0.5", lw=0.8, ls=":")
ax.text(480, 0.03 * 0.8, r"reference slope $-\frac{1}{2}$", fontsize=6.5, color="0.35", va="top")
ax.set_ylim(0.008, 1.2)
ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("number of units $n$"); ax.set_ylabel("SD of $\\hat\\tau$ (over replicates)")
e = sc[(sc.graph == "er") & (sc.base == "iid") & (sc.est == "reg_frac")].iloc[0]
ax.text(0.97, 0.95, f"fitted slope in $n$: ${e.b_n:.2f}$ [${e.b_n_lo:.2f}$, ${e.b_n_hi:.2f}$]", transform=ax.transAxes, fontsize=7, ha="right", va="top")
ax = axes[1]
for k, n in enumerate([500, 2000, 8000]):
    s = c[(c.n_nom == n)]
    r = s[s.est == "reg_frac"].sort_values("deg_nom")
    line(ax, r.dmean, r, "reg_frac", None, shade[k])
    if n == 2000:
        r = s[s.est == "dm"].sort_values("deg_nom")
        line(ax, r.dmean, r, "dm", None, 0.7, ls="--")
    rr = s[s.est == "reg_frac"].sort_values("deg_nom")
    ax.text(68, rr.sd.iloc[-1], f"$n={n}$", fontsize=6.5, va="center", ha="left")
xs = np.array([3.6, 70.]); ax.plot(xs, 0.011 * (xs / 4) ** 0.5, color="0.5", lw=0.8, ls=":")
ax.text(6.5, 0.011 * 0.9 * (6.5/4)**0.5, r"reference slope $+\frac{1}{2}$", fontsize=6.5, color="0.35", va="top")
ax.set_ylim(0.007, 1.3)
ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlim(3.4, 140); ax.set_xlabel("mean degree $d$"); ax.set_ylabel("SD of $\\hat\\tau$ (over replicates)")
ax.text(0.04, 0.96, f"fitted slope in $d$: ${e.b_d:.2f}$ [${e.b_d_lo:.2f}$, ${e.b_d_hi:.2f}$]", transform=ax.transAxes, fontsize=7, va="top")
h, l = axes[0].get_legend_handles_labels()
fig.tight_layout(w_pad=1.2, rect=(0, 0.1, 1, 1))
fig.legend(h, l, loc="lower center", ncol=4, frameon=False, fontsize=6.5, columnspacing=1.0, handlelength=1.8)
save(fig, "F2_scaling")
