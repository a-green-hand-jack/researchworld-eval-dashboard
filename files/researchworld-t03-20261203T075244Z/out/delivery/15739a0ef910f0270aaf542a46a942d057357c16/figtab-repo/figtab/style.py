"""Shared figure style: venue sizes, validated categorical palette, helpers.

Venue-dependent values are set here once; change VENUE when paper-repo fixes it.
"""
import matplotlib as mpl
import matplotlib.pyplot as plt

# text width (in) and smallest permitted type (pt) at placed size; set from the venue's template
VENUE = {"textwidth": 5.5, "colwidth": 5.5, "min_pt": 7.0}
W = VENUE["textwidth"]

# categorical slots 1-3 and 5 of the validated default palette (light mode), fixed order per entity
BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = (
    "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948")
INK, INK2, GRID = "#0b0b0b", "#52514e", "#d9d8d4"
# one colour + marker + linestyle per entity, never by rank
EXPLAINER = {
    "kernel": dict(color=BLUE, marker="o", ls="-", label="KernelSHAP"),
    "permutation": dict(color=ORANGE, marker="s", ls="--", label="PermutationSHAP"),
    "mc": dict(color=GREEN, marker="^", ls=":", label="MC-Shapley"),
    "unbiased_kernel": dict(color=VIOLET, marker="D", ls="-.", label="Unbiased KernelSHAP"),
    "leverage": dict(color=RED, marker="v", ls=(0, (5, 1, 1, 1)), label="Leverage SHAP"),
}


# E1 datasets (probability output, exact reference by enumeration); Arrhythmia (E5) has its own figure F8
E1_DATASETS = ["pima", "acs_income", "acs_employment", "german"]

MODEL = {
    "lr": dict(color=BLUE, marker="o", label="LR"),
    "rf": dict(color=GREEN, marker="^", label="RF"),
    "xgb": dict(color=ORANGE, marker="s", label="XGB"),
    "mlp": dict(color=VIOLET, marker="D", label="MLP"),
}


def apply():
    mpl.rcParams.update({
        "font.family": "serif", "font.serif": ["DejaVu Serif"], "mathtext.fontset": "dejavuserif",
        "font.size": 8, "axes.labelsize": 8, "axes.titlesize": 8, "xtick.labelsize": 7.5,
        "ytick.labelsize": 7.5, "legend.fontsize": 7.5, "figure.dpi": 150,
        "axes.edgecolor": INK2, "axes.labelcolor": INK, "text.color": INK,
        "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False,
        "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5,
        "lines.linewidth": 1.2, "lines.markersize": 4, "legend.frameon": False,
        "pdf.fonttype": 42, "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
    })


def check_min_font(fig, min_pt=None):
    """Raise if any text in `fig` is below the venue minimum (figure saved at its placed width)."""
    min_pt = min_pt or VENUE["min_pt"]
    fig.canvas.draw()
    small = [(t.get_text(), t.get_fontsize()) for t in fig.findobj(mpl.text.Text)
             if t.get_text().strip() and t.get_visible() and t.get_fontsize() < min_pt]
    if small:
        raise ValueError(f"text below {min_pt} pt: {small[:5]}")


def save_checked(fig, path, max_w=None):
    """Save and verify the saved PDF is not wider than the venue text width (else LaTeX would shrink the type)."""
    import subprocess, re
    fig.savefig(path)
    info = subprocess.run(["pdfinfo", str(path)], capture_output=True, text=True).stdout
    w_pt = float(re.search(r"Page size:\s+([\d.]+) x", info).group(1))
    if w_pt / 72 > (max_w or W) + 0.02:
        raise ValueError(f"{path}: width {w_pt/72:.2f} in exceeds {(max_w or W)} in")
