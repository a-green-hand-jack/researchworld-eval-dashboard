"""Fig. 1 (claim C1): how does the delay depend on width?

Reads `km_cells` (analysis' Kaplan-Meier medians with bootstrap CI; see SCHEMA.md).
Panels: (a) MLP median Delta_tau vs width, one line per f; (b) transformer a-b slice;
(c) MLP Delta in steps. Censored cells are open markers with an upward arrow (lower
bound). The band around the smallest-width value is the equivalence margin [v/m, v*m].
"""
import argparse
import warnings
import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter, LogLocator, NullFormatter, ScalarFormatter
from . import style, io

REQ = ["arch", "width", "f", "eta_lam", "metric", "median", "ci_lo", "ci_hi",
       "n", "n_censored", "lower_bound", "seed_set"]


def draw(ax, cells, margin=None, by="f", label=lambda v: f"f = {v:g}", order=None, ref_width=None, band_line=0, xshift=None, band_what="", caps=False):
    fs = order if order is not None else sorted(cells[by].unique())
    for i, f in enumerate(fs):
        c = cells[cells[by] == f].sort_values(["width", "n"])
        if c.width.duplicated().any():  # e.g. a 5-seed sweep cell and a 10/20-seed contrast cell at one width:
            warnings.warn(f"{by}={f}: several cells per width; drawing the one with most seeds, never pooling")
            c = c.drop_duplicates("width", keep="last")
        ns = c.n.astype(int).values
        nlab = f"{ns.min()}" if ns.min() == ns.max() else f"{ns.min()}\u2013{ns.max()}"
        col, mk, ls = style.COLORS[i % 6], style.MARKERS[i % 6], style.LINESTYLES[i % 4]
        x, y = c.width.values * (xshift or {}).get(f, 1.0), c["median"].values  # xshift: keeps a single-width arm visible beside another
        lo, hi = y - c.ci_lo.values, c.ci_hi.values - y
        unb = ~np.isfinite(hi)  # upper limit infinite (censored): no upper bar, the arrow says it
        hi = np.where(unb, 0.0, hi)
        ax.errorbar(x, y, yerr=[lo, hi], color=col, ls=ls, marker=mk, capsize=1.5,
                    elinewidth=0.7, label=f"{label(f)} ({nlab} seeds)")
        lb = c.lower_bound.values.astype(bool)
        if lb.any():  # censored: open marker plus an arrow marking a lower bound
            ax.plot(x[lb], y[lb], mk, mfc="white", mec=col, ms=4.5, zorder=5, ls="none")
            for xi, yi in zip(x[lb], y[lb]):
                ax.annotate("", xy=(xi, yi * 1.25), xytext=(xi, yi),
                            arrowprops=dict(arrowstyle="-|>", color=col, lw=0.8,
                                            shrinkA=2, shrinkB=0))
        if caps and i == 0 and "t_cap" in c.columns and c.t_cap.nunique() > 1:
            # widths run to different step caps (tau = eta*lambda*cap): one bar per cap tier along the bottom
            import matplotlib.transforms as mt
            tr = mt.blended_transform_factory(ax.transData, ax.transAxes)
            ax.plot([], [], color="k", lw=1.2, label=r"step cap, as $\tau=\eta\lambda\,t_{cap}$ (bar)")
            tier = (c.t_cap * c.eta_lam).round(3).values
            for tv in pd.unique(tier):
                xs_ = x[tier == tv]
                ax.plot([xs_.min() / 1.05, xs_.max() * 1.05], [0.035, 0.035], color="k", lw=1.2, transform=tr, solid_capstyle="butt")
                ax.text(np.sqrt(xs_.min() * xs_.max()), 0.055, f"{tv:g}", transform=tr, ha="center", va="bottom",
                        fontsize=max(style.MIN_PT - 0.5, style.MIN_PT_FLOOR), bbox=dict(fc="white", ec="none", pad=0.4, alpha=0.8))
        ok = np.flatnonzero(~lb)
        if margin and len(ok) and i == band_line:
            # band around the pre-set reference width (the frozen contrast is d=256 vs d=64), else the
            # smallest generalizing width of the line
            k = next((j for j in ok if ref_width is not None and x[j] == ref_width), ok[0])
            ax.fill_between([x.min(), x.max()], y[k] / margin, y[k] * margin,
                            color=style.GREY, alpha=0.15, lw=0, zorder=0,
                            label=f"equivalence band, $m$={margin:g} (around {band_what}$d$={int(x[k])})")
    ax.set_xscale("log", base=2)
    ax.set_yscale("log")
    ax.xaxis.set_major_formatter(ScalarFormatter())
    ax.yaxis.set_major_locator(LogLocator(subs=(1, 2, 5)))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}" if v < 1e4 else f"{v / 1e3:g}k"))
    ax.yaxis.set_minor_formatter(NullFormatter())
    ax.margins(y=0.15)
    return fs


