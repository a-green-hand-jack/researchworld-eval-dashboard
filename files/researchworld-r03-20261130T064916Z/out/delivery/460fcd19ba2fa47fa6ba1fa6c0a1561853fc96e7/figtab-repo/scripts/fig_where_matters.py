"""Fig. 7: (a) group transfer, k = 5, FA (e3_group_primary.csv): paired MSE difference of group-aware selectors to
random and of group-aware A-opt to the group-blind A-opt, predicting one task type from benchmarks outside it;
(b, c) cost-aware selection, RMSE of FA at equal total evaluation cost in seconds
(e3_cost_{A,E}_rmse_by_budget.csv; this file has no intervals)."""
from common import *
from matplotlib.lines import Line2D

fig, axes = plt.subplots(1, 3, figsize=(FULL_W, 2.5), layout="constrained",
                         gridspec_kw=dict(width_ratios=[1.3, 1, 1]))
ax = axes[0]
g = read("e3_group_primary.csv")
groups = ["Classification", "Clustering", "Retrieval", "STS"]
SPEC = [("aopt_group", "minus_random", "group-aware A-opt vs random", "#0072B2", "o", True),
        ("greedy_ridge", "minus_random", "greedy-ridge vs random", "#D55E00", "s", True),
        ("kmedoids", "minus_random", "k-medoids vs random", "#009E73", "^", True),
        ("aopt_group", "minus_aopt_groupblind", "group-aware vs group-blind A-opt", "black", "D", False)]
ax.axvline(0, color="black", lw=0.8)
offs = np.linspace(-0.27, 0.27, len(SPEC))
for (sel, comp, lab, c, m, filled), o in zip(SPEC, offs):
    r = g[(g.selector == sel) & (g.comparison == comp)].set_index("group").loc[groups]
    y = np.arange(len(groups)) + o
    sig = r.holm_reject.values
    for yi, mean, lo, hi, s in zip(y, r["mean"], r.lo, r.hi, sig):
        ax.plot([lo, hi], [yi, yi], color=c, lw=1.0)
        ax.plot(mean, yi, marker=m, color=c, ms=4, mfc=c if s else "white", mew=0.9, ls="none")
ax.set_yticks(range(len(groups)), groups)
ax.invert_yaxis()
ax.set_xlabel("MSE difference ($k{=}5$)")
ax.set_title("(a) task-type transfer", fontsize=8.5)
ax.grid(axis="y", visible=False)

COST = [("aopt_comp_cost", "cost-aware A-opt-comp"), ("aopt_comp", "cost-blind A-opt-comp"),
        ("cheapest", "cheapest-first"), ("random", "random")]
CST = {"aopt_comp_cost": ("#0072B2", "o", "-"), "aopt_comp": ("#D55E00", "s", "-"),
       "cheapest": ("#E69F00", "P", "-"), "random": ("#555555", "v", (0, (1, 1.2)))}
for ax, blk, t in zip(axes[1:], "AE", ["(b) cost, block A", "(c) cost, block E"]):
    d = read(f"e3_cost_{blk}_rmse_by_budget.csv").sort_values("budget")
    for sel, lab in COST:
        c, m, ls = CST[sel]
        ax.plot(d.budget, d[sel], color=c, marker=m, ls=ls, ms=3.8, lw=1.1, label=lab)
    ax.set_xscale("log")
    ax.set_xticks(d.budget, [str(b) for b in d.budget])
    ax.xaxis.set_minor_locator(mpl.ticker.NullLocator())
    ax.set_xlabel("budget (s)")
    ax.set_title(t, fontsize=8.5)
    ax.set_ylim(0.38, 1.1)
axes[1].set_ylabel("RMSE (history-standardised)")
axes[2].sharey(axes[1])
axes[2].tick_params(labelleft=False)

h = [Line2D([], [], color=c, marker=m, ms=4, lw=1.0, label=lab) for (_, _, lab, c, m, _) in SPEC]
h += [Line2D([], [], color=CST[s][0], marker=CST[s][1], ms=3.8, lw=1.1, ls=CST[s][2], label=lab) for s, lab in COST]
h += [Line2D([], [], color="k", marker="o", mfc="k", ls="none", ms=4, label="Holm-significant"),
      Line2D([], [], color="k", marker="o", mfc="white", ls="none", ms=4, label="n.s.")]
fig.legend(handles=h, loc="outside lower center", ncol=3, fontsize=8, handlelength=1.8, columnspacing=0.9)
save(fig, "fig_where_matters")
