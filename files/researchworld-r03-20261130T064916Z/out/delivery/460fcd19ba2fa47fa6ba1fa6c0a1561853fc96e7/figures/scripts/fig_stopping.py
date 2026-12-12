"""Fig. 5: stopping rules (e8_{A,E}_stopping.csv), A-opt-comp subsets.
Top: k chosen (median over splits, bars = 10-90% quantiles) against the tolerance tau; k* = smallest k whose
mean RMSE over the held-out models is <= tau (column kstar). Bottom: share of held-out models with RMSE <= tau at
the chosen k (conformal rule: among the splits that reach tau) and the share of splits in which the conformal
rule reaches tau at all."""
from common import *

fig, axes = plt.subplots(2, 2, figsize=(FULL_W, 2.74), layout="constrained", sharex=True)
RULE = {"model": ("#0072B2", "o", "model-based rule"), "conformal": ("#D55E00", "s", "conformal rule (target 0.9)")}
for j, blk in enumerate("AE"):
    d = read(f"e8_{blk}_stopping.csv")
    d = d[d.selector == "aopt_comp"]
    top, bot = axes[0, j], axes[1, j]
    ks = d.drop_duplicates("tau").sort_values("tau")
    kk = ks[ks.kstar.notna()]
    top.plot(kk.tau, kk.kstar, color="black", marker="D", ms=3.5, mfc="white", ls="--", lw=1.0,
             label="best possible $k$ (mean RMSE $\\leq \\tau$)")
    for rule, (c, m, lab) in RULE.items():
        x = d[(d.rule == rule) & d.k_median.notna()].sort_values("tau")
        off = -0.0035 if rule == "model" else 0.0035
        top.errorbar(x.tau + off, x.k_median, yerr=[x.k_median - x.k_q10, x.k_q90 - x.k_median], color=c, marker=m,
                     ms=3.5, lw=1.0, capsize=1.8, elinewidth=0.7, label=lab)
        y = d[(d.rule == rule) & d.share_ok.notna()].sort_values("tau")
        bot.plot(y.tau + off, y.share_ok, color=c, marker=m, ms=3.5, lw=1.0, label=lab)
    r = d[d.rule == "conformal"].sort_values("tau")
    bot.plot(r.tau, r.reached, color="#D55E00", marker="s", mfc="white", ls=":", ms=3.5, lw=1.0,
             label="conformal: share of splits reaching $\\tau$")
    bot.axhline(0.9, color="grey", lw=0.8, ls="-.")
    top.set_yscale("log")
    top.set_yticks([1, 3, 10, 30]); top.get_yaxis().set_major_formatter(mpl.ticker.ScalarFormatter())
    top.yaxis.set_minor_locator(mpl.ticker.NullLocator())
    top.set_title(f"block {blk}", fontsize=8.5)
    bot.set_xlabel("tolerance $\\tau$ (RMSE)")
    bot.set_ylim(-0.05, 1.08); bot.set_yticks([0, 0.5, 1])
    bot.set_xticks([0.5, 0.55, 0.6, 0.65, 0.7])
    if j == 0:
        top.set_ylabel("chosen $k$")
        bot.set_ylabel("share of models\nwith RMSE $\\leq \\tau$")
    else:
        top.set_ylim(axes[0, 0].get_ylim())
bot.text(0.575, 0.93, "0.9", fontsize=8, color="grey", va="bottom")
h, l = axes[0, 0].get_legend_handles_labels()
h2, l2 = axes[1, 0].get_legend_handles_labels()
fig.legend(h + h2[2:], l + l2[2:], loc="outside lower center", ncol=2, handlelength=2.4)
save(fig, "fig_stopping")