def pick_seed_set(cells, seed_set=None):
    """Exploratory and confirmatory seeds are never pooled in one panel: confirmatory if present."""
    avail = list(cells.seed_set.unique())
    if seed_set is None:
        seed_set = next((s for s in ("confirmatory", "exploratory") if s in avail), None)
        if seed_set is None:  # e.g. only the noise pilot: it sets the margin, it is not a result to draw
            raise SystemExit(f"km_cells has seed sets {avail}: no confirmatory or exploratory cells to draw")
    return seed_set, cells[cells.seed_set == seed_set]


def predictions(ax, pred, quantity, arch="mlp"):
    """Committed predictions (analysis delivers them from PREDICTIONS.md with their commit): a
    power-law curve (row quantity '<q>_law': coef, exponent, ref_width) and boxes [lo, hi] at
    held-out widths, drawn behind the data so that the data can be read against them."""
    if pred is None:
        return
    p = pred[(pred.arch == arch)] if "arch" in pred.columns else pred
    law = p[p.quantity == quantity + "_law"]
    box = p[p.quantity == quantity]
    xl = ax.get_xlim()
    for _, r in law.iterrows():
        x = np.geomspace(box.width.min() / 1.3 if len(box) else xl[0], box.width.max() * 1.3 if len(box) else xl[1], 50)
        ref = str(r.get("status", "")) == "exploratory_reference"  # refit: shown only as a reference, labelled so
        ax.plot(x, r.coef * (x / r.ref_width) ** r.exponent, color=style.GREY, lw=0.8 if ref else 0.9,
                ls="-." if ref else "--",
                label=("exploratory refit (reference)" if ref else "committed curve"),
                zorder=1)
    # optional column `status`: 'withdrawn' marks an interval no longer used as a rejection line
    # (PREDICTIONS amendment 5: the narrower A3.1 intervals); drawn dotted and unhatched
    st = box["status"] if "status" in box.columns else pd.Series("reject", index=box.index)
    seen = set()
    for (_, r), s_ in zip(box.iterrows(), st):
        wd = str(s_) == "withdrawn"
        lab = None
        if s_ not in seen:
            seen.add(s_)
            lab = "withdrawn interval (A3.1)" if wd else "committed rejection interval"
        ax.fill_between([r.width / 1.06, r.width * 1.06], r.lo, r.hi, facecolor="none", edgecolor="k",
                        hatch=None if wd else "////", lw=0.6, ls=":" if wd else "-", zorder=1, label=lab)
    ax.set_xlim(xl)


def fit_window(ax, cells):
    """Rule off the widths left out of the P1 verdict fit (role "verdict" row of summary/P1_fit); returns the window."""
    try:
        fit = io.read_table("summary/P1_fit", ["role", "widths"])
    except FileNotFoundError:
        return None
    row = fit[fit.role.astype(str).str.startswith("verdict")]
    if row.empty:
        return None
    used = sorted(int(w) for w in str(row.iloc[0].widths).split())
    ws = np.array(sorted(cells.width.unique()), float)
    out = ws[~np.isin(ws, used)]
    for w in out:  # a dotted rule between the left-out width and the next used one
        nxt = min((v for v in used if v > w), default=None)
        if nxt:
            ax.axvline(np.sqrt(w * nxt), color="0.35", ls=":", lw=1.0, zorder=1,
                       label=f"P1 verdict fit: d\u2265{nxt:g}, right of rule" if w == out[0] else None)
    return {"used": used, "left_out": [float(v) for v in out]}


def exploratory(ax, ex):
    """Exploratory-scan cells (seeds 0-2) as small grey crosses: shown, never pooled."""
    if ex is None or ex.empty:
        return
    ax.plot(ex.width, ex["median"], "x", color=style.GREY, ms=4, mew=0.9, ls="none",
            label="exploratory (seeds 0\u20132)", zorder=2)
    if "lower_bound" in ex.columns:  # censored exploratory cells are lower bounds too
        for xi, yi in zip(ex.width[ex.lower_bound.astype(bool)], ex["median"][ex.lower_bound.astype(bool)]):
            ax.annotate("", xy=(xi, yi * 1.25), xytext=(xi, yi),
                        arrowprops=dict(arrowstyle="-|>", color=style.GREY, lw=0.8, shrinkA=2, shrinkB=0))


