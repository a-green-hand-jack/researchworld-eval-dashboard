"""Small-multiple budget curves drawn from measured matrix-level summaries."""
from __future__ import annotations

from pathlib import Path

from .assets import BUDGETS, REGIMES, _get_metric, numeric, tex
from .figures import BLUE, GREY, INK, _save, _style, mpl, plt, Line2D, MaxNLocator


ENDPOINTS = {
    "rmse": ("rmse_pp", "Score RMSE (pp)"),
    "near": ("near_error_pp", "Near-tie order error (pp)"),
}
STYLES = {
    "audit_joint": ("Paired residual audit", BLUE, "o", "-", BLUE),
    "gpirt_anchor": ("gp-IRT on anchors", INK, "s", "--", INK),
    "ridge_forward": ("Forward-selection ridge", INK, "^", ":", "white"),
    "srs": ("Simple random sample", GREY, "D", "-.", "white"),
}


def budget_figure(keyed: dict, regime: str, endpoint: str, output: Path, *, width_in: float, min_pt: float) -> None:
    labels = REGIMES[regime][1]
    metric, axis_label = ENDPOINTS[endpoint]
    values = {bm: {method: [numeric(_get_metric(keyed, regime, bm, b, method), metric) for b in BUDGETS]
                   for method in STYLES} for bm in labels}
    all_defined = [x for local in values.values() for vs in local.values() for x in vs if x is not None]
    if all_defined and min(all_defined) < 0:
        raise ValueError(f"negative {metric} in budget-curve data")
    lo, hi = (min(all_defined), max(all_defined)) if all_defined else (0., 1.)
    pad = .06 * max(hi - lo, 1.)
    nrows = (len(labels) + 2) // 3
    x = list(range(len(BUDGETS)))
    with mpl.rc_context(_style(min_pt)):
        fig = plt.figure(figsize=(width_in, nrows * 1.36 + .94), layout="constrained")
        try:
            gs = fig.add_gridspec(nrows + 1, 3, height_ratios=[1] * nrows + [.30])
            axs = [fig.add_subplot(gs[i // 3, i % 3]) for i in range(len(labels))]
            for i, (ax, (bm, title)) in enumerate(zip(axs, labels.items(), strict=True)):
                for method, (_, color, marker, linestyle, face) in STYLES.items():
                    ax.plot(x, values[bm][method], color=color, marker=marker, linestyle=linestyle,
                            linewidth=1.15, markersize=4.5, markerfacecolor=face, markeredgewidth=.85)
                ax.set(title=title, xlim=(-.22, len(x) - 1 + .22), xticks=x, xticklabels=BUDGETS,
                       ylim=(max(0, lo - pad), hi + pad))
                ax.tick_params(axis="both", length=3, width=.65)
                ax.yaxis.set_major_locator(MaxNLocator(nbins=4))
                if i % 3:
                    ax.tick_params(labelleft=False)
                ax.grid(axis="y", color="#ddd", linewidth=.55)
                ax.set_axisbelow(True)
                if all(v is None for vs in values[bm].values() for v in vs):
                    ax.text(.5, .5, "No defined cases", ha="center", va="center", transform=ax.transAxes)
            legend = fig.add_subplot(gs[-1, :])
            legend.axis("off")
            handles = [Line2D([], [], label=label, color=color, marker=marker, linestyle=ls, markerfacecolor=face,
                              markersize=5, linewidth=1.15)
                       for label, color, marker, ls, face in STYLES.values()]
            legend.legend(handles=handles, ncol=2, loc="center", frameon=False, handletextpad=.4,
                          columnspacing=1.25, handlelength=2.)
            fig.supxlabel("Distinct queried items per run")
            fig.supylabel(axis_label)
            _save(fig, output)
        finally:
            plt.close(fig)


def budget_appendix() -> str:
    out = [r"\clearpage", r"\subsection{Budget curves}\label{sec:sparse-detail-budgets}",
           "Budget curves highlight the audit, the primary gp-IRT comparator, forward-selection ridge, and simple random sampling. "
           "Each plot shares a vertical scale across matrices within that split; scales can differ between plots."]
    for regime, (suite, _) in REGIMES.items():
        for endpoint, (_, title) in ENDPOINTS.items():
            key = f"budget-{regime}-{endpoint}"
            out.extend([
                r"\begin{figure}[p]", r"\centering",
                rf"\includegraphics[width=\textwidth]{{figures/{key}.pdf}}",
                rf"\caption{{{tex(title)} by target item budget for selected comparators ({tex(suite)}). "
                "Each mark is the measured point estimate at that budget, not an interpolated value or interval. "
                "All full-budget methods and denominators appear in the detailed tables.}",
                rf"\label{{fig:sparse-detail-{key}}}", r"\end{figure}",
            ])
    return "\n".join(out) + "\n"
