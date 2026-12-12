"""Appendix figure (E4 controls). (a) positive control: configs with known true accuracy, the naive gap against SE x E[max of K iid normals];
(b) negative control: null pool (all configs equal) coverage of each protocol's interval, K = 1 (no selection) and K > 1.
Source: results/controls.json (analysis role)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import matplotlib.ticker

FILE = "controls.json"


def main():
    style.apply()
    c = json.load(open(path(FILE)))
    pos = pd.DataFrame(c["positive"]); pos["src_row"] = np.arange(len(pos)); neg = pd.DataFrame(c["null_pool"]); neg["src_row"] = np.arange(len(neg))
    fig, axs = plt.subplots(1, 2, figsize=(style.TEXT_W, 2.3), layout="constrained", gridspec_kw={"width_ratios": [1, 1.1]})
    ax = axs[0]
    for i, K in enumerate(sorted(pos.K.unique())):
        g = pos[pos.K == K]
        ax.errorbar(pts(g.gaussian_prediction), pts(g.gap_mean), yerr=pts(1.96 * g.gap_se), color=style.COLORS[i], marker=style.MARKERS[i], ls="none", ms=3.5,
                    capsize=1.2, elinewidth=0.6, label=f"K={K}")
    lo, hi = pts(pos.gaussian_prediction.min()) / 1.3, pts(pos.gaussian_prediction.max()) * 1.3
    ax.plot([lo, hi], [lo, hi], color="black", lw=0.7)
    ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlim(lo, hi); ax.set_ylim(lo, hi); ax.set_aspect("equal", "box")
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}")); ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
    ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter()); ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_xlabel("SE $\\times$ E[max of K normals] (points)"); ax.set_ylabel("measured naive gap (points)"); ax.legend(loc="upper left")
    ax = axs[1]
    prots = [p for p in ["naive", "bonferroni", "maxt", "akm_cond", "akm_hybrid", "holdout"] if p in set(neg.protocol)]
    Ks = sorted(neg.K.unique())
    for i, K in enumerate(Ks):
        g = neg[neg.K == K]
        r = [g[g.protocol == p].iloc[0] for p in prots]; c = np.array([x.cov2 for x in r]); nr = np.array([x.n_reps for x in r]); lo, hi = wilson(c * nr, nr)
        ax.errorbar(c, np.arange(len(prots)) + 0.2 * (i - (len(Ks) - 1) / 2), xerr=[c - lo, hi - c], color=style.COLORS[i], marker=style.MARKERS[i], ls="none", ms=3.5,
                    capsize=1.0, elinewidth=0.6, label=f"K={K}")
    ax.axvline(0.9, color="black", lw=0.7, ls="--"); ax.set_yticks(range(len(prots))); ax.set_yticklabels([PROTO_LABEL[p] for p in prots]); ax.invert_yaxis()
    ax.set_xlabel("coverage of the nominal 90 % interval, null pool"); ax.grid(axis="y", alpha=0); ax.legend(loc="lower left")
    panel_label(axs[0], "(a)"); panel_label(axs[1], "(b)")
    plotted = pd.concat([pos.assign(panel="a"), neg.assign(panel="b")], ignore_index=True).assign(src_file=FILE)
    save_figure(fig, "fig_E4_controls", plotted, [FILE])
    # numbers a caption or the text may quote, computed here from the file (never copied by hand)
    pos["z"] = (pos.gap_mean - pos.gaussian_prediction) / pos.gap_se
    facts = dict(source=FILE, positive_points=len(pos), positive_max_abs_ratio_dev=float((pos.gap_mean / pos.gaussian_prediction - 1).abs().max()),
                 positive_max_abs_z=float(pos.z.abs().max()), positive_reps=int(pos.n_reps.min()),
                 null_reps=int(neg.n_reps.min()), null_coverage={f"{r.protocol}@K={r.K}": float(r.cov2) for r in neg.itertuples()})
    json.dump(facts, open(os.path.join(OUT_FIG, "fig_E4_controls.facts.json"), "w"), indent=1)


if __name__ == "__main__":
    import matplotlib.ticker
    main()
