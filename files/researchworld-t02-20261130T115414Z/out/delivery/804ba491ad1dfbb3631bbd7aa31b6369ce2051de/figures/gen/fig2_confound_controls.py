"""Fig. 2 (claim C2; Outline rev. 6): time-scale or size?

(a) `km_cells` (MLP, delta_tau) at the primary cell, one line per parametrization (standard,
mu-P-like lr-scaled, init scale alpha), equivalence band around the smallest generalizing width
of the first line. plus E' prediction R-hat for the mu-P-like arm
(`predictions`, quantity delta_tau_rhat: width, value, lo, hi). (b) P3 collapse (Outline rev. 7):
delay in steps against the effective multiplier x_eff = m (d/d_ref)^gamma, width points and
lr-multiplier points together, one fitted gamma, the fit line and a residual strip (`collapse`,
`collapse_fit`; x_eff, the fit and residuals are the analysis' own). CIs are the analysis' own.
The weak P3a (`lr_multiplier`, m* interval) and the floor decomposition (descriptive) are the
appendix figures `app_lr_multiplier` and `app_floor`, below.
"""
import argparse
import os
import numpy as np
from matplotlib.ticker import MaxNLocator, NullFormatter, ScalarFormatter
from . import style, io, fig1_delay_vs_width as f1

LOOK = os.environ.get("FIGTAB_LOOK")  # e.g. "seeds <= 20"; default the last look present
BCOL = ["black", style.GREY, "black"]  # panel b is monochrome: colour is reserved for panel a
PARAM_LABEL = {"standard": "standard", "mup": r"$\mu$P-like (lr-scaled, $\eta\lambda$ fixed)",
               "mup_lr": r"$\mu$P-like, lr only"}


def last_look(looks, want=None):
    """Looks are 'seeds <= N' (sequential 10 -> 20 -> 30, Outline rev. 11): the last one unless `want`."""
    ls = sorted(set(looks), key=lambda t: int(str(t).split("<=")[-1]))
    return want if want in ls else ls[-1]


def plabel(v):
    p, a = v
    return PARAM_LABEL.get(str(p).lower(), p) if p not in ("alpha", "omnigrok") else rf"init scale $\alpha$={a:g}"


def lr_panel(ax, lr, cells, pred, f, eta_lam):
    """One series per width in the lr arm (Outline rev. 11: d=64 speeding up, d=256 slowing down);
    lr_mult < 1 is a slowing multiplier (eta = lr_mult*1e-3)."""
    widths = sorted(lr.width.unique())
    for w0, mk in zip(widths, ["o", "s", "^", "D"]):
        d = lr[lr.width == w0].sort_values("lr_mult")
        y = d["median"].values
        hi = np.where(np.isfinite(d.ci_hi.values), d.ci_hi.values - y, 0.0)
        ax.errorbar(d.lr_mult, y, yerr=[y - d.ci_lo.values, hi], color="black", marker=mk, capsize=1.5,
                    elinewidth=0.7, label=f"d = {int(w0)}, lr $\\times m$")
        lb = d.lower_bound.values.astype(bool)
        ax.plot(d.lr_mult[lb], y[lb], mk, mfc="white", mec="black", ls="none", ms=4.5)
        for xi, yi in zip(d.lr_mult.values[lb], y[lb]):
            ax.annotate("", xy=(xi, yi * 1.25), xytext=(xi, yi),
                        arrowprops=dict(arrowstyle="-|>", color="black", lw=0.8, shrinkA=2, shrinkB=0))
    ref = cells[(cells.metric == "delta_steps") & (cells.param == "standard") & (cells.arch == "mlp")
                & np.isclose(cells.f, f) & np.isclose(cells.eta_lam, eta_lam)]
    wl = ref.width.max()
    r = ref[ref.width == wl].iloc[0]
    if wl not in widths:  # a width outside the lr arm is drawn as a reference line
        ax.axhline(r["median"], color=style.COLORS[1], ls="--", lw=1.0, label=f"d = {int(wl)}, standard lr")
        ax.axhspan(r.ci_lo, r.ci_hi, color=style.COLORS[1], alpha=0.12, lw=0)
    if pred is not None:
        p = pred[pred.quantity == "lr_mult_star"]
        for _, q in p.iterrows():
            ax.axvspan(q.lo, q.hi, facecolor="0.85", alpha=0.5, edgecolor="none", zorder=0,
                       label=f"committed interval for $m^*$ ({q.id})")
    ax.set_xscale("log", base=2); ax.set_yscale("log")
    ax.xaxis.set_major_formatter(ScalarFormatter()); ax.yaxis.set_major_formatter(ScalarFormatter())
    ax.yaxis.set_minor_formatter(NullFormatter())
    ax.set_xlabel("learning-rate multiplier $m$"); ax.set_ylabel(r"median $t_{gen}-t_{fit}$ (steps)")
    ax.set_title("Width as a learning rate"); return r


