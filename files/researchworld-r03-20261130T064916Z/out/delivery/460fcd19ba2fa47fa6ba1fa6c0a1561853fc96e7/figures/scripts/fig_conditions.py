"""Fig. 6: (a) temporal shift, A-opt-comp S, FA: paired MSE(shift) - MSE(random split, same models) at k = 8
(e4_vs_e1.csv) and coverage of the nominal-90% interval against k (e4_temporal_{A,E}_coverage.csv);
(b) history size: MSE(A-opt-comp) - MSE(random) against k for M_h = 30/45/60 (e5b_hist_paired.csv)."""
from common import *
from matplotlib.lines import Line2D

fig, axes = plt.subplots(1, 3, figsize=(FULL_W, 2.55), layout="constrained",
                         gridspec_kw=dict(width_ratios=[0.9, 1.1, 1.1]))
ax, cx, hx = axes
BLK = {"A": ("#0072B2", "o", "block A"), "E": ("#D55E00", "s", "block E")}
CUT = ["T0", "T1", "T2", "pooled"]
lab = {"T0": "50%", "T1": "65%", "T2": "80%", "pooled": "pooled"}
K = 8
ax.axhline(0, color="black", lw=0.8)
for i, (b, (c, m, nm)) in enumerate(BLK.items()):
    d = read("e4_vs_e1.csv")
    d = d[(d.exp == f"temporal_{b}") & (d.method == "fa") & (d.selector == "aopt_comp") & (d.k == K)].set_index("shift")
    xs = np.arange(len(CUT)) + (-0.1 if b == "A" else 0.1)
    y = d.loc[CUT, "diff_mean"].values
    ax.errorbar(xs, y, yerr=[y - d.loc[CUT, "diff_lo"].values, d.loc[CUT, "diff_hi"].values - y], color=c, marker=m,
                ms=4, ls="none", capsize=2, elinewidth=0.8, label=nm)
ax.set_xticks(range(len(CUT)), [lab[c] for c in CUT])
ax.set_xlim(-0.5, len(CUT) - 0.5)
ax.set_xlabel("share of models in history\n(by first-commit date)")
ax.set_ylabel("MSE(shift) $-$ MSE(random split)")
ax.set_title("(a) temporal shift, $k{=}8$", fontsize=8.5)
ax.legend(loc="upper left", fontsize=8, handletextpad=0.2)

cols = {"T0": "#009E73", "T1": "#D55E00", "T2": "#0072B2"}
cx.axhline(0.9, color="black", lw=0.8, ls="--")
for b, ls_, mfc in [("A", "-", None), ("E", ":", "white")]:
    c = read(f"e4_temporal_{b}_coverage.csv")
    c = c[c.selector == "aopt_comp"]
    for sh, col in cols.items():
        x = c[c["shift"] == sh].sort_values("k")
        cx.plot(x.k, x.cov90, color=col, ls=ls_, lw=1.1, marker="o" if b == "A" else "s", ms=3.2,
                mfc=col if b == "A" else "white")
for b, ls_ in [("A", "-"), ("E", ":")]:
    r = read(f"e1_{b}_coverage.csv")
    r = r[(r.selector == "aopt_comp") & r.k.isin(c.k.unique())].sort_values("k")
    cx.plot(r.k, r.cov90, color="0.55", ls=ls_, lw=1.4, zorder=1)
logk_axis(cx, c.k)
cx.set_ylim(0.6, 1.0)
cx.set_xlabel("benchmarks run, $k$")
cx.set_ylabel("coverage of nominal-90% interval")
cx.set_title("(b) coverage under shift", fontsize=8.5)

p = read("e5b_hist_paired.csv")
p = p[p.contrast == "aopt_comp vs random (FA)"]
hc = {30: ("#E69F00", "o"), 45: ("#009E73", "s"), 60: ("#0072B2", "^")}
hx.axhline(0, color="black", lw=0.8)
for h, (c, m) in hc.items():
    x = p[p["hist"] == h].sort_values("k")
    hx.fill_between(x.k, x.lo, x.hi, color=c, alpha=0.18, lw=0)
    hx.plot(x.k, x["diff"], color=c, marker=m, ms=3.5, lw=1.1, label=f"{h}")
logk_axis(hx, p.k)
hx.set_xlabel("benchmarks run, $k$")
hx.set_ylabel("MSE(A-opt-comp) $-$ MSE(random)")
hx.set_title("(c) history size", fontsize=8.5)
hx.legend(loc="upper left", fontsize=8, handletextpad=0.3, labelspacing=0.25, title="history models", title_fontsize=8)

h = [Line2D([], [], color=c, lw=1.1, label=f"history = first {lab[s]}") for s, c in cols.items()]
h += [Line2D([], [], color="k", lw=1.1, marker="o", ms=3.2, label="block A"),
      Line2D([], [], color="k", lw=1.1, ls=":", marker="s", mfc="white", ms=3.2, label="block E"),
      Line2D([], [], color="0.55", lw=1.4, label="random split (no shift)"),
      Line2D([], [], color="k", lw=0.8, ls="--", label="nominal 0.9")]
fig.legend(handles=h, loc="outside lower center", ncol=4, fontsize=8, handlelength=1.8, columnspacing=0.8)
save(fig, "fig_conditions")
