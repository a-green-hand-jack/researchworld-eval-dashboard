"""Shared figure style: sizes, widths, palette, from the venue's values (venue-repo#2).

NeurIPS 2026 main track: one column, \\linewidth = 5.5 in; the venue states no minimum type size
inside figures; its recommendation is >= 7 pt at placed width, aiming at 8 pt. We build at the
placed width (no scaling in LaTeX) with 8 pt text; mathtext sub/superscripts come out smaller,
so mathtext indices are kept at 7 pt (apply() sets mathtext's shrink factor to 0.875).
"""
import matplotlib as mpl

TEXT_WIDTH_IN = 5.5      # \\linewidth
HALF_WIDTH_IN = 2.6      # two panels side by side (0.48 \\linewidth)
def placed(frac):
    """Figure width in inches for `\\includegraphics[width=frac\\linewidth]`: build at it, so LaTeX does not rescale."""
    return frac * TEXT_WIDTH_IN


MIN_PT = 8.0             # smallest type size at the placed width
MATH_PT = 10.0           # text with sub/superscripts: indices render at 70% (7 pt)

# Okabe-Ito colour-blind-safe palette; one fixed colour per model class / role, in all figures.
COLOR = {
    "lr": "#0072B2", "rf": "#D55E00", "xgb": "#CC79A7", "mlp": "#009E73",
    "run": "#0072B2", "ref": "#000000", "seed": "#D55E00", "background": "#009E73",
    "grey": "#7f7f7f",
}
MARKER = {"lr": "o", "rf": "s", "xgb": "D", "mlp": "^"}   # marker differs too: survives greyscale
MODEL_LABEL = {"lr": "LR", "rf": "RF", "xgb": "XGB", "mlp": "MLP"}   # keys as in experiment-repo results
DATASET_LABEL = {"german": "German Credit", "pima": "Pima", "gmsc": "GMSC", "acs": "ACS Income"}
EXPLAINER_LS = {"shap_default": "-", "shap_l1off": (0, (4, 2))}


def apply():
    # mathtext shrinks indices to 70% (5.6 pt at 8 pt); 0.875 keeps them at 7 pt, the venue's recommended minimum
    import matplotlib._mathtext as _mt
    _mt.SHRINK_FACTOR = 0.875
    mpl.rcParams.update({
        "font.family": ["Liberation Sans", "DejaVu Sans"],  # metric-compatible with the template's Helvetica
        "mathtext.fontset": "stixsans",
        "font.size": MIN_PT, "axes.labelsize": MIN_PT, "axes.titlesize": MIN_PT,
        "xtick.labelsize": MIN_PT, "ytick.labelsize": MIN_PT, "legend.fontsize": MIN_PT,
        "axes.linewidth": 0.6, "lines.linewidth": 1.2,
        "pdf.fonttype": 42, "ps.fonttype": 42,   # embed TrueType, text stays text
        "savefig.bbox": None,                    # keep the placed size exact
    })

# every dataset key in the result files, for tables and the d > 10 settings (Fig 2 draws only DATASET_LABEL's four)
LEVEL_LABEL = dict(DATASET_LABEL, german_oh="German, columns", arrhythmia="Arrhythmia")
SHORT_LABEL = dict(german="German", pima="Pima", gmsc="GMSC", acs="ACS", german_oh="German col.", arrhythmia="Arrhythmia")