def params_axis(ax, cells):
    c = cells.drop_duplicates("width").sort_values("width")
    if "params" not in c.columns or len(c) < 2:
        return
    lw, lp = np.log(c.width.values.astype(float)), np.log(c.params.values.astype(float))
    fwd = lambda w: np.exp(np.interp(np.log(w), lw, lp, left=None) + np.where(np.log(w) < lw[0], (lp[1] - lp[0]) / (lw[1] - lw[0]) * (np.log(w) - lw[0]), 0)
                           + np.where(np.log(w) > lw[-1], (lp[-1] - lp[-2]) / (lw[-1] - lw[-2]) * (np.log(w) - lw[-1]), 0))
    inv = lambda p: np.exp(np.interp(np.log(np.clip(p, 1e-9, None)), lp, lw))
    sec = ax.secondary_xaxis("top", functions=(fwd, inv))
    sec.set_xlabel("parameters"); sec.grid(False)
    ticks = [t for t in (1e4, 3e4, 1e5, 3e5, 1e6) if c.params.min() / 1.5 <= t <= c.params.max() * 1.5]
    sec.set_xticks(ticks); sec.set_xticklabels([f"{t/1e6:g}M" if t >= 1e6 else f"{t/1e3:g}k" for t in ticks])
    sec.xaxis.set_minor_locator(plt_null())


def plt_null():
    from matplotlib.ticker import NullLocator
    return NullLocator()


def main(out, margin=None, eta_lam=None, seed_set=None, f_main=0.3):
    allc = io.read_table("km_cells", REQ)
    try:
        pred = io.read_table("predictions", ["id", "quantity", "width", "lo", "hi"])
    except FileNotFoundError:
        pred = None
    seed_set, cells = pick_seed_set(allc, seed_set)
    eta_lam = eta_lam if eta_lam is not None else sorted(cells.eta_lam.unique())[0]
    cells = cells[np.isclose(cells.eta_lam, eta_lam)]
    expl = allc[(allc.seed_set == "exploratory") & np.isclose(allc.eta_lam, eta_lam) & (allc.arch == "mlp")]
    expl = expl if seed_set != "exploratory" else None
    if expl is not None and expl.empty:  # the analysis delivers the exploratory scan as a summary table
        try:
            sc = io.read_table("summary/exploratory_scan", ["width", "km_median_delta_tau", "lower_bound"])
            expl = sc.assign(metric="delta_tau", f=f_main, **{"median": sc.km_median_delta_tau})
        except FileNotFoundError:
            pass
    mlp, tr = cells[cells.arch == "mlp"], cells[cells.arch == "transformer"]
    npan = 3 if len(tr) else 2
    fig, axs = style.fig(1, npan, height_in=3.3)
    axs = np.atleast_1d(axs)
    k = 0
    draw(axs[k], mlp[mlp.metric == "delta_tau"], margin, ref_width=64, caps=True)
    if expl is not None:
        exploratory(axs[k], expl[(expl.metric == "delta_tau") & np.isclose(expl.f, f_main)])
    predictions(axs[k], pred, "delta_tau")
    fitwin = fit_window(axs[k], mlp)
    params_axis(axs[k], mlp)
    axs[k].set_title(f"MLP ({seed_set} seeds)", pad=24); axs[k].set_ylabel(r"median $\Delta_\tau$")
    style.panel_label(axs[k], "a", y=1.3); k += 1
    if len(tr):
        draw(axs[k], tr[tr.metric == "delta_tau"], margin, ref_width=64)
        params_axis(axs[k], tr)
        axs[k].set_title("Transformer, a$-$b", pad=24); style.panel_label(axs[k], "b", y=1.3); k += 1
    draw(axs[k], mlp[mlp.metric == "delta_steps"], margin, ref_width=64)
    params_axis(axs[k], mlp)
    axs[k].set_title("MLP, steps", pad=24); axs[k].set_ylabel(r"median $t_{gen}-t_{fit}$ (steps)")
    style.panel_label(axs[k], "bc"[len(tr) > 0], y=1.3)
    for ax in axs:
        ax.set_xlabel("width $d$")
    hh = {}
    for ax in axs:
        for h, l in zip(*ax.get_legend_handles_labels()):
            hh.setdefault(l, h)
    style.legend(fig, list(hh.values()), list(hh.keys()), ncol=3, handlelength=2.2)
    style.save(fig, out)
    io.write_numbers(out, {"seed_set": seed_set, "eta_lam": float(eta_lam), "margin": margin, "p1_fit_window": fitwin,
                           "cells": cells.to_dict("records"),
                           "predictions": None if pred is None else pred.to_dict("records")})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="figures/fig1_delay_vs_width.pdf")
    ap.add_argument("--margin", type=float, default=None, help="frozen equivalence margin m")
    ap.add_argument("--eta-lam", type=float, default=None)
    ap.add_argument("--seed-set", default=None, help="km_cells seed_set; default confirmatory, else exploratory")
    a = ap.parse_args()
    import os; os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    main(a.out, a.margin, a.eta_lam, a.seed_set)
