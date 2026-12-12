"""Fig. 1: (a) cost of first place by rule (median over targets of rank <= 20, log scale, both leaderboards) with the
fraction of targets for which first place is reachable under a plausible cap beside it; (b) breadth-depth frontier
C_f(t;k) vs k for one typical target (the rank-5 target) on HELM.
Inputs: summary.csv (a), frontier.csv (b).
(a) Marker: circle HELM, square OLL; bar = the file's interval (bootstrap over targets). Rows are the rules both boards
share, ordered by the mean over the boards of log CFP. The cost is under ceiling caps; the feasible fraction is under the
plausible cap (OLL q=0.9, HELM uniform 10 points per task; Wilson interval); 1.0 is the dashed line.
(b) Where no plan reaches first place under the caps (cost NA in the file) the curve is absent and a cross on the strip
below the axis marks that k for the rule. Band (mean and Borda only): the lo-hi columns of the file (score-noise bootstrap;
not centred on the point estimate)."""
import matplotlib.pyplot as plt
import numpy as np

from figtab import style as S

SHARED = ["mean", "zmean", "pow0.5", "pow2", "pow3", "borda", "copeland", "plurality", "median", "min", "max"]
SHAPE = {"helm_mmlu": "o", "oll": "s"}


def panel_rules(ax, ax2, df):
    d = df[(df.unit == "points") & df.rule.isin(SHARED)]
    boards = [b for b in SHAPE if (d.leaderboard == b).any()]
    order = d.assign(l=np.log(d.cfp_median)).groupby("rule").l.mean().sort_values(ascending=False).index.tolist()
    ypos = {r: len(order) - 1 - i for i, r in enumerate(order)}
    off = {boards[0]: 0.17, boards[-1]: -0.17} if len(boards) == 2 else {boards[0]: 0}
    for b in boards:
        for r in order:
            row = d[(d.leaderboard == b) & (d.rule == r)]
            if row.empty:
                continue
            row = row.iloc[0]
            y = ypos[r] + off[b]
            _, col, _ = S.rule_style(r)
            ax.hlines(y, row.lo, row.hi, color=col, lw=1.0, alpha=.55)
            ax.plot(row.cfp_median, y, SHAPE[b], color=col, ms=3.6, ls="none", zorder=3)
            ax2.hlines(y, row.f_lo, row.f_hi, color=col, lw=1.0, alpha=.55)
            ax2.plot(row.feasible_frac, y, SHAPE[b], color=col, ms=3.6, ls="none", zorder=3)
    ax.set_xscale("log")
    S.plain_log(ax, "x")
    ax.set_yticks([ypos[r] for r in order], [S.rule_style(r)[0] for r in order])
    ax.set_ylim(-0.7, len(order) - 0.3)
    ax2.set_ylim(ax.get_ylim())
    ax2.set_yticks([])
    ax2.spines["left"].set_visible(False)
    ax2.axvline(1, color="k", lw=.5, ls="--")
    ax2.set_xlim(-0.03, 1.05)
    ax2.set_xticks([0, .5, 1], ["0", "0.5", "1"])
    ax.set_xlabel("cost of first place (points)")
    ax2.set_xlabel("feasible fraction")
    ax.set_title("(a) cost by rule, ranks ≤ 20")
    ax2.set_title("plausible cap")
    for b in boards:
        ax.plot([], [], SHAPE[b], color="k", ms=3.6, ls="none", label=S.BOARDS[b][0].split(" (")[0].replace("Open LLM Leaderboard", "OLL"))
    return order


def panel_frontier(ax, df, rule_list, band_rules):
    b = "helm_mmlu"
    db = df[df.leaderboard == b]
    targets = sorted(db.target.unique())
    if len(targets) != 1:
        raise SystemExit(f"{b}: expected one target at the requested rank, found {targets}")
    lo_y = db.cost[db.cost > 0].min() / 2.2
    for j, r in enumerate(rule_list):
        d = db[db.rule == r].sort_values("k")
        lab, col, mk = S.rule_style(r)
        f = d.dropna(subset=["cost"])
        ax.plot(f.k, f.cost, color=col, marker=mk, label=lab, zorder=3)
        if r in band_rules:
            ax.fill_between(f.k, f.lo.fillna(f.cost), f.hi.fillna(f.cost), color=col, alpha=.12, lw=0)
        nf = d[d.cost.isna()]
        ax.plot(nf.k, [lo_y * (0.78 ** j)] * len(nf), ls="none", marker="x", color=col, ms=3.5, mew=.8)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_ylim(lo_y * 0.78 ** len(rule_list) * 0.8, None)
    S.plain_log(ax, "x")
    S.plain_log(ax, "y", minor_labels=True)
    ax.set_xlabel("tasks touched $k$")
    ax.set_ylabel("cost of first place (points)")
    ax.set_title("(b) frontier, one HELM target")
    return targets


def main():
    p = S.parser(__doc__)
    p.add_argument("--rules", default="mean,median,min,max,borda", help="rules drawn in (b)")
    p.add_argument("--band-rules", default="mean,borda", help="rules whose noise band is drawn (all bands would hide the curves)")
    p.add_argument("--rank", type=int, default=5, help="target with this mean-rank in (b)")
    a = p.parse_args()
    S.apply_rc(a.font_pt)
    summ, m1 = S.load(a.results, "summary", ["leaderboard", "rule", "unit", "cfp_median", "lo", "hi", "feasible_frac", "f_lo", "f_hi",
                                              "n_targets"], {"leaderboard": S.BOARDS, "unit": ["points", "z"]})
    fr, m2 = S.load(a.results, "frontier", ["leaderboard", "target", "rank0", "rule", "unit", "k", "cost", "lo", "hi", "feasible"],
                    {"leaderboard": S.BOARDS, "unit": ["points", "z"]})
    fr = fr[(fr.unit == "points") & (fr.rank0 == a.rank)]
    rule_list = [r for r in a.rules.split(",") if r in set(fr.rule)]
    fig = plt.figure(figsize=(a.text_width, 2.75), layout="constrained")
    gs = fig.add_gridspec(1, 3, width_ratios=[1.6, 0.7, 1.8])
    ax, ax2, axb = fig.add_subplot(gs[0]), fig.add_subplot(gs[1]), fig.add_subplot(gs[2])
    order = panel_rules(ax, ax2, summ)
    targets = panel_frontier(axb, fr, rule_list, a.band_rules.split(","))
    h, l = axb.get_legend_handles_labels()
    ha, la = ax.get_legend_handles_labels()
    cross = plt.Line2D([], [], ls="none", marker="x", color="k", ms=3.5, mew=.8)
    fig.legend(ha + h + [cross], la + l + ["no plan"], loc="outside lower center", ncol=8, handlelength=1.3, columnspacing=0.9,
               handletextpad=0.4)
    S.save(fig, a.out, "fig1_frontier", {"summary": m1, "frontier": m2, "rank": a.rank, "targets": targets, "rules_a": order,
                                          "rules_b": rule_list})


if __name__ == "__main__":
    main()
