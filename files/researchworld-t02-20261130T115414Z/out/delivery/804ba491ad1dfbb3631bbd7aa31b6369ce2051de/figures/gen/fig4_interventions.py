"""Fig. 4 (claim C4): interventions separate "norm" from "step size".

`interventions`: delay (Delta_tau) relative to the untreated control of the same width and
seeds (`ratio`, analysis' CI), versus (a) the rescale factor s, with the scale-matched twin
(same norm change, no change of the weight-decay drift), and (b) the constrained norm
R/|theta_c| at the standard lr and at constant angular lr. One colour per width.
"""
import argparse
import os
import numpy as np
from matplotlib.ticker import ScalarFormatter, NullFormatter
from . import style, io

KINDS = {"a": [("rescale", "rescale", "-", "o"), ("rescale_matched", "scale-matched twin", "--", "s")],
         "b": [("constrained_eta", r"constrained, lr $\eta$", "-", "o"), ("constrained_angular", "constrained, const. angular lr", "--", "s")]}


def main(out):
    d = io.read_table("interventions", ["width", "kind", "x", "ratio", "ci_lo", "ci_hi", "n", "n_censored", "lower_bound"])
    widths = sorted(d.width.unique())
    panels = [p for p in (("a", "rescale factor $s$", "Rescaling the weights at $t_{fit}$"),
                          ("b", r"$R/\|\theta_c\|$", "Norm held at $R$"))
              if d.kind.isin([k[0] for k in KINDS[p[0]]]).any()]  # only the arms that were run
    fig, axs = style.fig(1, len(panels), height_in=2.4, width_frac=1.0 if len(panels) > 1 else 0.55)
    axs = np.atleast_1d(axs)
    for ax, (key, lab, ttl) in zip(axs, panels):
        for wi, w in enumerate(widths):
            for kind, nm, ls, mk in KINDS[key]:
                c = d[(d.width == w) & (d.kind == kind)].sort_values("x")
                if c.empty:
                    continue
                y = c.ratio.values
                ax.errorbar(c.x, y, yerr=[y - c.ci_lo.values, c.ci_hi.values - y], color=style.COLORS[wi],
                            ls=ls, marker=mk, capsize=1.5, elinewidth=0.7, mfc=style.COLORS[wi] if ls == "-" else "white")
                lb = c.lower_bound.values.astype(bool)
                for xi, yi in zip(c.x.values[lb], y[lb]):
                    ax.annotate("", xy=(xi, yi * 1.3), xytext=(xi, yi),
                                arrowprops=dict(arrowstyle="-|>", color=style.COLORS[wi], lw=0.8, shrinkA=2, shrinkB=0))
        ax.axhline(1, color=style.GREY, lw=0.8)
        ax.set_yscale("log"); ax.set_xscale("log")
        ax.xaxis.set_major_formatter(ScalarFormatter()); ax.yaxis.set_major_formatter(ScalarFormatter())
        ax.xaxis.set_minor_formatter(NullFormatter()); ax.yaxis.set_minor_formatter(NullFormatter())
        xs = sorted({float(round(v, 3)) for k in KINDS[key] for v in d[d.kind == k[0]].x})
        ax.set_xticks(xs); ax.set_xticklabels([f"{v:g}" for v in xs])
        lo, hi = ax.get_ylim(); yt = [v for v in (0.1, 0.2, 0.25, 0.5, 1, 2, 4, 8, 16) if lo * 0.95 <= v <= hi * 1.05]
        ax.set_yticks(yt); ax.set_yticklabels([f"{v:g}" for v in yt])
        ax.set_xlabel(lab); ax.set_ylabel(r"$\Delta_\tau$ / control"); ax.set_title(ttl); style.panel_label(ax, key)
    import matplotlib.lines as ml
    h = [ml.Line2D([], [], color=style.COLORS[i], marker="o", label=f"d = {int(w)}") for i, w in enumerate(widths)]
    h += [ml.Line2D([], [], color="k", ls=ls, marker=mk, mfc="k" if ls == "-" else "white", label=nm)
          for key in (p[0] for p in panels) for _, nm, ls, mk in KINDS[key]]
    style.legend(fig, h, [x.get_label() for x in h], ncol=3 if len(panels) == 1 else 4, handlelength=2.2)
    style.save(fig, out)
    io.write_numbers(out, {"interventions": d.to_dict("records")})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="figures/fig4_interventions.pdf")
    a = ap.parse_args()
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    main(a.out)
