"""Shared figure style: type sizes, widths and the method/regime colour map.

Sizes are set once here so every figure meets the venue's smallest type size at
the width the document places it at. NeurIPS 2026 (venue-repo, figtab-repo#4):
\linewidth 5.5 in, half-width panels 2.7 in; the venue states no floor for figure
text, we print at >= 8 pt (the venue aim is >= 7 pt) so figures must be placed at
natural size (no \includegraphics scaling below 1.0).
"""
import matplotlib as mpl

TEXT_WIDTH_IN = 5.5   # NeurIPS \linewidth; half-width panel: HALF_WIDTH_IN
HALF_WIDTH_IN = 2.7
MIN_PT = 8.0          # smallest printed type size (axis ticks, legends)

# Okabe-Ito: colour-blind safe; fixed per entity, never cycled by rank.
OKABE = {
    "black": "#000000", "orange": "#E69F00", "sky": "#56B4E9", "green": "#009E73",
    "yellow": "#F0E442", "blue": "#0072B2", "verm": "#D55E00", "purple": "#CC79A7",
}
REGIME_COLOR = {"iid": OKABE["blue"], "frontier": OKABE["verm"], "family": OKABE["green"]}
REF_COLOR = "#555555"   # random-subset-mean reference (=1.0) and margins
ORACLE_COLOR = "#888888"  # unattainable bounds are grey, dashed, never a method colour


def apply(width_in=TEXT_WIDTH_IN):
    mpl.rcParams.update({
        "figure.figsize": (width_in, width_in * 0.45),
        "font.family": "DejaVu Sans",
        "font.size": MIN_PT, "axes.labelsize": MIN_PT, "axes.titlesize": MIN_PT,
        "xtick.labelsize": MIN_PT, "ytick.labelsize": MIN_PT, "legend.fontsize": MIN_PT,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": 0.6, "lines.linewidth": 1.4, "lines.markersize": 4.5,
        "grid.color": "#dddddd", "grid.linewidth": 0.5, "axes.grid": True,
        "axes.axisbelow": True,
        "pdf.fonttype": 42, "ps.fonttype": 42,   # embed TrueType, no Type 3
        "savefig.bbox": "tight", "savefig.pad_inches": 0.005,
    })


# One colour + marker per estimator across all figures (never reused for another estimator).
# Keys are the estimator ids of results/*.csv ("est"); labels say what the estimator is in plain words.
METHOD = {
    "diff_src":  dict(color=OKABE["black"],  marker="o", label="diff-src (source $\\hat f$)"),
    "dsplit_lr": dict(color=OKABE["purple"], marker="s", label="split-sample low-rank $\\hat f$"),
    "diff_lr":   dict(color=OKABE["sky"],    marker="^", label="same-sample low-rank $\\hat f$"),
    "pred_lr":   dict(color=OKABE["orange"], marker="D", label="low-rank prediction only"),
    "ridge":     dict(color=OKABE["blue"],   marker="v", label="ridge on source answers"),
    "knn":       dict(color=OKABE["verm"],   marker="P", label="kNN on source answers"),
    "assessor":  dict(color=OKABE["green"],  marker="X", label="assessor"),
    "gpirt_lr":  dict(color="#8B5A2B",       marker="<", label="gp-IRT-style shrinkage"),
    "strat_ht":  dict(color="#882255",       marker="h", label="stratified mean (source difficulty strata, no model)"),
    "anchor_w":  dict(color="#B8A100",       marker=">", label="anchor-style, weighted (k-means/PCA)"),
}
EST_STYLE = {k: METHOD[k] for k in ("diff_src", "dsplit_lr", "diff_lr")}   # primary design-based family
REGIME_TITLE = {"iid": "iid holdout", "frontier": "frontier targets", "family": "family holdout"}

BENCH_LABEL = {"arc_challenge": "ARC-Challenge", "bbh": "BBH", "gpqa": "GPQA", "ifeval": "IFEval", "mmlu_pro": "MMLU-Pro",
               "musr": "MuSR", "openllm_math": "MATH (OpenLLM)", "commonsense": "Commonsense", "gsm": "GSM8K",
               "legalbench": "LegalBench", "math": "MATH (HELM)", "med_qa": "MedQA", "mmlu": "MMLU"}
BENCH_ORDER = list(BENCH_LABEL)   # OpenLLM (7) then HELM (6), as in Table 1


def legend_below(fig, handles, ncol, columnspacing=1.2, handletextpad=0.5):
    """Legend centred under the axes; ncol is lowered until the legend is no wider than the figure, so that the saved
    PDF keeps its natural width (the venue's 5.5 in) and type is not scaled down when the document places it."""
    for k in range(ncol, 0, -1):
        leg = fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=k, frameon=False,
                         columnspacing=columnspacing, handletextpad=handletextpad)
        fig.canvas.draw()
        if leg.get_window_extent().width <= fig.get_figwidth() * fig.dpi or k == 1:
            return leg
        leg.remove()


def save(fig, path):
    """Save tight, and refuse a figure wider than the text width: placed at \\linewidth it would be scaled below 8 pt."""
    bb = fig.get_tightbbox(fig.canvas.get_renderer())
    w = bb.width + 2 * mpl.rcParams["savefig.pad_inches"]
    if w > TEXT_WIDTH_IN + 0.003:
        raise SystemExit(f"{path}: {w:.2f} in wide after tight layout (extends {bb.x0:.2f} to {bb.x1:.2f} in), more than {TEXT_WIDTH_IN} in")
    fig.savefig(path)
