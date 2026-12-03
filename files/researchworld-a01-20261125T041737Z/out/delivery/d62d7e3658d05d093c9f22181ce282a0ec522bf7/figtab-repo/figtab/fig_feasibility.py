"""Fig. 3: cheap in points is not feasible or plausible in practice (OLL).
(a) Uplift percentile of the cost-optimal plan: for each rule the percentile, among the observed base->fine-tune uplifts, of the
plan's largest single-task uplift (uplift_pct_oll.csv, points, one marker per target of rank 1..20, the targets of summary.csv);
the line is the median over targets (equals uplift_pct_median of summary.csv, checked); dotted line q = 0.9, the plausible cap of (b).
(b) Fraction of targets (ranks 1..20) for which first place is reachable when no task may be raised above the q-quantile of the
observed uplifts, against q, per rule: pooled from the rank bins of feasibility.csv (1-5, 6-10, 11-20; counts = fraction x targets),
Wilson 95% interval recomputed for the pooled counts (mean and Borda only; targets share one field, so they are not independent).
Markers are shifted sideways so that rules at the same value stay visible. q = 1 is the largest observed uplift.
(c) Replay of observed uplifts (s1_replay.csv): fraction of the 549 observed uplift vectors that, applied to a target, make it first
(no rival strictly above) under the rule, against the scale of the vector; solid: targets of rank 2-10, dotted: rank 11-50;
band (mean and Borda, ranks 2-10): the file's bootstrap interval over targets."""
import matplotlib.pyplot as plt
import numpy as np

from figtab import style as S

RULES = ["mean", "median", "min", "max", "borda", "copeland", "plurality"]
REPLAY_RULES = ["mean", "median", "min", "max", "borda"]  # rules of uplift_pct_oll.csv and s1_replay.csv (not plurality, Copeland)
QS = ["0.5", "0.75", "0.9", "0.95", "best_observed"]
QLAB = ["0.5", "0.75", "0.9", "0.95", "1"]


def wilson(k, n, z=1.96):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(c - h, 0.0), min(c + h, 1.0)


def panel_uplift(ax, up, summ, rules):
    out = {}
    for i, r in enumerate(rules):
        lab, col, mk = S.rule_style(r)
        v = up[up.rule == r].sort_values("rank0")
        jit = np.linspace(-0.22, 0.22, len(v))
        ax.plot(i + jit, v.uplift_pct_max, mk, ms=2.6, color=col, ls="none", alpha=.8, zorder=3)
        med = v.uplift_pct_max.median()
        ax.hlines(med, i - 0.32, i + 0.32, color="k", lw=1.0, zorder=4)
        ref = summ[(summ.leaderboard == "oll") & (summ.rule == r) & (summ.unit == "points")].uplift_pct_median
        if len(ref) and abs(ref.iloc[0] - med) > 1e-9:
            raise SystemExit(f"median uplift percentile of {r} ({med}) differs from summary.csv ({ref.iloc[0]})")
        out[r] = float(med)
    ax.axhline(0.9, color="k", lw=.5, ls=":")
    ax.set_xticks(range(len(rules)), [S.rule_style(r)[0] for r in rules])
    ax.set_xlim(-0.6, len(rules) - 0.4)
    ax.set_ylim(-0.03, 1.03)
    ax.set_ylabel("uplift percentile of the plan")
    ax.set_title("(a) cost-optimal plans")
    return out


def panel_feas(ax, fe, rules, band_rules):
    fe = fe[fe.rank_hi <= 20]
    for m, r in enumerate(rules):
        lab, col, mk = S.rule_style(r)
        k, n = [], []
        for q in QS:
            d = fe[(fe.rule == r) & (fe.q == q)]
            if d.empty:
                k.append(np.nan)
                n.append(np.nan)
                continue
            k.append(float((d.feasible_frac * d.n_targets).round().sum()))
            n.append(float(d.n_targets.sum()))
        k, n = np.array(k), np.array(n)
        ok = ~np.isnan(k)
        x = np.arange(len(QS)) + (m - (len(rules) - 1) / 2) * 0.06
        ax.plot(x[ok], (k / n)[ok], color=col, marker=mk, ms=3, lw=.8, label=lab)
        if r in band_rules:
            w = np.array([wilson(a, b) if b == b else (np.nan, np.nan) for a, b in zip(k, n)])
            ax.fill_between(x[ok], w[ok, 0], w[ok, 1], color=col, alpha=.12, lw=0)
    ax.set_xticks(range(len(QS)), QLAB)
    ax.set_ylim(-0.03, 1.03)
    ax.set_xlabel("cap: uplift quantile q")
    ax.set_ylabel("feasible fraction of targets")
    ax.set_title("(b) first place under a cap")


