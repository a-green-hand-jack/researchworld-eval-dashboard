"""Fig. 4: (a) predicted vs measured RMSE of the Gavish-Donoho-shrunk FA, block A, A-opt-comp S
(e9_A_curve.csv: pred_shr_d1, test_fa_shr, floor); (b) synthetic cells: relative gap of the closed-form
prediction against M (e7_synth_cells.csv, fit = fa_cv, predictors 'effective' and 'bayes_true')."""
from common import *

fig, (ax, bx) = plt.subplots(1, 2, figsize=(FULL_W, 2.5), layout="constrained",
                             gridspec_kw=dict(width_ratios=[1.0, 1.0]))

d = read("e9_A_curve.csv")
d = d[d.selector == "aopt_comp"]
hs = sorted(d.M_h.unique())
cols = {30: "#E69F00", 45: "#009E73", 60: "#0072B2", hs[-1]: "#CC79A7"}
mk = {30: "o", 45: "s", 60: "^", hs[-1]: "D"}
for h in hs:
    x = d[d.M_h == h].sort_values("k")
    ax.plot(x.k, x.test_fa_shr, ls="none", marker=mk[h], ms=4.2, color=cols[h], mfc="white", mew=1.0, zorder=4)
    ax.plot(x.k, x.pred_shr_d1, ls="-", lw=1.1, color=cols[h], zorder=3)
    ax.plot(x.k, x.floor, ls=":", lw=0.9, color=cols[h], zorder=2)
logk_axis(ax, d.k)
ax.set_xlabel("benchmarks run, $k$")
ax.set_ylabel("RMSE (history-standardised)")
ax.set_title("(a) real data: block A", fontsize=8.5)
ax.set_ylim(0.38, 0.93)
from matplotlib.lines import Line2D
ha = [Line2D([], [], color=cols[h], marker=mk[h], mfc="white", mew=1.0, ms=4.2, lw=1.1,
             label=f"{h}" + (" (all)" if h == hs[-1] else "")) for h in hs]
ha += [Line2D([], [], color="k", marker="o", mfc="white", ls="none", ms=4.2, label="measured"),
       Line2D([], [], color="k", ls="-", lw=1.1, label="predicted"),
       Line2D([], [], color="k", ls=":", lw=0.9, label="floor")]
ax.legend(handles=ha, ncol=2, loc="upper right", fontsize=8, title="history models", title_fontsize=8, handlelength=1.8, columnspacing=0.8,
          labelspacing=0.25)

s = read("e7_synth_cells.csv")
s = s[s.fit == "fa_cv"]
sp = {"block": ("#0072B2", "o", "block spectrum"), "one": ("#D55E00", "s", "flat spectrum"),
      "power1": ("#009E73", "^", "power-law spectrum")}
rng = np.random.default_rng(0)
Ms = sorted(s.M.unique())
for name, (c, m, lab) in sp.items():
    t = s[s.spectrum == name]
    for pred, fill, off in [("gap_effective", True, 0.90), ("gap_bayes_true", False, 1.10)]:
        xj = t.M * off * np.exp(rng.uniform(-0.04, 0.04, len(t)))
        bx.plot(xj, 100 * t[pred], ls="none", marker=m, ms=3.4, color=c, mfc=c if fill else "none",
                mew=0.8, alpha=0.85)
bx.axhline(10, color="black", lw=0.8, ls="--")
bx.text(Ms[-1] * 1.12, 10.5, "10%", fontsize=8, ha="right", va="bottom")
bx.set_xscale("log")
bx.set_xticks(Ms); bx.get_xaxis().set_major_formatter(mpl.ticker.ScalarFormatter())
bx.xaxis.set_minor_locator(mpl.ticker.NullLocator())
bx.set_xlabel("history size $M$ (models)")
bx.set_ylabel("|relative gap| to measured RMSE (%)")
bx.set_title("(b) synthetic: 63 cells per $M$", fontsize=8.5)
hb = [Line2D([], [], color=c, marker=m, ls="none", ms=3.6, label=lab) for c, m, lab in sp.values()]
hb += [Line2D([], [], color="0.3", marker="o", ls="none", ms=3.6, label="finite-$M$ prediction"),
       Line2D([], [], color="0.3", marker="o", mfc="none", ls="none", ms=3.6, label="true-model prediction")]
fig.legend(handles=hb, loc="outside lower center", ncol=3, handletextpad=0.3, columnspacing=1.0)
bx.set_ylim(-0.3, 16)
save(fig, "fig_prediction")
