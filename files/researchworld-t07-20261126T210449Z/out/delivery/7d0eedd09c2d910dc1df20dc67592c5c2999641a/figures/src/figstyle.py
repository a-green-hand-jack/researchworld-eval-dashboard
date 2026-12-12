"""Shared rendering style: NeurIPS 2026 text block (5.5 in), figure text >= 7 pt at placed size."""
import matplotlib as mpl
from matplotlib.lines import Line2D

TEXT_W = 5.5          # in, \textwidth
FULL_W = 5.4          # in, 0.98\linewidth
HALF_W = 2.65         # in, two side by side
MIN_PT = 7.0          # smallest type placed in a figure

# Colour-blind-safe (Okabe-Ito + Tol); every series also gets its own marker, and the line style says the family
# fixed in advance: solid = corrected (uses items of the new model to correct the prediction), dashed = prediction-only.
CORRECTED = ["IRT + residual correction", "Regression (source solve rate)",
             "Regression (solve rate + frontier solve rate)", "Difference est. (raw source accuracy)",
             "Stratified design (frontier solve rate)", "Stratified design (solve rate)", "Post-stratified (solve rate)"]
PREDICTION_ONLY = ["IRT (random items)", "Anchor points", "Anchors + IRT"]
ORDER = CORRECTED + PREDICTION_ONLY + ["Random sample mean"]   # matched pair first in each family
_STY = {
    "IRT + residual correction": ("#0072B2", "o"),
    "Regression (source solve rate)": ("#009E73", "s"),
    "Regression (solve rate + frontier solve rate)": ("#000000", "^"),
    "Difference est. (raw source accuracy)": ("#56B4E9", "v"),
    "Stratified design (frontier solve rate)": ("#332288", "D"),
    "Stratified design (solve rate)": ("#44AA99", "X"),
    "Post-stratified (solve rate)": ("#999933", "P"),
    "IRT (random items)": ("#D55E00", "P"),
    "Anchor points": ("#CC79A7", "D"),
    "Anchors + IRT": ("#E69F00", "X"),
    "Random sample mean": ("#555555", "*"),
}
MATCHED_PAIR = ("IRT + residual correction", "IRT (random items)")


def family(m):
    return "prediction-only" if m in PREDICTION_ONLY else "corrected"


def method_style(m):
    col, mk = _STY[m]
    return dict(color=col, marker=mk, ls="--" if m in PREDICTION_ONLY else "-")


def style_for(methods):
    """Colour + line style + marker per method; fixed per method across all figures."""
    return {m: method_style(m) for m in methods}


def family_legend(fig, corrected, prediction_only, extra=(), **kw):
    """Two-column legend, one column per family, headers in bold; `extra` = Line2D handles appended to the second column.
    Matched-pair members are drawn heavier, as in the plots."""
    def H(m):
        return Line2D([], [], label=m, lw=2.2 if m in MATCHED_PAIR else 1.0, ms=4, **method_style(m))
    def head(t):
        return Line2D([], [], alpha=0, label=t)
    c1 = [head("Corrected (items of the new model correct the prediction)")] + [H(m) for m in corrected]
    c2 = [head("Prediction-only (source models alone predict)")] + [H(m) for m in prediction_only] + list(extra)
    k = max(len(c1), len(c2))
    c1 += [head("")] * (k - len(c1)); c2 += [head("")] * (k - len(c2))
    leg = fig.legend(c1 + c2, [h.get_label() for h in c1 + c2], loc="outside lower center", ncol=2, frameon=False,
                     fontsize=MIN_PT, handlelength=2.6, columnspacing=1.0, **kw)
    leg.get_texts()[0].set_fontweight("bold"); leg.get_texts()[k].set_fontweight("bold")
    return leg


def apply():
    mpl.rcParams.update({
        "pdf.fonttype": 42, "ps.fonttype": 42,          # TrueType, not Type 3
        "font.family": "serif", "font.serif": ["STIXGeneral"],
        "mathtext.fontset": "stix",
        "font.size": 8, "axes.labelsize": 8.5, "axes.titlesize": 8.5,
        "xtick.labelsize": MIN_PT, "ytick.labelsize": MIN_PT, "legend.fontsize": MIN_PT,
        "axes.linewidth": 0.6, "lines.linewidth": 1.3, "lines.markersize": 3.5,
        "axes.spines.top": False, "axes.spines.right": False,
        "figure.dpi": 150, "savefig.bbox": None, "figure.constrained_layout.use": True,
    })
