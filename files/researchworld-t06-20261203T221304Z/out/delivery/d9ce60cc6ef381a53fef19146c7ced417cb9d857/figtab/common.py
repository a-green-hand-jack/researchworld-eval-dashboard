import os
import numpy as np
import matplotlib.pyplot as plt
from . import style, data

OUT = os.environ.get("FIGTAB_OUT", "figures")


def claims_kstar(unit="vote", model_form="bt_half_win", action="removal"):
    c = data.load("claims.csv", ["claim_id", "dataset", "design", "unit", "model_form", "z", "N", "n_ij", "N_eff"])
    k = data.load("kstar.csv", ["claim_id", "dataset", "action", "k_lin", "tau", "tau_G", "verified"])
    df = k.merge(c, on=["claim_id", "dataset"], suffixes=("", "_c"))
    df = df[(df.unit == unit) & (df.model_form == model_form) & (df.action == action)]
    df = df.assign(absz=df.z.abs())
    return df


def save(fig, name):
    style.check_min_font(fig)
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    fig.savefig(path)
    plt.close(fig)
    return path


def design_legend(ax, designs, **kw):
    from matplotlib.lines import Line2D
    hs = [Line2D([], [], ls="", marker=style.DESIGN_MARKER[d], color=style.DESIGN_COLOR[d],
                 label=style.DESIGN_LABEL[d]) for d in designs]
    ax.legend(handles=hs, **kw)  # ax may be a Figure


def scatter_by_design(ax, df, x, y, alpha=0.5):
    for d, g in df.groupby("design"):
        ax.plot(g[x], g[y], ls="", marker=style.DESIGN_MARKER[d], color=style.DESIGN_COLOR[d],
                alpha=alpha, ms=3, mew=0.6, mfc="none" if d != "synthetic" else None)
