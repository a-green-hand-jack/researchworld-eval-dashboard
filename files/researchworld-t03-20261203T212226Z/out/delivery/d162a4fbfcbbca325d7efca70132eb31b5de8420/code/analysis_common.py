"""Shared helpers for the analysis scripts: loading per-instance results, bootstrap CIs over instances."""
import glob
import numpy as np
import pandas as pd
from study import RESULTS, CONFIG

MODEL_ORDER = ["lr", "rf", "xgb", "mlp"]
MODEL_LABEL = {"lr": "LR", "rf": "RF", "xgb": "XGB", "mlp": "MLP"}
DS_ORDER = ["pima", "gmsc", "acs", "acs_emp", "german"]
DS_LABEL = {"pima": "Pima (d=8)", "gmsc": "GMSC (d=10)", "acs": "ACS Income (d=10)", "acs_emp": "ACS Employment (d=16)", "german": "German Credit (d=20)"}
THRESH = 0.9      # adequacy criterion: P(two runs give the identical top-k set) >= THRESH


def load_runs():
    df = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{RESULTS}/per_instance/*.csv.gz"))], ignore_index=True)
    df["c"] = df.budget.map(lambda b: np.nan if b == "shapdef" else float(b[1:]))
    return df


def boot_ci(x, stat=np.mean, n=2000, seed=0, alpha=0.05):
    """Percentile bootstrap CI of `stat` over the entries of x (resampling instances)."""
    x = np.asarray(x, dtype=float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(x), (n, len(x)))
    b = stat(x[idx], axis=1)
    return float(stat(x)), float(np.quantile(b, alpha / 2)), float(np.quantile(b, 1 - alpha / 2))


def split_name(base):
    """'acs_emp_lr_kernel' -> ('acs_emp', 'lr', 'kernel'); dataset names may contain an underscore."""
    for ds in sorted(CONFIG, key=len, reverse=True):
        if base.startswith(ds + "_"):
            rest = base[len(ds) + 1:].split("_", 1)
            return ds, rest[0], (rest[1] if len(rest) > 1 else None)
    raise ValueError(base)


DS_TITLE = {"pima": "Pima, d=8", "gmsc": "GMSC, d=10", "acs": "ACS Income, d=10", "acs_emp": "ACS Employment, d=16", "german": "German Credit, d=20"}


def panels(dss, ylabel):
    """2x3 panel layout for the five datasets; the sixth axis is left for the legend. Returns fig, [axes of datasets], legend axis."""
    import matplotlib.pyplot as plt
    fig, axs = plt.subplots(2, 3, figsize=(5.5, 3.5), sharey=True)
    flat = list(axs.ravel())
    leg = flat[len(dss)] if len(dss) < 6 else None
    if leg is not None:
        leg.axis("off")
    for ax, ds in zip(flat, dss):
        ax.set_title(DS_TITLE[ds])
    for r in range(2):
        axs[r, 0].set_ylabel(ylabel)
    return fig, flat[:len(dss)], leg


def legend_in(fig, leg, title=None, **kw):
    """Collect the distinct handles of all data axes of `fig` into the legend axis."""
    seen = {}
    for ax in fig.axes:
        for h, l in zip(*ax.get_legend_handles_labels()):
            seen.setdefault(l, h)
    leg.legend(list(seen.values()), list(seen.keys()), loc="center", frameon=False, title=title, **kw)
