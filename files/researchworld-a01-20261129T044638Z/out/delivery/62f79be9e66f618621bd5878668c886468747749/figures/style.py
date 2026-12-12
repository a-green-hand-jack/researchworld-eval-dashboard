"""Shared look of every figure: one colour, marker and line style per rule (same in all figures, readable in greyscale),
NeurIPS text width 5.5 in, text >= 7 pt at final size, embedded TrueType fonts."""
import os
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.environ.get("RESULTS_DIR", os.path.join(HERE, "..", "results"))
SUM = os.path.join(RES, "summary")
W = 5.5  # text width in inches

# Okabe-Ito colours; distinct marker and line style per rule so greyscale prints stay readable
RULES = ["mean", "zmean", "geo", "median", "min", "plural", "borda", "copeland"]
LABEL = {"mean": "mean", "zmean": "z-mean", "geo": "geometric", "median": "median", "min": "min",
         "plural": "plurality", "borda": "Borda", "copeland": "Copeland"}
COLOR = {"mean": "#000000", "zmean": "#6a6a6a", "geo": "#999999", "median": "#D55E00", "min": "#CC79A7",
         "plural": "#009E73", "borda": "#0072B2", "copeland": "#56B4E9"}
MARK = {"mean": "o", "zmean": "s", "geo": "D", "median": "^", "min": "v", "plural": "P", "borda": "X", "copeland": "*"}
LS = {"mean": "-", "zmean": (0, (5, 1)), "geo": (0, (1, 1)), "median": "-", "min": (0, (5, 1.5)), "plural": (0, (3, 1, 1, 1)),
      "borda": (0, (1, 1)), "copeland": (0, (5, 2, 1, 2))}
BOARD = {"helm": "HELM MMLU ($m{=}57$)", "olb_norm": "OLB-6 ($m{=}6$)", "olb_sub": "OLB-40 ($m{\\approx}40$)"}

mpl.rcParams.update({
    "pdf.fonttype": 42, "ps.fonttype": 42, "font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"],
    "mathtext.fontset": "stix", "font.size": 8, "axes.labelsize": 8, "axes.titlesize": 8, "xtick.labelsize": 7.5, "ytick.labelsize": 7.5,
    "legend.fontsize": 7.5, "axes.linewidth": 0.6, "xtick.major.width": 0.6, "ytick.major.width": 0.6, "xtick.major.size": 2.5,
    "ytick.major.size": 2.5, "lines.linewidth": 1.2, "lines.markersize": 4, "axes.spines.top": False, "axes.spines.right": False,
    "savefig.bbox": None, "figure.dpi": 150, "legend.frameon": False, "axes.titlelocation": "left", "axes.titlepad": 3,
})


def panel_tag(ax, s):
    ax.text(-0.02, 1.04, s, transform=ax.transAxes, fontsize=8.5, fontweight="bold", ha="right", va="bottom")


def save(fig, name):
    fig.savefig(os.path.join(HERE, name + ".pdf"))
    fig.savefig(os.path.join("/tmp", name + ".png"), dpi=200)