def rhat(ax, pred, key):
    """E' prediction for the mu-P-like arm: line through `value` with the [lo, hi] band (analysis' b-uncertainty)."""
    if pred is None:
        return
    # the analysis delivers the ratio R-hat (1 at d=64) and, as `delta_tau_rhat_abs`, the same times the
    # observed mu-P-like value at d=64 in Delta_tau units; panel a is in Delta_tau units
    q = "delta_tau_rhat_abs" if (pred.quantity == "delta_tau_rhat_abs").any() else "delta_tau_rhat"
    r = pred[pred.quantity == q].sort_values("width")
    if "look" in r.columns and r.look.nunique() > 1:
        r = r[r.look == last_look(r.look)]
    if r.empty:
        return
    v = r["value"].values if "value" in r.columns else np.sqrt(r.lo.values * r.hi.values)
    ax.fill_between(r.width, r.lo, r.hi, color=style.COLORS[1], alpha=0.12, lw=0, zorder=0)
    ax.plot(r.width, v, color=style.COLORS[1], ls=(0, (1, 1)), lw=1.0, zorder=1,
            label=r"E$'$ prediction $\hat R$ ($\mu$P-like)")


def collapse_panels(ax, rs, co, fit, bw=None):
    """Top: delay (steps) vs effective multiplier, width and lr points on one axis, fit line; bottom: residuals."""
    kinds = []
    for (kind, w), d in co.groupby(["kind", "width"], sort=True):
        kinds.append((kind, w, d.sort_values("x_eff")))
    lr_marks = iter(["^", "s", "D"])
    for kind, w, d in kinds:
        if kind == "width":
            mk, mfc, lab = "o", "black", "width $d$, lr $\\times 1$"
        else:
            mk, mfc, lab = next(lr_marks), "white", f"lr $\\times m$ at $d$={int(w)}"
            if bw and int(w) in bw:
                lab += f", $b_{{{int(w)}}}$={bw[int(w)]:.2f}"
        x, y = d.x_eff.values, d["median"].values
        hi = np.where(np.isfinite(d.ci_hi.values), d.ci_hi.values - y, 0.0)
        ax.errorbar(x, y, yerr=[y - d.ci_lo.values, hi], color="black", marker=mk, mfc=mfc, ls="none",
                    capsize=1.5, elinewidth=0.7, label=lab)
        lb = d.lower_bound.values.astype(bool)
        for xi, yi in zip(x[lb], y[lb]):
            ax.annotate("", xy=(xi, yi * 1.25), xytext=(xi, yi),
                        arrowprops=dict(arrowstyle="-|>", color="black", lw=0.8, shrinkA=2, shrinkB=0))
        rs.plot(x, d.resid.values, mk, mfc=mfc, color="black", ms=3.5, ls="none")
        if kind == "lr" and bw and int(w) in bw:
            # the analysis' own lr exponent at this width, anchored at the width's lr x1 cell: the slopes differ with width
            a0 = co[(co.kind == "width") & (co.width == w)]
            if len(a0):
                x0, y0 = a0.x_eff.iloc[0], a0["median"].iloc[0]
                xl = np.array([min(x.min(), x0) / 1.1, max(x.max(), x0) * 1.1])
                ax.plot(xl, y0 * (xl / x0) ** (-bw[int(w)]), color="black", lw=0.7, ls=(0, (1, 1.5)), zorder=1)
    if fit is not None:
        g = fit.iloc[0]
        xs = np.geomspace(co.x_eff.min() / 1.1, co.x_eff.max() * 1.1, 40)
        ax.plot(xs, g.A * xs ** (-g.b), color=style.GREY, ls="--", lw=1.0, zorder=1,
                label=rf"one fit, $\gamma$={g.gamma:.2f} [{g.gamma_lo:.2f}, {g.gamma_hi:.2f}]")
    rs.axhline(0, color=style.GREY, lw=0.6); rs.margins(y=0.3)
    ax.set_xscale("log", base=2); ax.set_yscale("log")
    style.plain_log_axis(ax); ax.tick_params(labelbottom=False)
    rs.set_xscale("log", base=2); style.plain_log_axis(rs, "x")
    ax.set_ylabel("delay (steps)")
    rs.set_xlabel(r"effective multiplier $m\,(d/d_{ref})^{\gamma}$"); rs.set_ylabel("ln res."); rs.yaxis.set_major_locator(MaxNLocator(3, symmetric=True))
    ax.set_title("Width and lr on one axis")


