"""Shared helpers for the figure/table scripts: style, aggregation over worlds, summary numbers."""
import json, os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .load import load, t_ci

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
FIGS = os.path.join(ROOT, "paper", "figs")
TABS = os.path.join(ROOT, "paper", "tables")
SUMMARY = os.path.join(ROOT, "results", "summary.json")
os.makedirs(FIGS, exist_ok=True)
os.makedirs(TABS, exist_ok=True)

# categorical slots of the validated reference palette (light mode), fixed order
C = dict(blue="#2a78d6", orange="#eb6834", aqua="#1baf7a", magenta="#e87ba4", violet="#6250d6", red="#e34948",
         yellow="#eda100", green="#008300", gray="#52514e")
EST_STYLE = {  # estimator -> (label, colour, marker, linestyle)
    "dm": ("Diff. in means", C["gray"], "s", ":"),
    "haj_q1": ("Hajek (q=1)", C["yellow"], "v", "-."),
    "haj_q75": ("Hajek (q=.75)", C["orange"], "^", "-."),
    "ols_rho": ("OLS (Z, rho)", C["blue"], "o", "-"),
    "ols_cnt": ("OLS (Z, count)", C["aqua"], "o", "-"),
    "ols_2hop": ("OLS (+2-hop)", C["violet"], "D", "-"),
    "ols_quad": ("OLS quad", C["magenta"], "P", "-"),
    "ols_rich": ("OLS rich", C["red"], "X", "-"),
    "lasso": ("Lasso library", C["green"], "<", "--"),
    "gbm": ("Grad. boosting", C["violet"], ">", "--"),
}
MECH_LABEL = dict(lim1="linear", count="count", pow2="convex ($\\rho^2$)", pow05="concave ($\\sqrt{\\rho}$)",
                  sigm="threshold", synergy="synergy", twohop="two-hop", equil="equilibrium")
GRAPH_LABEL = dict(er="ER", sbm="SBM", ba="BA", ws="WS", egofb="ego-FB", stanford3="Stanford3")

plt.rcParams.update({
    "font.size": 8, "axes.titlesize": 8, "axes.labelsize": 8, "legend.fontsize": 7, "xtick.labelsize": 7,
    "ytick.labelsize": 7, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": "#e4e3df", "grid.linewidth": 0.5, "lines.linewidth": 1.3, "lines.markersize": 4,
    "figure.dpi": 150, "savefig.bbox": "tight", "pdf.fonttype": 42, "axes.axisbelow": True,
})


def add_rel(df):
    """Relative metrics: error scaled by |GATE| of the world."""
    df = df.copy()
    df["rrmse"] = np.sqrt(df["mse"]) / df["gate"].abs()
    df["rbias"] = df["bias"] / df["gate"].abs()
    df["rsd"] = df["sd"] / df["gate"].abs()
    return df


def group(df, by, metric="rrmse", pooled_mse=True):
    """Per group: estimate over worlds (pooled root-mean-square for RMSE-type metrics, else mean) + 95% t interval over worlds."""
    out = []
    for k, g in df.groupby(by, dropna=False):
        r = dict(zip(by, k if isinstance(k, tuple) else (k,)))
        r["worlds"] = len(g)
        if metric in ("rrmse", "rmse"):
            col = (g["mse"] / g["gate"].abs() ** 2) if metric == "rrmse" else g["mse"]
            r["est"] = float(np.sqrt(col.mean()))
            lo, hi = t_ci(col, "sqrt")
            r["lo"], r["hi"] = lo, hi
        else:
            r["est"] = float(g[metric].mean())
            r["lo"], r["hi"] = t_ci(g[metric])
        for c in ("th_floor", "th_rmse_pred", "fail_rate", "cover", "cover_cr", "se_mean", "gate", "bias", "sd"):
            if c in g and g[c].notna().any():
                r[c] = float(g[c].mean())
        out.append(r)
    return pd.DataFrame(out)


def save_fig(fig, name):
    path = os.path.join(FIGS, name)
    fig.savefig(path)
    plt.close(fig)
    return path


def put_summary(key, val):
    s = json.load(open(SUMMARY)) if os.path.exists(SUMMARY) else {}
    s[key] = val
    json.dump(s, open(SUMMARY, "w"), indent=1, sort_keys=True, default=float)
