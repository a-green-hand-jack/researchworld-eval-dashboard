"""Appendix figure A2 (feasibility by target-rank bin and cap, both leaderboards): feasible fraction of targets (first place reachable under the cap) by target-rank bin, per rule.
Rows: leaderboards. Columns: three caps per leaderboard (HELM: uniform cap of u points on every task; OLL: plausible-uplift
quantile q of 549 observed base->fine-tune pairs). Line: field --field (default 'all'). Band (mean and Borda only):
Wilson 95% interval over the targets of the bin (lo-hi columns; targets share the field, so they are not independent).
Markers are shifted sideways within a bin so that rules at the same value stay visible. Input: feasibility.csv."""
import matplotlib.pyplot as plt
import numpy as np

from figtab import style as S

CAPS = {"helm_mmlu": ["u2", "u5", "u10"], "oll": ["0.5", "0.9", "0.95"]}


def cap_title(b, c):
    return f"cap {c[1:]} points per task" if b == "helm_mmlu" else f"cap: uplift quantile q={c}"


def main():
    p = S.parser(__doc__)
    p.add_argument("--boards", default="helm_mmlu,oll")
    p.add_argument("--rules", default="mean,median,min,max,borda,pow2")
    p.add_argument("--band-rules", default="mean,borda")
    p.add_argument("--field", default="all")
    a = p.parse_args()
    S.apply_rc(a.font_pt)
    df, meta = S.load(a.results, "feasibility",
                      ["leaderboard", "rule", "field", "rank_lo", "rank_hi", "q", "feasible_frac", "lo", "hi", "n_targets"],
                      {"leaderboard": S.BOARDS}, dtype={"q": str})
    boards = [b for b in a.boards.split(",") if b in set(df.leaderboard)]
    rules = [r for r in a.rules.split(",") if r in set(df.rule)]
    fig, axs = S.newfig(a.text_width, 1.8 * len(boards) + 0.7, len(boards), 3, sharey=True)
    for i, b in enumerate(boards):
        d0 = df[(df.leaderboard == b) & (df.field == a.field)]
        bins = d0[["rank_lo", "rank_hi"]].drop_duplicates().sort_values("rank_lo").to_records(index=False)
        labels = [f"{lo}–{hi}" for lo, hi in bins]
        for j, c in enumerate(CAPS[b]):
            ax = axs[i][j]
            for m, r in enumerate(rules):
                lab, col, mk = S.rule_style(r)
                d = d0[(d0.rule == r) & (d0.q == c)].sort_values("rank_lo")
                if d.empty:
                    continue
                x = np.array([[lo for lo, _ in bins].index(v) for v in d.rank_lo]) + (m - (len(rules) - 1) / 2) * 0.07
                ax.plot(x, d.feasible_frac, color=col, marker=mk, ms=3, lw=.8, label=lab)
                if r in a.band_rules.split(","):
                    ax.fill_between(x, d.lo, d.hi, color=col, alpha=.12, lw=0)
            ax.set_xticks(range(len(bins)), labels)
            ax.set_ylim(-0.03, 1.03)
            ax.set_title(cap_title(b, c))
            if j == 0:
                ax.set_ylabel("feasible fraction\n" + S.BOARDS[b][0].split(" (")[0].replace("Open LLM Leaderboard", "OLL"))
            if i == len(boards) - 1:
                ax.set_xlabel("target rank bin")
            ax.tick_params(axis="x", labelsize=a.font_pt)
    S.legend_below(fig, axs[0][0], len(rules))
    S.save(fig, a.out, "figA2_feasibility_bins" + ("" if a.field == "all" else "_" + a.field),
           {"feasibility": meta, "caps": CAPS, "rules": rules, "field": a.field})


if __name__ == "__main__":
    main()