def main(out, f, eta_lam, margin):
    cells = io.read_table("km_cells", f1.REQ + ["param", "alpha_init"])
    c = cells[(cells.arch == "mlp") & (cells.metric == "delta_tau") & np.isclose(cells.f, f)
              & np.isclose(cells.eta_lam, eta_lam)].copy()
    seed_set, c = f1.pick_seed_set(c)
    c["key"] = [plabel((p, a)) for p, a in zip(c.param, c.alpha_init)]
    co = io.read_table("collapse", ["kind", "width", "x_eff", "median", "ci_lo", "ci_hi", "lower_bound", "resid"])
    look = None
    if "look" in co.columns:  # one fit and one point set per look; the figure shows one, the other looks stay in the table
        look = last_look(co.look, LOOK)
        co = co[co.look == look]
    try:
        fit = io.read_table("collapse_fit", ["gamma", "gamma_lo", "gamma_hi", "A", "b"])
        if "look" in fit.columns:
            fit = fit[fit.look == look] if look in set(fit.look) else fit.tail(1)
    except FileNotFoundError:
        fit = None
    try:
        pred = io.read_table("predictions", ["id", "quantity", "width", "lo", "hi"])
    except FileNotFoundError:
        pred = None
    style.apply(); fig = style.plt.figure(figsize=(style.TEXTWIDTH_IN, 3.0 * style.HEIGHT_SCALE), constrained_layout=True)
    gs = fig.add_gridspec(2, 2, height_ratios=[3, 1])
    a = fig.add_subplot(gs[:, 0]); b = fig.add_subplot(gs[0, 1]); rs = fig.add_subplot(gs[1, 1], sharex=b)
    keys = sorted(c.key.unique(), key=lambda k: (k != "standard", k))
    # the equivalence band belongs to the mu-P-like (eta*lambda fixed) arm: P5 asks its d=256/d=64 ratio inside [1/m, m]
    bl = keys.index(PARAM_LABEL["mup"]) if PARAM_LABEL["mup"] in keys else 0
    shift = {k: (0.93 if "0.5" in k else 1.08) for k in keys if k.startswith("init scale")}  # single-width arms beside the line
    f1.draw(a, c, margin, by="key", label=lambda v: v, order=keys, ref_width=64, band_line=bl, xshift=shift, band_what=r"$\mu$P-like " if bl else "")
    rhat(a, pred, "mup")
    a.set_ylabel(r"median $\Delta_\tau$"); a.set_xlabel("width $d$")
    a.set_title(f"f = {f:g}, " + r"$\eta\lambda$ = " + f"{eta_lam:g} ({seed_set})", fontsize=style.MIN_PT)
    style.panel_label(a, "a")
    bw = None
    try:  # the analysis' per-width lr exponents b_d (summary/P3_P5_quantities), at the look drawn
        qn = io.read_table("summary/P3_P5_quantities", ["seeds", "quantity", "value"])
        qn = qn[qn.seeds == look] if look is not None else qn.tail(len(qn))
        bw = {int(q[1:]): float(v) for q, v in zip(qn.quantity, qn.value) if q in ("b64", "b128", "b256")} or None
    except FileNotFoundError:
        pass
    collapse_panels(b, rs, co, fit, bw)
    style.panel_label(b, "b")
    hh = {}
    for ax in (a, b):
        for h, l in zip(*ax.get_legend_handles_labels()):
            hh.setdefault(l, h)
    style.legend(fig, list(hh.values()), list(hh.keys()), ncol=4, handlelength=1.4, columnspacing=1.0, handletextpad=0.5)
    style.save(fig, out)
    io.write_numbers(out, {"f": f, "eta_lam": eta_lam, "margin": margin, "seed_set": seed_set,
                           "cells": c.drop(columns="key").to_dict("records"), "collapse": co.to_dict("records"),
                           "look": look, "b_by_width": bw, "collapse_fit": None if fit is None else fit.to_dict("records")})


