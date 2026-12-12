"""Show heterogeneity over fits from the analysis owner's per-panel risk file."""
from __future__ import annotations

import math
from pathlib import Path

from .assets import OPEN, PRIMARY_BUDGET, count, index, numeric
from .figures import BLUE, INK, MARKERS, RISK, _risk_axes, _save, _style, mpl, plt, Line2D


def panel_figure(records: list[dict], output: Path, *, width_in: float, min_pt: float) -> dict[str, str]:
    selected = [r for r in records if r["regime"] == "publisher" and count(r, "budget") == PRIMARY_BUDGET
                and r["method"] in ("audit_lambda1", "audit_joint")]
    keyed = index(selected, "benchmark", "endpoint", "method", "fold")
    if len(keyed) != len(OPEN) * 2 * 2 * 5:
        raise ValueError("expected the variants and endpoints for all five held-out panels per benchmark")
    with mpl.rc_context(_style(min_pt)):
        fig = plt.figure(figsize=(width_in, .52 * width_in + .3), layout="constrained")
        try:
            gs = fig.add_gridspec(2, 2, height_ratios=[4.7, 1])
            legend = fig.add_subplot(gs[1, :])
            legend.axis("off")
            scales = {}
            for j, (endpoint, title) in enumerate(RISK):
                ax = fig.add_subplot(gs[0, j])
                coordinates = []
                for bm, marker in zip(OPEN, MARKERS, strict=True):
                    for fold in range(5):
                        a, b = (keyed[(bm, endpoint, m, str(fold))] for m in ("audit_lambda1", "audit_joint"))
                        n = count(b, "n_cases")
                        if n != count(a, "n_cases"):
                            raise ValueError(f"{bm}/{fold}/{endpoint}: different same-core support")
                        if not n:
                            continue
                        x = numeric(b, "core_bias2_pp2", required=True)
                        if not math.isclose(x, numeric(a, "core_bias2_pp2", required=True), rel_tol=1e-10, abs_tol=1e-12):
                            raise ValueError(f"{bm}/{fold}/{endpoint}: different core errors")
                        y = numeric(b, "exact_audit_var_pp2", required=True)
                        if min(x, y) < 0:
                            raise ValueError(f"{bm}/{fold}/{endpoint}: negative squared error or variance")
                        coordinates.extend([x, y])
                        ax.plot(x, y, marker, mfc="white", mec=BLUE, ms=6, mew=1.05, zorder=3)
                scales[endpoint] = _risk_axes(ax, title, coordinates)
                if scales[endpoint] == "log":
                    ax.set_title(f"{title} (log axes)")
                ax.set_xlabel(r"Core-only squared error (pp\texttwosuperior{})")
            fig.supylabel(r"Exact audit variance (pp\texttwosuperior{})")
            handles = [Line2D([], [], color=INK, marker=m, linestyle="none", label=label, ms=6)
                       for m, label in zip(MARKERS, OPEN.values(), strict=True)]
            legend.legend(handles=handles, ncol=4, loc="center", frameon=False,
                          columnspacing=1.1, handlelength=1.0, handletextpad=.35)
            _save(fig, output)
            return scales
        finally:
            plt.close(fig)


def panel_appendix() -> str:
    return "\n".join([
        r"\begin{figure}[p]", r"\centering",
        r"\includegraphics[width=\textwidth]{figures/same-core-panels.pdf}",
        r"\caption{Fold-level same-core risk, publisher holdout at 32 items. Each symbol is one benchmark--fold panel, "
        "with tuned power and joint allocation counts fixed; points average held-out rows or eligible near pairs separately. "
        "The diagonal is equal conditional expected squared error to the unscaled core-only estimator. "
        "Scales and eligible populations can differ between the score and gap endpoints. "
        "Panels with no eligible cases are omitted. The plotted quantities are not realized order losses.}",
        r"\label{fig:sparse-detail-same-core-panels}", r"\end{figure}", "",
    ])