def panel_replay(ax, s1, rules, band_rules):
    scales = sorted(s1.scale.unique())
    for r in rules:
        lab, col, mk = S.rule_style(r)
        for band, ls, fill in (("2-10", "-", True), ("11-50", ":", False)):
            d = s1[(s1.rule == r) & (s1.rank_band == band)].sort_values("scale")
            if d.empty:
                continue
            ax.plot(d.scale, d.frac_first, color=col, marker=mk if fill else None, ms=3, lw=.9 if fill else .8, ls=ls)
            if r in band_rules and fill:
                ax.fill_between(d.scale, d.lo, d.hi, color=col, alpha=.12, lw=0)
    ax.set_xscale("log", base=2)
    ax.set_xticks(scales, [f"{s:g}" for s in scales])
    ax.minorticks_off()
    ax.set_ylim(-0.03, 1.03)
    ax.set_xlabel("scale of the observed vector")
    ax.set_ylabel("fraction made first")
    ax.set_title("(c) observed uplifts replayed")


def main():
    p = S.parser(__doc__)
    p.add_argument("--rules", default=",".join(RULES))
    p.add_argument("--band-rules", default="mean,borda")
    a = p.parse_args()
    S.apply_rc(a.font_pt)
    up, m1 = S.load(a.results, "uplift_pct_oll", ["leaderboard", "rank0", "rule", "unit", "uplift_pct_max"], {"unit": ["points", "z"]})
    fe, m2 = S.load(a.results, "feasibility", ["leaderboard", "rule", "field", "rank_lo", "rank_hi", "q", "feasible_frac", "n_targets"],
                    {"leaderboard": S.BOARDS}, dtype={"q": str})
    s1, m3 = S.load(a.results, "s1_replay", ["leaderboard", "scale", "rank_band", "rule", "frac_first", "lo", "hi"])
    summ, m4 = S.load(a.results, "summary", ["leaderboard", "rule", "unit", "uplift_pct_median"])
    rules = [r for r in a.rules.split(",") if r in set(fe.rule)]
    rules_ac = [r for r in rules if r in set(s1.rule) and r in set(up.rule)]
    band = a.band_rules.split(",")
    up = up[(up.unit == "points") & (up.rank0 <= 20)]
    fe = fe[(fe.leaderboard == "oll") & (fe.field == "all")]
    s1 = s1[s1.leaderboard == "OLL"]
    fig, axs = S.newfig(a.text_width, 2.55, 1, 3)
    meds = panel_uplift(axs[0][0], up, summ, rules_ac)
    panel_feas(axs[0][1], fe, rules, band)
    panel_replay(axs[0][2], s1, rules_ac, band)
    h, l = axs[0][1].get_legend_handles_labels()
    solid = plt.Line2D([], [], color="k", lw=.9)
    dotted = plt.Line2D([], [], color="k", lw=.8, ls=":")
    fig.legend(h + [solid, dotted], l + ["ranks 2-10 (c)", "ranks 11-50 (c)"], loc="outside lower center", ncol=9, handlelength=1.2,
               columnspacing=0.7, handletextpad=0.3)
    S.save(fig, a.out, "fig3_feasibility", {"uplift_pct_oll": m1, "feasibility": m2, "s1_replay": m3, "summary": m4, "rules_b": rules, "rules_ac": rules_ac,
                                             "median_uplift_percentile": meds})


if __name__ == "__main__":
    main()