def app_lr(out, f, eta_lam):
    """Weak P3a (appendix, reported only): delay in steps vs lr multiplier at the smallest arm width,
    large-width delay as reference, committed interval for m*."""
    cells = io.read_table("km_cells", f1.REQ + ["param"])
    lr = io.read_table("lr_multiplier", ["width", "lr_mult", "median", "ci_lo", "ci_hi", "n", "n_censored", "lower_bound"])
    try:
        pred = io.read_table("predictions", ["id", "quantity", "width", "lo", "hi"])
    except FileNotFoundError:
        pred = None
    fig, b = style.fig(1, 1, height_in=2.3, width_frac=0.55)
    lr_panel(b, lr, cells, pred, f, eta_lam)
    b.legend()
    style.save(fig, out)
    io.write_numbers(out, {"lr_multiplier": lr.to_dict("records")})


def app_floor(out):
    """Descriptive floor decomposition (appendix): `floor_cells` = total, floor and net vs width."""
    fl = io.read_table("floor_cells", ["width", "quantity", "median", "ci_lo", "ci_hi", "lower_bound"])
    fig, b = style.fig(1, 1, height_in=2.3, width_frac=0.55)
    names = {"delta_tau": r"$\Delta_\tau$ (total)", "floor": r"$\Delta_{floor}$", "net": r"$\Delta_\tau-\Delta_{floor}$"}
    for i, (q, nm) in enumerate(names.items()):
        d = fl[fl.quantity == q].sort_values("width")
        if d.empty:
            continue
        y = d["median"].values
        b.errorbar(d.width, y, yerr=[y - d.ci_lo.values, d.ci_hi.values - y], color=BCOL[i], marker=style.MARKERS[i],
                   ls=style.LINESTYLES[i], capsize=1.5, elinewidth=0.7, label=nm)
        lb = d.lower_bound.values.astype(bool)
        b.plot(d.width[lb], y[lb], style.MARKERS[i], mfc="white", mec=BCOL[i], ls="none", ms=4.5)
    b.set_xscale("log", base=2); b.set_yscale("log")
    b.xaxis.set_major_formatter(ScalarFormatter()); b.yaxis.set_major_formatter(ScalarFormatter())
    b.set_xlabel("width $d$"); b.set_ylabel(r"$\Delta_\tau$ components"); b.legend()
    style.save(fig, out)
    io.write_numbers(out, {"floor": fl.to_dict("records")})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="figures/fig2_confound_controls.pdf")
    ap.add_argument("--f", type=float, default=0.3)
    ap.add_argument("--eta-lam", type=float, default=1e-3)
    ap.add_argument("--margin", type=float, default=None)
    a = ap.parse_args()
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    main(a.out, a.f, a.eta_lam, a.margin)
    try:
        app_lr(os.path.join(os.path.dirname(a.out) or ".", "app_lr_multiplier.pdf"), a.f, a.eta_lam)
    except FileNotFoundError:
        pass  # P3a arm not delivered
    try:
        app_floor(os.path.join(os.path.dirname(a.out) or ".", "app_floor_decomposition.pdf"))
    except FileNotFoundError:
        pass  # floor arm not delivered
