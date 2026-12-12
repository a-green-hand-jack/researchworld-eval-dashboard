"""Fig. 4: dose-response and n-dependence: cost of first place against the target's initial gap to the best rival
(gap, in mean score), its rank, or the number of tasks n, per rule. Rows: leaderboards; columns: x_kind present in dose.csv.
gap and rank panels: one marker per target (no line is drawn between targets; targets with cost 0 do not appear on the log axis).
n panel (HELM only): median over targets of rank <= 20 under random task subsets, band = 2.5-97.5 percentile over subsets.
Input: dose.csv."""
import matplotlib.pyplot as plt

from figtab import style as S

KINDS = ["gap", "rank", "n_tasks"]


def main():
    p = S.parser(__doc__)
    p.add_argument("--unit", default="points", choices=["points", "z"])
    p.add_argument("--rules", default="mean,median,min,max,borda")
    a = p.parse_args()
    S.apply_rc(a.font_pt)
    df, meta = S.load(a.results, "dose", ["leaderboard", "rule", "unit", "x_kind", "x", "cfp", "lo", "hi", "n_targets"],
                      {"leaderboard": S.BOARDS, "x_kind": KINDS, "unit": ["points", "z"]})
    df = df[df.unit == a.unit]
    boards = [b for b in S.BOARDS if (df.leaderboard == b).any()]
    if not boards:
        raise SystemExit("no rows")
    u = "points" if a.unit == "points" else "z-units"
    fig, axs = S.newfig(a.text_width, 1.75 * len(boards) + 0.4, len(boards), 3)
    for i, b in enumerate(boards):
        for j, k in enumerate(KINDS):
            ax = axs[i][j]
            if not ((df.leaderboard == b) & (df.x_kind == k)).any():
                ax.axis("off")  # no such rows for this leaderboard (n_tasks: HELM only)
                continue
            for r in a.rules.split(","):
                d = df[(df.leaderboard == b) & (df.x_kind == k) & (df.rule == r)].sort_values("x")
                if d.empty:
                    continue
                lab, col, mk = S.rule_style(r)
                if k == "n_tasks":
                    ax.plot(d.x, d.cfp, color=col, marker=mk, ms=3, label=lab)
                    ax.fill_between(d.x, d.lo, d.hi, color=col, alpha=.15, lw=0)
                else:
                    ax.plot(d.x, d.cfp, ls="none", marker=mk, ms=2.6, mew=.4, color=col, alpha=.8, label=lab)
            ax.set_yscale("log")
            S.plain_log(ax, "y", minor_labels=True)
            if k == "rank":
                ax.set_xscale("log")
                S.plain_log(ax, "x", minor_labels=True)
            ax.set_xlabel({"gap": "gap to best rival (mean " + ("score" if a.unit == "points" else "z-score") + ")",
                           "rank": "target rank", "n_tasks": "number of tasks $n$"}[k])
            if j == 0:
                ax.set_ylabel(S.BOARDS[b][0].split(" (")[0].replace("Open LLM Leaderboard", "OLL") + "\ncost (" + u + ")")
    # legend in the empty OLL n-panel when there is one, else below
    empty = [ax for row in axs for ax in row if not ax.axison]
    h, l = axs[0][0].get_legend_handles_labels()
    if empty:
        empty[0].legend(h, l, loc="center", frameon=False, handlelength=1.4)
    else:
        S.legend_below(fig, axs[0][0], len(l))
    S.save(fig, a.out, "fig4_dose_response" + ("" if a.unit == "points" else "_z"), {"dose": meta, "unit": a.unit})


if __name__ == "__main__":
    main()
