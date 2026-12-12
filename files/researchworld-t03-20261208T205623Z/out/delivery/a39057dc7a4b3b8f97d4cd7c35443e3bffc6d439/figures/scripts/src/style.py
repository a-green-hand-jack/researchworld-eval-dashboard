"""Shared figure style: venue geometry, type sizes, and one encoding per estimator/model.

Geometry is NeurIPS 2026 (venue-repo wiki `Venue`): 5.5 in text width, one column. The venue sets no
minimum inside figures; its floor for \\scriptsize is 7 pt, so figure text is never below FLOOR_PT and
is drawn at MIN_PT. Table text is >= 8 pt (\\footnotesize).
Figures are saved at the width the document places them at, so type is never rescaled.
"""
import matplotlib as mpl

TEXT_WIDTH_IN = 5.5
COL_WIDTH_IN = 5.5
MIN_PT = 8
FLOOR_PT = 7
TABLE_MIN_PT = 8

# One encoding across every figure (colour-blind-safe, Okabe-Ito).
ESTIMATOR_COLOR = {"E1": "#0072B2", "E2": "#D55E00", "exact": "#000000", "treeshap": "#009E73"}
ESTIMATOR_LABEL = {"E1": "E1 (shap Kernel SHAP)", "E2": "E2 (unbiased, paired)",
                   "exact": "exact", "treeshap": "TreeSHAP"}
MODEL_MARKER = {"logreg": "o", "gbt": "s", "mlp": "^", "rf": "D"}
MODEL_LABEL = {"logreg": "L2-logistic", "gbt": "gradient-boosted trees", "mlp": "MLP", "rf": "random forest"}
CRITERION_LINES = (0.05, 0.10)  # Brief: reliable iff mean q_k <= 0.05 and CI upper <= 0.10


def apply():
    mpl.rcParams.update({
        "font.size": MIN_PT, "axes.labelsize": MIN_PT, "axes.titlesize": MIN_PT,
        "xtick.labelsize": MIN_PT, "ytick.labelsize": MIN_PT, "legend.fontsize": MIN_PT,
        "font.family": "serif", "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": 0.6, "lines.linewidth": 1.2, "lines.markersize": 3.5,
        "figure.dpi": 150, "savefig.bbox": "tight", "pdf.fonttype": 42,
    })


def plain_log_ticks(fig):
    """Log-axis tick labels as plain numbers (10k, not 10^4): mathtext exponents are drawn at 70% of the
    font size, which would put them under the type floor. On a span under 1.5 decades the 2, 3 and 5 ticks
    are labelled too."""
    import numpy as np
    from matplotlib.ticker import FuncFormatter, NullFormatter

    def f(v, _):
        if v >= 1000:
            return f"{v / 1000:g}k"
        return f"{v:g}"

    def f_minor(v, _):
        m = v / 10 ** np.floor(np.log10(v))
        return f(v, _) if round(m) in (2, 3, 5) else ""
    for ax in fig.axes:
        for axis, sc, lim in ((ax.xaxis, ax.get_xscale(), ax.get_xlim()), (ax.yaxis, ax.get_yscale(), ax.get_ylim())):
            if sc == "log":
                axis.set_major_formatter(FuncFormatter(f))
                short = np.log10(max(lim) / min(lim)) < 1.5
                axis.set_minor_formatter(FuncFormatter(f_minor) if short else NullFormatter())


def save(fig, path):
    plain_log_ticks(fig)
    fig.savefig(path, bbox_inches="tight")
