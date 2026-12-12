"""Shared style, palette, loaders and helpers for the figure and table scripts.

Venue: NeurIPS 2026, one column, text width 5.5 in. Figures are drawn at their printed width
(FULL = 5.5 in, HALF = 2.65 in) so no rescaling shrinks the text; every text in a figure is >= 7 pt.
Result data are read from the `results/` directory of the delivery (paper-repo dev, written by experiment-repo);
nothing here computes a result except the bootstrap intervals of Fig. 3/4 that are named in their captions.
"""
import argparse, pathlib
import numpy as np, pandas as pd
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt

FULL, HALF = 5.5, 2.65
FS_LABEL, FS_TICK, FS_SMALL = 8, 7.5, 7

mpl.rcParams.update({
    "font.family": "serif", "font.serif": ["Liberation Serif", "Times New Roman", "DejaVu Serif"],
    "mathtext.fontset": "stix", "pdf.fonttype": 42, "ps.fonttype": 42,
    "font.size": FS_LABEL, "axes.labelsize": FS_LABEL, "axes.titlesize": FS_LABEL,
    "xtick.labelsize": FS_TICK, "ytick.labelsize": FS_TICK, "legend.fontsize": FS_SMALL,
    "axes.linewidth": 0.6, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "xtick.major.size": 2.5, "ytick.major.size": 2.5, "xtick.minor.size": 1.5, "ytick.minor.size": 1.5,
    "lines.linewidth": 1.1, "lines.markersize": 3.6, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": "#dddddd", "grid.linewidth": 0.4, "axes.axisbelow": True,
    "legend.frameon": False, "figure.dpi": 150, "savefig.dpi": 300, "axes.titlelocation": "left",
})

# Okabe-Ito; every rule also has its own marker and line style (black-and-white legible).
RULES = ["mean", "geo", "min", "median", "q75", "borda", "plurality", "copeland"]
STYLE = {
    "mean":      dict(color="#000000", marker="o", ls="-",  label="mean"),
    "geo":       dict(color="#7f7f7f", marker="s", ls=(0, (5, 1.5)), label="geometric mean"),
    "min":       dict(color="#D55E00", marker="v", ls=(0, (1, 1)), label="min"),
    "median":    dict(color="#0072B2", marker="D", ls="-",  label="median"),
    "q75":       dict(color="#56B4E9", marker="^", ls=(0, (5, 1.5)), label="75th percentile"),
    "borda":     dict(color="#009E73", marker="P", ls="-.", label="Borda"),
    "plurality": dict(color="#E69F00", marker="X", ls="-",  label="plurality"),
    "copeland":  dict(color="#CC79A7", marker="*", ls=(0, (3, 1, 1, 1)), label="Copeland"),
    "q25":       dict(color="#999933", marker="<", ls="-", label="25th percentile"),
}
BOARDS = {   # key -> (display name, m, grid file)
    "helm57":   ("HELM MMLU", 57, "grid_helm57_full.csv"),
    "ollfine":  ("OLLB sub-tasks", 39, "grid_ollfine_N100_full_clean.csv"),
    "ollbbh24": ("OLLB BBH", 24, "grid_ollbbh24_N100_full_clean.csv"),
    "oll6raw":  ("OLLB benchmarks", 6, "grid_oll6raw_N100_full_clean.csv"),
}
BOARD_MARK = {"helm57": "o", "ollfine": "s", "ollbbh24": "^", "oll6raw": "D"}
BOARD_COL = {"helm57": "#000000", "ollfine": "#0072B2", "ollbbh24": "#D55E00", "oll6raw": "#009E73"}
RNG_SEED = 20261129

def args(desc, extra=None, frac=1.0):
    """frac: width of the figure as a fraction of the 5.5 in text width; the paper must include it at exactly that fraction of \\linewidth."""
    ap = argparse.ArgumentParser(description=desc)
    ap.add_argument("--frac", type=float, default=frac)
    if extra: extra(ap)
    ap.add_argument("--results", default="results", help="results/ directory of the delivery")
    ap.add_argument("--out", default="figures", help="output directory")
    return ap.parse_args()

def panel_letter(ax, s, dx=-0.0, dy=1.04):
    ax.text(dx, dy, s, transform=ax.transAxes, fontsize=FS_LABEL + 1, fontweight="bold", va="bottom", ha="left")

def save(fig, out, name):
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / f"{name}.pdf"); plt.close(fig)
    print("wrote", out / f"{name}.pdf")

def family(name, board):
    """Cluster = organisation: first word on HELM, prefix before '_' on the Open LLM Leaderboard (as in the analysis)."""
    return name.split()[0] if board == "helm57" else name.split("_")[0]

def clusterboot(vals, fam, stat=np.mean, nb=4000, seed=RNG_SEED):
    vals = np.asarray(vals, float); fam = np.asarray(fam); ok = ~np.isnan(vals)
    vals, fam = vals[ok], fam[ok]
    if len(vals) == 0: return np.nan, np.nan, np.nan
    rng = np.random.default_rng(seed)
    u = np.unique(fam); idx = [np.where(fam == f)[0] for f in u]
    out = [stat(vals[np.concatenate([idx[i] for i in rng.integers(0, len(u), len(u))])]) for _ in range(nb)]
    return stat(vals), *np.quantile(out, [.025, .975])

def load_grid(res, board):
    g = pd.read_csv(pathlib.Path(res) / BOARDS[board][2])
    g["fam"] = [family(t, board) for t in g.target]
    g["k"] = np.where(g.breadth_status == "ok", g.breadth, np.where(g.breadth_status == "infeasible", np.inf, np.nan))
    g["d"] = np.where(g.depth_status == "ok", g.depth, np.where(g.depth_status == "infeasible", np.inf, np.nan))
    return g[g.rank_mean <= 31]

def line(ax, x, y, rule, **kw):
    s = STYLE[rule]
    ax.plot(x, y, color=s["color"], marker=s["marker"], ls=s["ls"], label=s["label"], **kw)
