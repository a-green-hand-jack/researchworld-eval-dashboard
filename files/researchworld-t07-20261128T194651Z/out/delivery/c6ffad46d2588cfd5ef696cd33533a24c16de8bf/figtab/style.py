"""Shared rendering conventions: sizes, colours and markers fixed per method so a method looks the same in every figure."""
import matplotlib as mpl

COL = 5.5   # NeurIPS 2026 text width (in), venue-repo#4
HALF = 2.65  # two panels, 0.2 in gap

# Smallest type is 8 pt at final size; figures are drawn at their placed width so no rescaling happens.
MIN_PT = 8

# Okabe-Ito (colour-blind safe); each method has its colour AND marker/linestyle.
METHODS = {
    "best_baseline":            ("best of five baselines", "#0B6623", "o", "--"),
    "best_existing_all":        ("best existing method", "#0B6623", "o", "--"),
    "random_mean":              ("random-subset mean",            "#000000", "o", "-"),
    "model_only":               ("Model-only (0 items)",   "#999999", "s", "--"),
    "reg_random":               ("random subset + regression", "#666666", "h", "-"),
    "aipw_published":           ("published AIPW", "#E69F00", "^", "-"),
    "aipw_crossfit":            ("cross-fitted AIPW",     "#B8860B", "*", "-"),
    "plugin_n":                 ("plug-in",  "#8C6D31", "p", ":"),
    "plugin_n1":                ("Plug-in, predictor from pilot only", "#BCA37F", "p", ":"),
    "strat_neyman":             ("Stratified, Neyman by source", "#B2DF8A", "d", ":"),
    "sel_s1_plugin":            ("Plug-in, stratified items (S1)", "#1B9E77", "s", "-"),
    "sel_s3_plugin":            ("Plug-in, learned items (S3)", "#7570B3", "^", "-"),
    "metabench":                ("metabench-style",        "#A6761D", "H", "-."),
    "strat_prop":               ("Stratified by source difficulty", "#66A61E", "d", "-."),
    "oracle_pi":                ("oracle π", "#E7298A", "x", ":"),
    "twophase_uniform":         ("two-phase (uniform π)",   "#0072B2", "v", "-"),
    "twophase_neyman_shared":   ("two-phase (source-derived π)",   "#D55E00", "D", "-"),
    "twophase_neyman_adaptive": ("Two-phase, optimised π (per-model)", "#CC79A7", "P", "-"),
    "purposive_dopt":           ("Purposive D-optimal + regr.", "#009E73", "X", "-."),
    "anchor":                   ("Anchor points",          "#56B4E9", "<", "-."),
    "irt_anchor":               ("IRT + anchors",          "#7B3294", ">", "-."),
}

SHORT = {"reg_random": "Random + regr.", "aipw_published": "AIPW (publ.)", "aipw_crossfit": "AIPW cross-fit", "plugin_n": "Plug-in", "metabench": "metabench", "strat_prop": "Stratified", "oracle_pi": "Oracle π", "irt_anchor": "IRT anchors",
         "random_mean": "random-subset mean", "model_only": "Model-only", "aipw_uniform": "AIPW unif.", "twophase_uniform": "2-phase unif.",
         "twophase_neyman_shared": "2-phase opt. (sh.)", "twophase_neyman_adaptive": "2-phase opt. (pm)", "purposive_dopt": "D-optimal", "anchor": "Anchor"}

def style_of(m):
    """style entry for a method id; ids carrying the floor (`twophase_neyman_shared_a0.2`) share the entry of the design"""
    return METHODS[m] if m in METHODS else METHODS[m.split("_a0.")[0]]

def set_widths(col, half=None):
    global COL, HALF
    COL = col
    HALF = half if half is not None else (col - 0.2) / 2

def apply():
    mpl.rcParams.update({
        "font.family": "Liberation Serif", "mathtext.fontset": "stix", "font.size": 9, "axes.labelsize": 9, "axes.titlesize": 9,
        "xtick.labelsize": MIN_PT, "ytick.labelsize": MIN_PT, "legend.fontsize": MIN_PT,
        "axes.spines.top": False, "axes.spines.right": False,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.bbox": "tight",
        "axes.grid": True, "grid.alpha": 0.25, "lines.linewidth": 1.4, "lines.markersize": 4,
    })
