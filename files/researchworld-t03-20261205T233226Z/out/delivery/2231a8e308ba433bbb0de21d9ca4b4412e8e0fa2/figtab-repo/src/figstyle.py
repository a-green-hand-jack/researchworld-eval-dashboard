"""Shared look of every figure: sizes, fonts, colours, markers.

Figures are drawn at the width the paper places them at (no rescaling in LaTeX),
so the type sizes here are the sizes the reader sees. The venue's numbers go in
VENUE below (taken from paper-repo template/REQUIREMENTS.md).
"""
import matplotlib as mpl

# NeurIPS 2026 (template/REQUIREMENTS.md): text block 5.5 in, side-by-side panels ~2.7 in, text in figures >= 7 pt at final size
VENUE = {"text_width_in": 5.5, "half_width_in": 2.7, "min_font_pt": 7.0}

# Okabe-Ito (colour-blind safe); one fixed colour per entity, never per rank.
MODEL_COLOR = {"lr": "#0072B2", "rf": "#D55E00", "gb": "#009E73", "mlp": "#CC79A7"}
MODEL_MARKER = {"lr": "o", "rf": "s", "gb": "^", "mlp": "D"}
DATASET_MARKER = {"german": "*", "pima": "o", "acs": "s"}
# claim, estimator, dataset and model names are those of experiment-repo results/setting_level.csv
CLAIM_COLOR = {"top1": "#0072B2", "topk3": "#009E73", "rbo": "#E69F00",
               "rank3exact": "#8C6D00", "sign": "#CC79A7", "signall": "#7A3F63",
               "rel_l2_le_0.10": "#D55E00", "topk5": "#56B4E9"}
CLAIM_STYLE = {"top1": "-", "topk3": "--", "rbo": "-.", "rank3exact": (0, (1, 1)),
               "sign": ":", "signall": (0, (3, 1, 1, 1)), "rel_l2_le_0.10": (0, (5, 2)), "topk5": "--"}
CLAIM_MARKER = {"top1": "o", "topk3": "s", "rbo": "^", "rank3exact": "v",
                "sign": "D", "signall": "P", "rel_l2_le_0.10": "X", "topk5": "<"}
CLAIM_LABEL = {"top1": "top-1 feature", "topk3": "top-3 set", "rbo": "top-3 order (RBO)",
               "rank3exact": "top-3 exact order", "sign": "sign", "signall": "all signs",
               "rel_l2_le_0.10": "rel. L2 \u2264 0.10", "topk5": "top-5 set"}
EST_LABEL = {"kernel_paired": "paired KernelSHAP", "kernel_paired_cl": "paired KernelSHAP, Covert\u2013Lee",
             "permutation_antithetic": "antithetic permutation", "kernel_default": "library default KernelSHAP"}
DATASET_LABEL = {"german": "German (d=20)", "pima": "Pima (d=8)", "acs": "ACS (d=10)"}
DATASET_D = {"german": 20, "pima": 8, "acs": 10}
MODEL_LABEL = {"lr": "LR", "rf": "RF", "gb": "GB", "mlp": "MLP"}
# estimator codes of the h1_/h2_/e4a_/cert_ files -> names of setting_level.csv
EST_CODE = {"ks": "kernel_paired", "ks_cl": "kernel_paired_cl", "perm": "permutation_antithetic", "lib": "kernel_default"}
EST_CODE_OF = {v: k for k, v in EST_CODE.items()}
EST_COLOR = {"kernel_paired": "#222222", "kernel_paired_cl": "#E69F00", "permutation_antithetic": "#56B4E9",
             "kernel_default": "#999999"}
EST_MARKER = {"kernel_paired": "o", "kernel_paired_cl": "s", "permutation_antithetic": "^", "kernel_default": "D"}
EST_STYLE = {"kernel_paired": "-", "kernel_paired_cl": "--", "permutation_antithetic": ":", "kernel_default": "-."}
DATASETS = ["german", "pima", "acs"]
MODELS = ["lr", "rf", "gb", "mlp"]
INK = "#222222"
GRID = "#DDDDDD"


def apply(min_font_pt=None):
    f = float(min_font_pt or VENUE["min_font_pt"] + 1)  # body 8 pt; nothing drawn below min_font_pt
    mpl.rcParams.update({
        "font.family": "sans-serif",
        "font.size": f, "axes.labelsize": f, "axes.titlesize": f,
        "xtick.labelsize": f, "ytick.labelsize": f, "legend.fontsize": f,
        "figure.titlesize": f,
        "axes.edgecolor": INK, "axes.labelcolor": INK, "text.color": INK,
        "xtick.color": INK, "ytick.color": INK,
        "axes.linewidth": 0.6, "lines.linewidth": 1.3, "lines.markersize": 4.5,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5,
        "axes.axisbelow": True,
        "legend.frameon": False,
        "pdf.fonttype": 42, "ps.fonttype": 42,  # embedded TrueType, no Type 3
        "savefig.bbox": None,  # keep the drawn size exactly
        "figure.dpi": 100,
    })


def size(width="full", aspect=0.6):
    w = VENUE["text_width_in"] if width == "full" else VENUE["half_width_in"]
    return (w, w * aspect)
