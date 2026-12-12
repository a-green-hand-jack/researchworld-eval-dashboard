"""Shared style: NeurIPS one-column kit (text width 5.5 in), Times-compatible serif, text >= 7 pt at printed size."""
import matplotlib as mpl

FULL = 5.5  # inches, \linewidth
HALF = 2.64  # 0.48 \linewidth

# Okabe-Ito, colour-blind safe; each selector also gets its own marker and line style (greyscale legible)
SEL = {
    "random": dict(color="#000000", marker="o", ls=(0, (1, 1)), label="random"),
    "facility": dict(color="#0072B2", marker="s", ls="-", label="facility"),
    "kmedoids": dict(color="#009E73", marker="^", ls="--", label="k-medoids"),
    "pivqr": dict(color="#D55E00", marker="v", ls="-.", label="pivoted QR"),
    "aopt": dict(color="#CC79A7", marker="D", ls=(0, (5, 1, 1, 1, 1, 1)), label="leverage greedy"),
}
PRED = {"ridge": "ridge", "knn": "kNN"}


def setup():
    mpl.rcParams.update({
        "pdf.fonttype": 42, "ps.fonttype": 42,
        "font.family": "serif", "font.serif": ["Liberation Serif", "Times New Roman", "DejaVu Serif"],
        "mathtext.fontset": "stix",
        "font.size": 8, "axes.labelsize": 8, "axes.titlesize": 8,
        "xtick.labelsize": 7.5, "ytick.labelsize": 7.5, "legend.fontsize": 7.5,
        "axes.linewidth": 0.6, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
        "xtick.major.size": 2.5, "ytick.major.size": 2.5,
        "lines.linewidth": 1.1, "lines.markersize": 3.6,
        "axes.spines.top": False, "axes.spines.right": False,
        "legend.frameon": False, "figure.dpi": 150, "savefig.dpi": 300,
        "axes.grid": True, "grid.color": "#dddddd", "grid.linewidth": 0.4,
        "axes.axisbelow": True,
    })


def panel_label(ax, s):
    ax.text(0.0, 1.04, s, transform=ax.transAxes, fontsize=8.5, fontweight="bold", va="bottom", ha="left")
