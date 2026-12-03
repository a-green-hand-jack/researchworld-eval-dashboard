"""Shared style, palette and data access for the figure/table generators.

Every script reads CSVs from EXP_AGG (default: results/agg of a checkout of experiment-repo)
and writes to OUT_FIG / OUT_TAB. Nothing is typed in by hand: all numbers come from the CSVs.
"""
import os
import subprocess
import numpy as np
import pandas as pd
import matplotlib as mpl
import matplotlib.pyplot as plt

EXP = os.environ.get("EXP_DIR", "/hutian/exp")
AGG = os.path.join(EXP, "results", "agg")
HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.normpath(os.path.join(HERE, ".."))
if os.path.basename(_ROOT) == "figures":  # layout in paper-repo: figures/scripts/
    _ROOT = os.path.dirname(_ROOT)
OUT_FIG = os.environ.get("OUT_FIG", os.path.join(_ROOT, "figures"))
OUT_TAB = os.environ.get("OUT_TAB", os.path.join(_ROOT, "tables"))
os.makedirs(OUT_FIG, exist_ok=True)
os.makedirs(OUT_TAB, exist_ok=True)

FULL_W = 5.5   # text width, inches
HALF_W = 2.7

mpl.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Liberation Serif", "Times New Roman", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "pdf.fonttype": 42, "ps.fonttype": 42,
    "font.size": 8, "axes.labelsize": 9, "axes.titlesize": 9,
    "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8,
    "axes.linewidth": 0.6, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "xtick.major.size": 2.5, "ytick.major.size": 2.5,
    "lines.linewidth": 1.1, "lines.markersize": 4,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": "#dddddd", "grid.linewidth": 0.4,
    "axes.axisbelow": True, "legend.frameon": False,
    "legend.handlelength": 2.2, "legend.columnspacing": 1.2,
    "figure.dpi": 150, "savefig.dpi": 300,
})

# Okabe-Ito; every selector also has its own marker and the key is shared by all figures
STYLE = {
    "random":       dict(color="#555555", marker="o", ls=(0, (1, 1.2)), label="random"),
    "aopt_comp":    dict(color="#0072B2", marker="o", ls="-",  label="A-opt-comp"),
    "aopt":         dict(color="#56B4E9", marker="v", ls="-",  label="A-opt"),
    "aopt_avail":   dict(color="#56B4E9", marker="v", ls="-",  label="A-opt (availability)"),
    "greedy_ridge": dict(color="#D55E00", marker="s", ls="-",  label="greedy-ridge"),
    "kmedoids":     dict(color="#009E73", marker="^", ls="-",  label="k-medoids"),
    "pivqr":        dict(color="#CC79A7", marker="D", ls="-",  label="pivoted QR"),
    "covered":      dict(color="#E69F00", marker="P", ls="-",  label="most-observed"),
    "oracle":       dict(color="black",   marker=None, ls="--", label="oracle (sees test scores)"),
    "cheapest":     dict(color="#E69F00", marker="P", ls="-",  label="cheapest-first"),
    "aopt_comp_cost": dict(color="#0072B2", marker="o", ls="-", label="cost-aware A-opt-comp"),
}


def read(name):
    return pd.read_csv(os.path.join(AGG, name))


def exp_commit():
    try:
        return subprocess.check_output(["git", "-C", EXP, "rev-parse", "HEAD"], text=True).strip()
    except Exception:
        return "unknown"


def save(fig, name):
    path = os.path.join(OUT_FIG, name + ".pdf")
    fig.savefig(path)           # fixed page size: no bbox_inches="tight"
    plt.close(fig)
    print("wrote", path)


def panel_tag(ax, s):
    ax.text(-0.02, 1.03, s, transform=ax.transAxes, fontsize=9, fontweight="bold",
            ha="right", va="bottom")


def logk_axis(ax, ks):
    ax.set_xscale("log")
    ticks = [k for k in (1, 2, 3, 5, 10, 20, 30, 40, 80) if k <= max(ks) and (k != 30 or max(ks) < 40)]
    ax.set_xticks(ticks)
    ax.get_xaxis().set_major_formatter(mpl.ticker.ScalarFormatter())
    ax.xaxis.set_minor_locator(mpl.ticker.NullLocator())
